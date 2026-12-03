"""Tests for crashes by approach at single-approach speed-camera sites (#99)."""

import pandas as pd

from preprocessing.approaches import (
    approach_site_years,
    approach_stacked,
    classify_approaches,
    crash_directions,
)
from preprocessing.config import PanelConfig


def test_crash_directions_maps_codes_and_drops_unknown():
    v = pd.DataFrame({"collision_id": ["1", "1", "2", "3"],
                      "travel_direction": ["North", "Southwest", "Unknown", None]})
    out = crash_directions(v)
    assert out.to_dict() == {1: frozenset({"N", "SW"})}


def test_classify_approaches_enforced_wins_then_opposite():
    enforced = pd.Series(["N", "N", "N", "E"])
    dirs = pd.Series([frozenset({"N", "E"}), frozenset({"S"}), frozenset({"E"}), None])
    assert classify_approaches(enforced, dirs).tolist() == [
        "enforced", "opposite", "cross", "unknown"]


def test_approach_site_years_counts_injury_crashes_on_a_full_grid():
    cfg = PanelConfig()
    crashes = pd.DataFrame({
        "site_id": [7, 7, 7],
        "collision_id": [1, 2, 3],
        "crash_date": pd.to_datetime(["2020-03-01", "2020-05-01", "2020-06-01"]),
        "number_of_persons_injured": [1, 0, 2],
        "ksi": [False, False, False],
    })
    enforced = pd.DataFrame({"site_id": [7], "enforced": ["N"]})
    dirs = pd.Series({1: frozenset({"N"}), 2: frozenset({"N"}), 3: frozenset({"S"})})
    out = approach_site_years(crashes, enforced, dirs, cfg).set_index(["year", "approach"])
    assert out.loc[(2020, "enforced"), "injury"] == 1  # crash 2 had no injury
    assert out.loc[(2020, "opposite"), "injury"] == 1
    assert len(out) == (cfg.last_year - cfg.first_year + 1) * 4


def test_approach_stacked_pairs_enforced_and_comparison_rows():
    stacked = pd.DataFrame({"cohort": [2020, 2020], "role": ["treated", "comparison"],
                            "site_id": [7, 9], "year": [2017, 2017], "event_time": [-3, -3]})
    counts = pd.DataFrame({"site_id": [7] * 4, "year": [2017] * 4,
                           "approach": ["enforced", "opposite", "cross", "unknown"],
                           "injury": [3, 1, 2, 0]})
    out = approach_stacked(stacked, counts, "opposite").set_index("role")
    assert out.loc["treated", "injury"] == 3 and out.loc["comparison", "injury"] == 1
    assert set(out.site_id) == {7}
