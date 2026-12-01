"""Empirical Bayes expected counts (Hauer 1997), step 2 of `model/EB_AND_SITING.md`.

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
