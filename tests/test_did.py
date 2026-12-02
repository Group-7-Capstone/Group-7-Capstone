"""Tests for model/did.py and preprocessing.comparison.stacked_cohorts (#87)."""

import numpy as np
import pandas as pd
import pytest

from model.did import bootstrap_theta, ratio_of_ratios, site_sums


def _stacked():
    # One cohort. Treated: 2 sites, 4 crashes before -> 3 after.
    # Comparison: 2 sites, 10 before -> 5 after (halved), so expected = 4 * 0.5 = 2.
    rows = []
    for site, role, b, a in [(1, "treated", 3, 2), (2, "treated", 1, 1),
                             (3, "comparison", 6, 3), (4, "comparison", 4, 2)]:
        rows += [{"cohort": 2020, "role": role, "site_id": site, "event_time": -2, "injury": b},
                 {"cohort": 2020, "role": role, "site_id": site, "event_time": 1, "injury": a}]
    return pd.DataFrame(rows)


def test_ratio_of_ratios_hand_computed():
    sums = site_sums(_stacked(), "injury", before={-2}, after={1})
    out = ratio_of_ratios(sums)
    assert out.expected == pytest.approx(2.0)
    assert out.observed == 3
    assert out.theta == pytest.approx(1.5)


def test_ratio_of_ratios_sums_over_cohorts():
    a = _stacked()
    b = _stacked().assign(cohort=2021)
    b.loc[b.role == "treated", "injury"] *= 2  # treated 8 before, 6 after
    sums = site_sums(pd.concat([a, b]), "injury", before={-2}, after={1})
    out = ratio_of_ratios(sums)
    # expected 2 + 4 = 6; observed 3 + 6 = 9
    assert out.theta == pytest.approx(1.5) and out.cohorts == 2


def test_site_sums_respects_event_times_and_include():
    s = _stacked()
    s = pd.concat([s, s[s.event_time == -2].assign(event_time=-1, injury=100)])
    sums = site_sums(s, "injury", before={-2}, after={1})  # -1 (anticipation) ignored
    assert sums.before.sum() == 14 and sums.after.sum() == 8
    only = site_sums(s, "injury", {-2}, {1}, include=s.site_id != 4)
    assert set(only.site_id) == {1, 2, 3}


def test_bootstrap_interval_contains_point_and_is_reproducible():
    rng = np.random.default_rng(0)
    rows = []
    for site in range(200):
        role = "treated" if site < 100 else "comparison"
        rows += [{"cohort": 2020, "role": role, "site_id": site, "event_time": -2,
                  "injury": rng.poisson(2)},
                 {"cohort": 2020, "role": role, "site_id": site, "event_time": 1,
                  "injury": rng.poisson(2)}]
    sums = site_sums(pd.DataFrame(rows), "injury", {-2}, {1})
    a = bootstrap_theta(sums, reps=200, seed=1)
    b = bootstrap_theta(sums, reps=200, seed=1)
    assert a.ci_low < a.theta < a.ci_high
    assert a.ci_low == b.ci_low and a.reps_used == 200


def test_stacked_cohorts_roles_windows_and_exclusions():
    from preprocessing.comparison import stacked_cohorts
    from preprocessing.config import PanelConfig, StaggeredConfig

    d = pd.to_datetime
    treated = pd.DataFrame({
        "site_id": [1, 2, 3, 4, 5, 6],
        "cohort": [2020, 2020, 2020, 2024, 2023, 2026],
        "neighbor_status": ["isolated", "neighbor_already_active", "cluster",
                            "neighbor_already_active", "isolated", "isolated"],
        "left_censored": [False, False, False, False, False, False],
        # site 3 stops ticketing in 2021, before the end of its after window
        "last_ticket_date": d(["2026-01-01", "2026-01-01", "2021-06-01",
                               "2026-01-01", "2026-01-01", "2026-06-01"]),
    })
    rows = pd.DataFrame([(s, y, 1) for s in range(1, 7) for y in range(2017, 2026)],
                        columns=["site_id", "year", "injury"])
    cfg = StaggeredConfig(first_cohort=2020, last_cohort=2020)
    out = stacked_cohorts(rows, treated, cfg, PanelConfig())
    roles = out.groupby("site_id").role.first().to_dict()
    # 1 is first-camera; 2 isn't (marginal); 3 stopped early; 4 and 6 activate >= 2024
    # (2020 + 2 after + 1 anticipation + 1); 5 activates 2023, too soon.
    assert roles == {1: "treated", 4: "comparison", 6: "comparison"}
    # before 2017-2018 (2019 anticipation, 2020 activation dropped); after 2021-2022
    assert sorted(out.event_time.unique()) == [-3, -2, 1, 2]


def test_bootstrap_not_estimable_without_comparison_before_crashes():
    s = _stacked()
    s.loc[s.role == "comparison", "injury"] = 0
    out = bootstrap_theta(site_sums(s, "injury", {-2}, {1}), reps=20, seed=1)
    assert np.isnan(out.theta) and np.isnan(out.ci_low) and out.reps_used == 0


def test_ratio_of_ratios_without_any_comparison_rows():
    s = _stacked()
    out = ratio_of_ratios(site_sums(s, "injury", {-2}, {1}, include=s.role == "treated"))
    assert np.isnan(out.theta) and out.cohorts == 0
