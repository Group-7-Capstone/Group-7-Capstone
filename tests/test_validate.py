"""Tests for temporal validation metrics in validation/."""

import numpy as np
import pandas as pd

from model.count_models import HistoryRanker
from validation.validate import (
    ValidationConfig,
    calibration_table,
    evaluate,
    expanding_window_splits,
    poisson_deviance,
    poisson_interval,
    pooled_holdout,
    top_k_capture,
    top_k_totals,
)


def test_top_k_capture_counts_highest_predictions():
    y = pd.Series([5, 3, 0, 2])
    pred = pd.Series([0.9, 0.1, 0.5, 0.2])

    assert top_k_capture(y, pred, 1) == 0.5
    assert top_k_capture(y, pred, 3) == 0.7
    assert top_k_capture(y, pred, 10) == 1.0


def test_top_k_capture_splits_ties_at_the_cutoff():
    y = pd.Series([4, 2, 2])
    pred = pd.Series([1.0, 1.0, 0.0])

    assert top_k_capture(y, pred, 1) == 0.375  # half of the tied pair's 6, out of 8


def test_calibration_table_uneven_quantiles_isolate_the_top():
    pred = pd.Series(np.arange(1000, dtype=float))
    y = pd.Series((np.arange(1000) >= 990).astype(float))

    table = calibration_table(y, pred, (0.0, 0.9, 0.99, 1.0))

    assert table["n"].tolist() == [900, 90, 10]
    assert table["mean_pred"].iloc[-1] == 994.5
    assert table["mean_obs"].tolist() == [0, 0, 1]
    assert (table["obs_low"] <= table["mean_obs"]).all()
    assert (table["obs_high"] >= table["mean_obs"]).all()


def test_top_k_totals_compares_predicted_and_observed():
    y = pd.Series([1, 0, 0, 2])
    pred = pd.Series([3.0, 2.0, 1.0, 0.5])

    assert top_k_totals(y, pred, 2) == (5.0, 1.0)


def test_poisson_interval_known_values():
    low, high = poisson_interval([0, 10])

    assert low[0] == 0 and abs(high[0] - 3.689) < 1e-3
    assert abs(low[1] - 4.795) < 1e-3 and abs(high[1] - 18.390) < 1e-3


def _panel():
    return pd.DataFrame(
        {
            "site_id": [0, 1, 0, 1, 0, 1],
            "year": [2023, 2023, 2024, 2024, 2025, 2025],
            "ksi": [1, 0, 2, 0, 1, 1],
            "ksi_lag3": [3, 0, 3, 0, 4, 0],
        }
    )


def test_expanding_window_never_trains_on_the_test_year():
    for year, train, test in expanding_window_splits(_panel(), (2024, 2025)):
        assert train["year"].max() < year
        assert (test["year"] == year).all()


def test_evaluate_reports_each_test_year():
    config = ValidationConfig(test_years=(2024, 2025), top_k=(1,))

    capture, calibration, predictions = evaluate(
        lambda: HistoryRanker("ksi_lag3", 3), _panel(), config
    )

    assert capture.set_index("test_year")["capture"].to_dict() == {2024: 1.0, 2025: 0.5}
    assert set(calibration["test_year"]) == {2024, 2025}
    assert len(predictions) == 4


def test_poisson_deviance_is_zero_for_perfect_and_matches_formula():
    y = pd.Series([0, 1, 3])
    assert np.isclose(poisson_deviance(y, y), 0)
    pred = pd.Series([0.5, 2.0, 3.0])
    expected = 2 * np.mean([0.5, np.log(1 / 2) + 1, 0])
    assert np.isclose(poisson_deviance(y, pred), expected)


def test_pooled_holdout_scores_from_window_start_and_sums_sites():
    metrics, totals = pooled_holdout(
        lambda: HistoryRanker("ksi_lag3", 3), _panel(), (2024, 2025), (1,)
    )
    totals = totals.set_index("site_id")

    # Observed: site 0 = 2 + 1, site 1 = 0 + 1. Predicted from the 2024 rows only
    # (lags end before the window): site 0 = 3/3 * 2 years, site 1 = 0.
    assert totals["ksi"].to_dict() == {0: 3, 1: 1}
    assert totals["pred"].to_dict() == {0: 2.0, 1: 0.0}
    capture = metrics.query("metric == 'capture'")["value"].iloc[0]
    assert capture == 0.75


def test_site_holdout_mask_keeps_sites_whole():
    from validation.validate import site_holdout_mask

    groups = pd.Series(np.repeat(np.arange(100), 3))
    mask = site_holdout_mask(groups, 0.2, seed=1)
    held = pd.Series(mask).groupby(groups).agg(["all", "any"])
    assert (held["all"] == held["any"]).all()  # every site is fully in or out
    assert held["all"].sum() == 20
    assert (mask == site_holdout_mask(groups, 0.2, seed=1)).all()


def test_cure_table_accumulates_by_value_with_band():
    from validation.validate import cure_table

    y = pd.Series([1, 0, 2, 0])
    pred = pd.Series([0.5, 0.5, 1.0, 1.0])
    by = pd.Series([2.0, 1.0, 2.0, 3.0])
    t = cure_table(y, pred, by)
    assert t.by.tolist() == [1.0, 2.0, 3.0]
    # residuals: by=1 -> -0.5; by=2 -> 0.5 + 1.0; by=3 -> -1.0
    assert np.allclose(t.cum_resid, [-0.5, 1.0, 0.0])
    assert t.cum_rows.tolist() == [1, 3, 4]
    assert t.band.iloc[-1] == 0  # the band closes at the end
    assert (t.band >= 0).all()
