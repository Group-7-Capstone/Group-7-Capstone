"""Staggered comparison with not-yet-treated camera sites (#87): ratio of ratios.

For each cohort, expected after-period crashes at treated sites are their own
before-period crashes times the change seen at comparison sites over the same
calendar years:

    expected_g = T_before,g × C_after,g / C_before,g

and θ = Σ observed / Σ expected over cohorts, on the same scale as a CMF (below 1
means fewer crashes than expected). Treated and comparison sites cover the same
years within a cohort, so site-years cancel. Intervals come from a site-cluster
bootstrap that resamples treated and comparison sites within each cohort.
"""

import numpy as np
import pandas as pd


def site_sums(
    stacked: pd.DataFrame,
    y_col: str,
    before: set[int],
    after: set[int],
    include: pd.Series | None = None,
) -> pd.DataFrame:
    """Per (cohort, role, site): `y_col` summed over the `before` and `after`
    event times. `include` (aligned with `stacked`) keeps only some rows' sites,
    e.g. one site type or comparison sites free of nearby cameras."""
    d = stacked if include is None else stacked[include]
    d = d[d["event_time"].isin(before | after)]
    period = np.where(d["event_time"].isin(after), "after", "before")
    out = (
        d.assign(period=period)
        .pivot_table(index=["cohort", "role", "site_id"], columns="period",
                     values=y_col, aggfunc="sum", fill_value=0)
        .reindex(columns=["before", "after"], fill_value=0)
    )
    return out.reset_index()


def ratio_of_ratios(sums: pd.DataFrame) -> pd.Series:
    """θ = Σ observed ÷ Σ expected over cohorts, from `site_sums` output.

    A cohort counts only if it has treated sites and comparison sites with
    before-period crashes. Returns `observed`, `expected`, `theta` and `cohorts`.
    """
    by = sums.groupby(["cohort", "role"])[["before", "after"]].sum().unstack("role")
    usable = (
        by[("before", "comparison")].gt(0)
        & by[("before", "treated")].notna()
        & by[("after", "comparison")].notna()
    )
    by = by[usable]
    expected = by[("before", "treated")] * by[("after", "comparison")] / by[("before", "comparison")]
    observed = by[("after", "treated")]
    return pd.Series({
        "observed": observed.sum(),
        "expected": expected.sum(),
        "theta": observed.sum() / expected.sum() if expected.sum() > 0 else np.nan,
        "cohorts": int(usable.sum()),
    })


def bootstrap_theta(
    sums: pd.DataFrame, reps: int, seed: int, level: float = 0.95
) -> pd.Series:
    """θ with a percentile interval from resampling sites, with replacement, within
    each (cohort, role). Returns `theta`, `ci_low`, `ci_high` and `reps_used`."""
    rng = np.random.default_rng(seed)
    point = ratio_of_ratios(sums)
    groups = [g for _, g in sums.groupby(["cohort", "role"])]
    draws = []
    for _ in range(reps):
        sample = pd.concat(
            [g.iloc[rng.integers(0, len(g), len(g))] for g in groups], ignore_index=True
        )
        draws.append(ratio_of_ratios(sample)["theta"])
    draws = np.asarray(draws, dtype=float)
    draws = draws[np.isfinite(draws)]
    tail = (1 - level) / 2 * 100
    return pd.Series({
        **point,
        "ci_low": np.percentile(draws, tail),
        "ci_high": np.percentile(draws, 100 - tail),
        "reps_used": len(draws),
    })
