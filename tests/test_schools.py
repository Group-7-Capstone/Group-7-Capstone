"""Tests for school-zone eligibility (#97)."""

import pandas as pd
import pytest

from preprocessing.schools import nearest_school_ft, school_points


def test_school_points_reads_state_plane_coordinates_and_drops_missing():
    raw = pd.DataFrame({"facname": ["A", "B"], "facsubgrp": ["PUBLIC K-12 SCHOOLS"] * 2,
                        "xcoord": ["999246.7", None], "ycoord": ["221245.5", "1"]})
    out = school_points(raw)
    assert out.facname.tolist() == ["A"]
    assert out.x.iloc[0] == pytest.approx(999246.7)


def test_nearest_school_ft():
    sites = pd.DataFrame({"x": [0.0, 5000.0], "y": [0.0, 0.0]})
    schools = pd.DataFrame({"x": [1000.0, 2000.0], "y": [0.0, 0.0]})
    assert nearest_school_ft(sites, schools).tolist() == [1000.0, 3000.0]
