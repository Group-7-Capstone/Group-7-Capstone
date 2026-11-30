"""Tests for nearby speed cameras (preprocessing/camera_neighbors.py)."""

import pandas as pd
from pyproj import Transformer

from preprocessing.camera_neighbors import (
    merge_camera_locations,
    neighbor_pairs,
    neighbor_status,
)
from preprocessing.config import CameraNeighborConfig, SiteConfig

CONFIG = CameraNeighborConfig()
TO_LONLAT = Transformer.from_crs(SiteConfig().crs, "EPSG:4326", always_xy=True)
X0, Y0 = 1_000_000.0, 200_000.0  # Manhattan, in EPSG:2263 feet


def _row(query, dx, act, last="2026-01-01", censored=False, kind="Speed"):
    lon, lat = TO_LONLAT.transform(X0 + dx, Y0)
    return {
        "search_query": query,
        "camera_type": kind,
        "Latitude": lat,
        "Longitude": lon,
        "inferred_activation_date": act,
        "last_ticket_date": last,
        "left_censored": censored,
        "activation_confidence": "high",
    }


def _cameras(rows):
    return merge_camera_locations(pd.DataFrame(rows), CONFIG)


def _status(rows):
    cameras = _cameras(rows)
    out = neighbor_status(cameras, neighbor_pairs(cameras, CONFIG), CONFIG)
    return out.set_index("search_queries")


def test_merge_keeps_speed_inside_nyc_and_merges_close_locations():
    rows = [
        _row("A", 0, "2020-03-01"),
        _row("A typo", 50, "2019-09-01", last="2027-01-01"),
        _row("B", 5000, "2021-01-01"),
        _row("Red", 300, "2020-01-01", kind="Red Light"),
        {**_row("UK", 0, "2020-01-01"), "Latitude": 54.27, "Longitude": -0.92},
    ]
    cameras = _cameras(rows)
    assert len(cameras) == 2
    merged = cameras[cameras["n_locations"] == 2].iloc[0]
    assert merged["activation_date"] == pd.Timestamp("2019-09-01")
    assert merged["last_ticket_date"] == pd.Timestamp("2027-01-01")
    assert merged["search_queries"] == "A typo | A"


def test_status_already_active_cluster_isolated():
    out = _status(
        [
            _row("old", 0, "2018-01-01"),
            _row("new", 1000, "2021-01-01"),  # old camera 1,000 ft away
            _row("pair1", 20000, "2020-01-01"),
            _row("pair2", 21000, "2020-02-01"),  # within 90 days of pair1
            _row("alone", 40000, "2020-01-01"),
        ]
    )
    assert out.loc["new", "neighbor_status"] == "neighbor_already_active"
    assert round(out.loc["new", "nearest_active_ft"]) == 1000
    assert out.loc["pair1", "neighbor_status"] == "cluster"
    assert out.loc["alone", "neighbor_status"] == "isolated"
    assert pd.isna(out.loc["alone", "nearest_active_ft"])
    # old camera gets "new" as a later neighbor
    assert out.loc["old", "n_later_neighbors"] == 1
    assert out.loc["old", "first_later_neighbor_date"] == pd.Timestamp("2021-01-01")


def test_stopped_or_distant_camera_is_not_an_active_neighbor():
    out = _status(
        [
            _row("stopped", 0, "2017-01-01", last="2019-01-01"),
            _row("far", 3000, "2017-01-01"),  # beyond 1/4 mi, within search
            _row("new", 1000, "2021-01-01"),
        ]
    )
    assert out.loc["new", "neighbor_status"] == "isolated"
    assert round(out.loc["new", "nearest_active_ft"]) == 2000


def test_left_censored_counts_as_neighbor_but_has_no_status():
    out = _status(
        [
            _row("censored", 0, "2016-06-13", censored=True),
            _row("new", 1000, "2021-01-01"),
        ]
    )
    assert out.loc["new", "neighbor_status"] == "neighbor_already_active"
    assert pd.isna(out.loc["censored", "neighbor_status"])
