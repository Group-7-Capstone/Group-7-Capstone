"""Empirical Bayes expected counts (Hauer 1997), used only by the first design
(`archive/design_history/EB_AND_SITING.md`).

Arithmetic only: the SPF is fit elsewhere (`NegativeBinomialModel`), and comparing
expected with observed after-period counts is the camera-effect step.
"""

import numpy as np
import pandas as pd


def eb_expected(
    before_mu: pd.Series,
    before_obs: pd.Series,
    after_mu: pd.Series,
    alpha: pd.Series | float,
) -> pd.DataFrame:
    """Per-site EB estimate carried into the after-period.

    All inputs are per site: `before_mu` and `after_mu` are the SPF's expected
    counts summed over the before- and after-period years, `before_obs` the
    observed before-period count, `alpha` the dispersion of the site's SPF.

    - `weight` w = 1 / (1 + alpha * before_mu): how much the SPF counts.
    - `eb_before` = w * before_mu + (1 - w) * before_obs, with variance
      (1 - w) * eb_before.
    - `ratio` r = after_mu / before_mu carries it forward: the SPF's year effects
      and any change in the site's year-matched features.
    - `expected_after` = r * eb_before, with variance r**2 * var_before.
    """
    if (before_mu <= 0).any() or (after_mu <= 0).any():
        raise ValueError("SPF expected counts must be positive.")
    if (before_obs < 0).any():
        raise ValueError("Observed counts must be nonnegative.")
    weight = 1 / (1 + alpha * before_mu)
    eb_before = weight * before_mu + (1 - weight) * before_obs
    var_before = (1 - weight) * eb_before
    ratio = after_mu / before_mu
    return pd.DataFrame(
        {
            "weight": weight,
            "eb_before": eb_before,
            "var_before": var_before,
            "ratio": ratio,
            "expected_after": ratio * eb_before,
            "var_after": ratio**2 * var_before,
        },
        index=before_mu.index,
    )


def site_period_sums(
    rows: pd.DataFrame, sites: pd.DataFrame, mu: pd.Series, y_col: str = "ksi"
) -> pd.DataFrame:
    """Sum SPF expectations and observed counts by site and period.

    `rows` are camera-site years with `site_id`, `year` and `y_col`; `mu` the SPF's
    prediction for each row. `sites` has `site_id`, `cohort` and `after_years`
    (from `comparison.treated_sites`). Before = years < cohort; after = cohort + 1
    to cohort + after_years; the activation year is in neither. Returns
    `before_mu`, `before_obs`, `after_mu` per site. Observed after-period counts
    are left out on purpose: they belong to the camera-effect step.
    """
    d = rows.assign(mu=np.asarray(mu, dtype=float)).merge(
        sites[["site_id", "cohort", "after_years"]], on="site_id", validate="many_to_one"
    )
    before = d["year"] < d["cohort"]
    after = (d["year"] > d["cohort"]) & (d["year"] <= d["cohort"] + d["after_years"])
    out = pd.DataFrame(
        {
            "before_mu": d[before].groupby("site_id")["mu"].sum(),
            "before_obs": d[before].groupby("site_id")[y_col].sum(),
            "after_mu": d[after].groupby("site_id")["mu"].sum(),
        }
    )
    missing = sites["site_id"][~sites["site_id"].isin(out.dropna().index)]
    if len(missing):
        raise ValueError(f"{len(missing)} sites have no before- or after-period years.")
    return out.reindex(sites["site_id"])


def after_period_counts(
    rows: pd.DataFrame, sites: pd.DataFrame, y_col: str = "ksi"
) -> pd.Series:
    """Observed `y_col` per site over the after-period (cohort + 1 to cohort +
    after_years), for the camera-effect step. Same windows as `site_period_sums`."""
    d = rows.merge(
        sites[["site_id", "cohort", "after_years"]], on="site_id", validate="many_to_one"
    )
    after = (d["year"] > d["cohort"]) & (d["year"] <= d["cohort"] + d["after_years"])
    return d[after].groupby("site_id")[y_col].sum().reindex(sites["site_id"], fill_value=0)


