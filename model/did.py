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
    by = by.reindex(columns=pd.MultiIndex.from_product(
        [["before", "after"], ["comparison", "treated"]]))  # a role may be filtered out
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
    each (cohort, role). Returns `theta`, `ci_low`, `ci_high` and `reps_used`; the
    interval is NA when no draw has a usable cohort.

    Each draw resamples site rows within every (cohort, role), in a fixed order, and
    recomputes `ratio_of_ratios` from the resampled before/after totals. Only the
    summing is vectorized, so results match the plain per-draw implementation.
    """
    rng = np.random.default_rng(seed)
    point = ratio_of_ratios(sums)
    keys, before, after = [], [], []
    for key, g in sums.groupby(["cohort", "role"]):
        keys.append(key)
        before.append(g["before"].to_numpy())
        after.append(g["after"].to_numpy())
    tot_b = np.zeros((len(keys), reps))
    tot_a = np.zeros((len(keys), reps))
    for r in range(reps):
        for k, (b, a) in enumerate(zip(before, after)):
            idx = rng.integers(0, len(b), len(b))
            tot_b[k, r], tot_a[k, r] = b[idx].sum(), a[idx].sum()
    row = {key: k for k, key in enumerate(keys)}
    observed = np.zeros(reps)
    expected = np.zeros(reps)
    for cohort in sorted({c for c, _ in keys}):
        t, c = row.get((cohort, "treated")), row.get((cohort, "comparison"))
        if t is None or c is None:
            continue
        usable = tot_b[c] > 0
        safe = np.where(usable, tot_b[c], 1.0)
        expected += np.where(usable, tot_b[t] * tot_a[c] / safe, 0.0)
        observed += np.where(usable, tot_a[t], 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = observed / expected
    draws = draws[np.isfinite(draws)]
    tail = (1 - level) / 2 * 100
    # No usable cohort (e.g. every comparison site filtered out): not estimable.
    low, high = (np.percentile(draws, [tail, 100 - tail]) if len(draws) else (np.nan, np.nan))
    return pd.Series({**point, "ci_low": low, "ci_high": high, "reps_used": len(draws)})


def theta_by_group(
    stacked: pd.DataFrame,
    y_col: str,
    windows: dict,
    groups: dict,
    reps: int,
    seed: int,
    include: pd.Series | None = None,
) -> pd.DataFrame:
    """`bootstrap_theta` for each named group of treated sites.

    `groups` maps a name to a boolean mask over `stacked` that selects treated
    rows; comparison rows always count. `windows` has `before` and `after` event
    times. `include` optionally filters rows first (e.g. drop co-treated sites).
    """
    keep = pd.Series(True, index=stacked.index) if include is None else include
    comp = stacked["role"] == "comparison"
    return pd.DataFrame({
        name: bootstrap_theta(
            site_sums(stacked, y_col, windows["before"], windows["after"],
                      keep & (comp | mask)),
            reps, seed,
        )
        for name, mask in groups.items()
    }).T
