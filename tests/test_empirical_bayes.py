import numpy as np
import pandas as pd
import pytest

from model.empirical_bayes import eb_expected, site_period_sums


def test_eb_expected_hand_computed():
    # alpha 0.5, mu 2 over the before-period: w = 1 / (1 + 1) = 0.5.
    out = eb_expected(pd.Series([2.0]), pd.Series([6]), pd.Series([3.0]), 0.5).iloc[0]
    assert out.weight == pytest.approx(0.5)
    assert out.eb_before == pytest.approx(4.0)  # halfway between 2 and 6
    assert out.var_before == pytest.approx(2.0)  # (1 - 0.5) * 4
    assert out.ratio == pytest.approx(1.5)
    assert out.expected_after == pytest.approx(6.0)
    assert out.var_after == pytest.approx(4.5)  # 1.5**2 * 2


def test_eb_expected_weight_limits():
    # Tiny mu: EB leans on the SPF. Huge mu: EB leans on the site's own record.
    alpha = pd.Series([1.0, 100.0])  # per-site dispersion, as when SPFs differ
    out = eb_expected(pd.Series([1e-4, 1e4]), pd.Series([5, 5]), pd.Series([1e-4, 1e4]), alpha)
    assert out.eb_before.iloc[0] == pytest.approx(1e-4, abs=1e-3)
    assert out.eb_before.iloc[1] == pytest.approx(5, abs=1e-2)


def test_eb_expected_rejects_bad_inputs():
    with pytest.raises(ValueError):
        eb_expected(pd.Series([0.0]), pd.Series([1]), pd.Series([1.0]), 1.0)
    with pytest.raises(ValueError):
        eb_expected(pd.Series([1.0]), pd.Series([-1]), pd.Series([1.0]), 1.0)


def test_site_period_sums_excludes_activation_year_and_after_window():
    rows = pd.DataFrame({"site_id": [1] * 6, "year": range(2017, 2023),
                         "ksi": [1, 2, 9, 0, 1, 5]})
    sites = pd.DataFrame({"site_id": [1], "cohort": [2019], "after_years": [2]})
    out = site_period_sums(rows, sites, pd.Series(np.full(6, 0.5)))
    # Before 2017-18; 2019 (activation) excluded; after 2020-21; 2022 is past the window.
    assert out.loc[1].tolist() == [1.0, 3, 1.0]
    assert "after_obs" not in out


def test_site_period_sums_requires_both_periods():
    rows = pd.DataFrame({"site_id": [1, 1], "year": [2018, 2019], "ksi": [0, 0]})
    sites = pd.DataFrame({"site_id": [1], "cohort": [2018], "after_years": [1]})
    with pytest.raises(ValueError, match="no before"):
        site_period_sums(rows, sites, pd.Series([0.1, 0.1]))


def test_cmf_hand_computed():
    from model.empirical_bayes import cmf

    out = cmf(80, 100.0, 25.0)  # Var(pi)/pi^2 = 0.0025
    assert out.plain_ratio == pytest.approx(0.8)
    assert out.theta == pytest.approx(0.8 / 1.0025)
    sd = np.sqrt(out.theta**2 * (1 / 80 + 0.0025) / 1.0025**2)
    assert out.sd == pytest.approx(sd)
    assert out.ci_low == pytest.approx(out.theta - 1.96 * sd)
    with pytest.raises(ValueError):
        cmf(0, 100.0, 1.0)


def test_cmf_ratio_of_equal_effects_is_one():
    from model.empirical_bayes import cmf, cmf_ratio

    a = cmf(50, 100.0, 10.0)
    r = cmf_ratio(a, a)
    assert r.ratio == pytest.approx(1.0)
    assert r.ci_low < 1 < r.ci_high


def test_after_period_counts_uses_after_window():
    from model.empirical_bayes import after_period_counts

    rows = pd.DataFrame({"site_id": [1] * 6 + [2], "year": [*range(2017, 2023), 2020],
                         "ksi": [1, 2, 9, 4, 1, 5, 0]})
    sites = pd.DataFrame({"site_id": [1, 2], "cohort": [2019, 2019], "after_years": [2, 1]})
    out = after_period_counts(rows, sites)
    assert out.tolist() == [5, 0]  # site 1: 2020-21 = 4 + 1; site 2: 2020 = 0


class _FakeSPF:
    """A fitted-SPF stand-in: constant mu per row, fixed alpha."""

    def __init__(self, mu, alpha):
        self.mu, self.result_ = mu, type("R", (), {"params": {"alpha": alpha}})()

    def predict(self, X):
        return pd.Series(self.mu, index=X.index)


def test_eb_by_site_uses_each_facility_spf_and_scale():
    from model.empirical_bayes import eb_by_site

    rows = pd.DataFrame({"site_id": [1] * 4 + [2] * 4, "year": [2017, 2018, 2019, 2020] * 2,
                         "facility": ["intersection"] * 4 + ["mid-block"] * 4,
                         "ksi": [1, 1, 0, 0, 0, 0, 0, 1]})
    sites = pd.DataFrame({"site_id": [1, 2], "cohort": [2019, 2019], "after_years": [1, 1],
                          "facility": ["intersection", "mid-block"]})
    spfs = {"intersection": _FakeSPF(0.5, 1.0), "mid-block": _FakeSPF(0.1, 2.0)}
    out = eb_by_site(rows, sites, spfs)
    # Site 1: M = 1.0, w = 1/(1+1) = 0.5, EB = 0.5*1 + 0.5*2 = 1.5, r = 0.5.
    assert out.loc[1, "eb_before"] == pytest.approx(1.5)
    assert out.loc[1, "expected_after"] == pytest.approx(0.75)
    # Site 2 uses the mid-block SPF: M = 0.2, w = 1/(1+0.4).
    assert out.loc[2, "weight"] == pytest.approx(1 / 1.4)
    halved = eb_by_site(rows, sites, spfs, scale=pd.Series({1: 2.0}))
    assert halved.loc[1, "before_mu"] == pytest.approx(0.5)
    assert halved.loc[2, "before_mu"] == pytest.approx(0.2)


def test_cmf_by_group_matches_cmf():
    from model.empirical_bayes import cmf, cmf_by_group

    frame = pd.DataFrame({"after_obs": [3, 5], "expected_after": [4.0, 6.0],
                          "var_after": [1.0, 2.0], "g": ["a", "b"]})
    out = cmf_by_group(frame, {"a": frame.g == "a", "all": frame.g.notna()})
    assert out.loc["all", "theta"] == pytest.approx(cmf(8, 10.0, 3.0).theta)
    assert out.loc["a", "observed"] == 3