def cmf(observed: float, expected: float, var_expected: float) -> pd.Series:
    """Hauer's (1997) crash modification factor for a group of sites.

    `observed` (lambda) and `expected` (pi) are after-period totals over the group,
    `var_expected` the summed EB variance. theta = (lambda / pi) / (1 + Var(pi) / pi**2)
    corrects the small bias of the plain ratio. Var(theta) = theta**2 *
    (1 / lambda + Var(pi) / pi**2) / (1 + Var(pi) / pi**2)**2, treating lambda as
    Poisson. Returns `theta`, `sd`, a 95% interval and the plain ratio.
    """
    if observed <= 0 or expected <= 0:
        raise ValueError("Observed and expected totals must be positive.")
    rel = var_expected / expected**2
    theta = (observed / expected) / (1 + rel)
    sd = np.sqrt(theta**2 * (1 / observed + rel) / (1 + rel) ** 2)
    return pd.Series(
        {
            "observed": observed,
            "expected": expected,
            "theta": theta,
            "sd": sd,
            "ci_low": theta - 1.96 * sd,
            "ci_high": theta + 1.96 * sd,
            "plain_ratio": observed / expected,
        }
    )


def cmf_ratio(a: pd.Series, b: pd.Series) -> pd.Series:
    """theta_a / theta_b for two independent `cmf` results, with a 95% interval on
    the log scale (var(log theta) ~ (sd / theta)**2). Above 1: a's effect is weaker."""
    ratio = a["theta"] / b["theta"]
    se = np.sqrt((a["sd"] / a["theta"]) ** 2 + (b["sd"] / b["theta"]) ** 2)
    return pd.Series(
        {
            "ratio": ratio,
            "ci_low": ratio * np.exp(-1.96 * se),
            "ci_high": ratio * np.exp(1.96 * se),
        }
    )


def eb_by_site(
    rows: pd.DataFrame,
    sites: pd.DataFrame,
    spfs: dict,
    y_col: str = "ksi",
    scale: pd.Series | None = None,
) -> pd.DataFrame:
    """EB per site from per-facility SPFs (`site_period_sums` + `eb_expected`).

    `rows`: site-years with `site_id`, `year`, `facility`, `y_col` and the SPFs'
    features. `sites`: `site_id`, `cohort`, `after_years`, `facility`. `spfs`: fitted
    models by facility, each with `predict` and `result_.params["alpha"]`. `scale`
    optionally divides μ by a per-site factor (calibration sensitivities).
    """
    cam = rows[rows["site_id"].isin(sites["site_id"])]
    mu = pd.Series(np.nan, index=cam.index)
    for facility, model in spfs.items():
        idx = cam["facility"] == facility
        if idx.any():
            mu[idx] = model.predict(cam[idx])
    if scale is not None:
        mu = mu / cam["site_id"].map(scale).fillna(1.0)
    sums = site_period_sums(cam, sites, mu, y_col)
    alpha = (
        sites.set_index("site_id")["facility"]
        .map({f: m.result_.params["alpha"] for f, m in spfs.items()})
        .reindex(sums.index)
    )
    return sums.join(eb_expected(sums.before_mu, sums.before_obs, sums.after_mu, alpha))


def cmf_by_group(frame: pd.DataFrame, groups: dict) -> pd.DataFrame:
    """`cmf` for each named group: `groups` maps a name to a boolean mask over
    `frame`, which needs `after_obs`, `expected_after` and `var_after`."""
    return pd.DataFrame(
        {
            name: cmf(
                frame["after_obs"][mask].sum(),
                frame["expected_after"][mask].sum(),
                frame["var_after"][mask].sum(),
            )
            for name, mask in groups.items()
        }
    ).T
