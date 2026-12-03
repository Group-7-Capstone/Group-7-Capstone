"""Tests for the #90 robustness pieces: Vision Zero co-treatment, camera catchments and
per-group θ."""

import json

import numpy as np
import pandas as pd
import pytest

from preprocessing.config import SiteConfig


def test_project_geometries_reads_both_geometry_sources_and_drops_bad_rows():
    from preprocessing.vision_zero import project_geometries

    geo = pd.DataFrame({
        "the_geom": [json.dumps({"type": "Point", "coordinates": [-73.99, 40.73]}), None,
                     json.dumps({"type": "Point", "coordinates": [-73.98, 40.74]})],
        "end_date": ["2020-05-01T00:00:00", "2021-01-01", "1899-12-30T00:00:00"],
    })
    out = project_geometries(geo, "sip", "end_date", "the_geom", SiteConfig())
    assert out.year.tolist() == [2020]  # no geometry and placeholder date dropped
    assert out.crs.to_string() == SiteConfig().crs
    assert 980_000 < out.geometry.x.iloc[0] < 1_000_000  # Manhattan, state-plane feet

    xy = pd.DataFrame({"x": ["1006900.5"], "y": ["236342.2"], "date": ["2019-07-10"]})
    pts = project_geometries(xy, "raised", "date", "xy_2263", SiteConfig())
    assert pts.geometry.x.iloc[0] == pytest.approx(1006900.5)


def test_site_projects_and_cotreatment_window():
    import geopandas as gpd

    from preprocessing.vision_zero import flag_cotreated, site_projects

    sites = pd.DataFrame({"site_id": [1, 2], "x": [0.0, 1000.0], "y": [0.0, 0.0]})
    projects = gpd.GeoDataFrame({"project_type": ["lpi", "humps"], "year": [2018, 2024]},
                                geometry=gpd.points_from_xy([100.0, 1100.0], [0.0, 0.0]),
                                crs="EPSG:2263")
    near = site_projects(sites, projects, radius_ft=150)
    assert set(map(tuple, near[["site_id", "year"]].to_numpy())) == {(1, 2018), (2, 2024)}
    stacked = pd.DataFrame({"cohort": [2020, 2020, 2020], "site_id": [1, 1, 2]})
    # window 2016-2022: site 1's 2018 project counts; site 2's 2024 project doesn't
    assert flag_cotreated(stacked, near, (-4, 2)).tolist() == [True, True, False]


def test_catchment_rows_sums_sites_near_the_camera_point():
    from preprocessing.comparison import catchment_rows

    rows = pd.DataFrame({"site_id": [1, 2, 3] * 2, "year": [2020] * 3 + [2021] * 3,
                         "x": [0.0, 200.0, 900.0] * 2, "y": [0.0] * 6,
                         "injury": [1, 2, 4, 0, 1, 1], "facility": ["intersection"] * 6})
    treated = pd.DataFrame({"site_id": [1], "camera_x": [50.0], "camera_y": [0.0]})
    out = catchment_rows(rows, treated, 300, ["injury"]).set_index("year")
    # sites 1 and 2 are within 300 ft of (50, 0); site 3 is not
    assert out.loc[2020, "injury"] == 3 and out.loc[2021, "injury"] == 1
    assert out.catchment_sites.unique().tolist() == [2]
    assert out.facility.unique().tolist() == ["intersection"]


def test_theta_by_group_matches_bootstrap_theta():
    from model.did import bootstrap_theta, site_sums, theta_by_group

    rng = np.random.default_rng(3)
    rows = []
    for site in range(120):
        role = "treated" if site < 60 else "comparison"
        kind = "a" if site % 2 else "b"
        for et in (-2, 1):
            rows.append({"cohort": 2020, "role": role, "site_id": site, "event_time": et,
                         "injury": rng.poisson(3), "kind": kind})
    s = pd.DataFrame(rows)
    groups = {"all": pd.Series(True, index=s.index), "a": s.kind == "a"}
    out = theta_by_group(s, "injury", dict(before={-2}, after={1}), groups, reps=50, seed=4)
    direct = bootstrap_theta(site_sums(s, "injury", {-2}, {1}), 50, 4)
    assert out.loc["all", "theta"] == pytest.approx(direct.theta)
    assert out.loc["a", "observed"] < out.loc["all", "observed"]
