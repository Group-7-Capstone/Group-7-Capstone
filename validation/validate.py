"""Temporal validation of any count model (see `model/base.py`) on the site x year panel.

The team standard is `pooled_holdout`: fit once on years before
`ValidationConfig.test_years` and score each site's total over that window.
`evaluate` is the older expanding window: for each test year T the model is fit
on all rows with year < T and scored on year T. For the EB baseline's SPF,
`site_holdout_mask` holds out whole sites and `cure_table` gives cumulative
residuals.
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import chi2

from model.base import CountModel


@dataclass(frozen=True)
class ValidationConfig:
    # The pooled test window. With crash-cluster sites, test years must be on or
    # after the site build cutoff (SiteConfig.build_end); LION sites have none.
    test_years: tuple[int, ...] = (2023, 2024, 2025)
    top_k: tuple[int, ...] = (50, 100, 250, 500, 1000)
    # Calibration bins as quantiles of predicted risk. They narrow toward the top,
    # where watch lists are drawn, so over-predicted top sites can't hide inside a
    # bin dominated by thousands of moderate-risk sites. The last bin is the top 0.1%.
    calibration_quantiles: tuple[float, ...] = (
        0.0,
        0.5,
        0.8,
        0.9,
        0.95,
        0.98,
        0.99,
        0.995,
        0.999,
        1.0,
    )
    # Share of comparison sites held out to check SPF calibration, and its seed.
    spf_test_share: float = 0.2
    spf_seed: int = 75
    # Site-cluster bootstrap for the staggered comparison (#87).
    did_bootstrap_reps: int = 1000
    did_seed: int = 87


def expanding_window_splits(
    panel: pd.DataFrame, test_years: tuple[int, ...]
) -> Iterator[tuple[int, pd.DataFrame, pd.DataFrame]]:
    """Yield (test year, rows before it, rows in it) for each test year."""
    for year in test_years:
        yield year, panel[panel["year"] < year], panel[panel["year"] == year]


def site_holdout_mask(groups: pd.Series, test_share: float, seed: int) -> np.ndarray:
    """True for rows whose group (e.g. `site_id`) is in a random `test_share` of
    the groups, so every year of a held-out site is held out together."""
    unique = pd.unique(np.asarray(groups))
    rng = np.random.default_rng(seed)
    test = rng.choice(unique, size=int(round(test_share * len(unique))), replace=False)
    return np.isin(np.asarray(groups), test)


def cure_table(y: pd.Series, pred: pd.Series, by: pd.Series) -> pd.DataFrame:
    """Cumulative residuals (CURE; Hauer & Bamfo 1997) ordered by `by`.

    Residuals y - pred are summed within each distinct value of `by` (so ties
    don't depend on row order), then accumulated. With s2 the running sum of
    squared residuals and S2 its total, the +/-2 sigma* band is
    2 * sqrt(s2 * (1 - s2 / S2)). A well-fitting model's curve wanders inside the
    band and ends at the total residual; a long run outside it means the model is
    biased over that range of `by`.
    """
    resid = np.asarray(y, dtype=float) - np.asarray(pred, dtype=float)
    table = (
        pd.DataFrame({"by": np.asarray(by, dtype=float), "r": resid, "r2": resid**2})
        .groupby("by")
        .agg(n=("r", "size"), resid=("r", "sum"), resid2=("r2", "sum"))
    )
    s2 = table["resid2"].cumsum()
    total = s2.iloc[-1] if len(s2) else 0.0
    band = 2 * np.sqrt(s2 * (1 - s2 / total)) if total else s2 * 0
    return table.assign(
        cum_rows=table["n"].cumsum(), cum_resid=table["resid"].cumsum(), band=band
    ).reset_index()


def top_k_capture(y: pd.Series, pred: pd.Series, k: int) -> float:
    """Share of the total of `y` that falls in the `k` highest-`pred` rows.

    Rows tied with the k-th prediction are credited proportionally (the expected
    capture under a random tie-break), so ties don't depend on row order.
    """
    groups = (
        pd.DataFrame({"y": np.asarray(y), "pred": np.asarray(pred)})
        .groupby("pred")["y"]
        .agg(["size", "sum"])
        .sort_index(ascending=False)
    )
    n_before = groups["size"].cumsum() - groups["size"]
    take = ((k - n_before) / groups["size"]).clip(0, 1)
    captured = (take * groups["sum"]).sum()
    total = groups["sum"].sum()
    return float(captured / total) if total else np.nan


def top_k_totals(y: pd.Series, pred: pd.Series, k: int) -> tuple[float, float]:
    """(predicted, observed) totals over the `k` highest-`pred` rows.

    Ties at the cutoff are handled as in `top_k_capture`; the predicted total
    needs no tie rule because tied rows share the same prediction.
    """
    predicted = float(np.sort(np.asarray(pred, dtype=float))[::-1][:k].sum())
    return predicted, top_k_capture(y, pred, k) * float(np.sum(y))


def poisson_deviance(y: pd.Series, pred: pd.Series) -> float:
    """Mean Poisson deviance of predicted counts (lower is better).

    Unlike top-k capture it scores every site, not just the top of the ranking,
    so it can separate models whose top lists are nearly the same.
    """
    y = np.asarray(y, dtype=float)
    mu = np.clip(np.asarray(pred, dtype=float), 1e-12, None)
    log_term = np.where(y > 0, y * np.log(np.where(y > 0, y, 1) / mu), 0.0)
    return float(np.mean(2 * (log_term - (y - mu))))


def poisson_interval(count, level: float = 0.95) -> tuple[np.ndarray, np.ndarray]:
    """Exact (Garwood) interval for a Poisson count; works elementwise on arrays."""
    count = np.asarray(count, dtype=float)
    alpha = 1 - level
    low = np.where(count > 0, chi2.ppf(alpha / 2, 2 * count) / 2, 0.0)
    high = chi2.ppf(1 - alpha / 2, 2 * count + 2) / 2
    return low, high


def calibration_table(
    y: pd.Series, pred: pd.Series, quantiles: tuple[float, ...]
) -> pd.DataFrame:
    """Predicted vs observed counts within bins of predicted-risk quantiles.

    Bin b holds the rows ranked between quantiles[b] and quantiles[b+1] of
    predicted risk. `obs_low`/`obs_high` are a 95% Poisson interval on the
    bin's observed mean, so small top bins show how uncertain they are.
    """
    pred = np.asarray(pred, dtype=float)
    pct = (pd.Series(pred).rank(method="first").to_numpy() - 1) / len(pred)
    bins = np.searchsorted(np.asarray(quantiles[1:-1]), pct, side="right")
    df = pd.DataFrame({"bin": bins, "pred": pred, "obs": np.asarray(y, dtype=float)})
    table = df.groupby("bin").agg(
        n=("obs", "size"), pred_total=("pred", "sum"), obs_total=("obs", "sum")
    )
    low, high = poisson_interval(table["obs_total"])
    return table.assign(
        q_low=[quantiles[b] for b in table.index],
        q_high=[quantiles[b + 1] for b in table.index],
        mean_pred=table["pred_total"] / table["n"],
        mean_obs=table["obs_total"] / table["n"],
        obs_low=low / table["n"],
        obs_high=high / table["n"],
    )


def evaluate(
    make_model: Callable[[], CountModel],
    panel: pd.DataFrame,
    config: ValidationConfig,
    y_col: str = "ksi",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Fit a fresh model per test year and score it.

    Returns (capture, calibration, predictions): `capture` has one row per test
    year and k with the top-k capture; `calibration` is `calibration_table` per
    test year; `predictions` holds each test row's prediction.
    """
    capture, calibration, predictions = [], [], []
    for year, train, test in expanding_window_splits(panel, config.test_years):
        model = make_model().fit(train, train[y_col], groups=train["site_id"])
        y, pred = test[y_col], model.predict(test)
        predictions.append(test[["site_id", "year", y_col]].assign(pred=pred))
        capture += [
            {"test_year": year, "k": k, "capture": top_k_capture(y, pred, k)}
            for k in config.top_k
        ]
        calibration.append(
            calibration_table(y, pred, config.calibration_quantiles).assign(
                test_year=year
            )
        )
    return (
        pd.DataFrame(capture),
        pd.concat(calibration).reset_index(),
        pd.concat(predictions),
    )


def pooled_holdout(
    make_model: Callable[[], CountModel],
    panel: pd.DataFrame,
    test_years: tuple[int, ...] = ValidationConfig.test_years,
    top_k: tuple[int, ...] = ValidationConfig.top_k,
    y_col: str = "ksi",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit once on years before the test window and evaluate each site's total
    over the window.

    Every site is scored from its row for the first test year, whose lag features
    end before the window; later rows' lags include test-window crashes, so using
    them would leak the outcome into the prediction. The predicted total is that
    yearly rate times the number of test years. Summing several years gives each
    site a larger, less noisy count than a single test year.

    Returns (metrics, site_totals): `metrics` has top-k capture per k plus
    `deviance` (k = NA); `site_totals` has each site's observed and predicted total.
    """
    first = min(test_years)
    train = panel[panel["year"] < first]
    model = make_model().fit(train, train[y_col], groups=train["site_id"])
    start = panel[panel["year"] == first].set_index("site_id")
    observed = panel[panel["year"].isin(test_years)].groupby("site_id")[y_col].sum()
    totals = pd.DataFrame(
        {
            y_col: observed,
            "pred": model.predict(start).reindex(observed.index) * len(test_years),
        }
    ).reset_index()
    y, pred = totals[y_col], totals["pred"]
    metrics = [
        {"metric": "capture", "k": k, "value": top_k_capture(y, pred, k)} for k in top_k
    ]
    metrics.append(
        {"metric": "deviance", "k": pd.NA, "value": poisson_deviance(y, pred)}
    )
    return pd.DataFrame(metrics), totals
