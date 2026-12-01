import numpy as np
import pandas as pd
import pytest

from preprocessing.comparison import comparison_sites, exposure_status
from preprocessing.config import SiteConfig


def inputs():
    sites = pd.DataFrame({"site_id": [7, 8, 9, 10],
                          "x": [0., 1000., 1001., 3000.], "y": [0.] * 4})
    cameras = pd.DataFrame({"site_id": pd.Series([7, pd.NA], dtype="Int64"),
                            "x": [0., 3000.], "y": [0., 0.],
                            "activation_date": pd.to_datetime(["2020-06-01", "2016-08-01"])})
    return sites, cameras


def panel_for(sites, years=range(2017, 2026)):
    return pd.DataFrame([(s, y) for s in sites.site_id for y in years],
                        columns=["site_id", "year"])


def test_boundary_and_unmatched_camera():
    sites, cams = inputs()
    result = comparison_sites(sites, cams, SiteConfig(), buffer_ft=1000)
    assert result.comparison_eligible.tolist() == [False, False, True, False]
    assert result.site_id.tolist() == sites.site_id.tolist()
    assert result.nearest_camera_ft.tolist() == [0., 1000., 1001., 0.]
    assert "comparison_eligible" not in sites


def test_no_buffer_is_not_zero_buffer():
    sites, cams = inputs()
    no_buffer = comparison_sites(sites, cams, SiteConfig(), buffer_ft=None)
    zero = comparison_sites(sites, cams, SiteConfig(), buffer_ft=0)
    assert no_buffer.comparison_eligible.tolist() == [False, True, True, True]
    assert zero.comparison_eligible.tolist() == [False, True, True, False]


def test_duplicate_camera_coordinates_do_not_change_eligibility():
    sites, cams = inputs()
    a = comparison_sites(sites, cams, SiteConfig(), buffer_ft=1000)
    b = comparison_sites(sites, pd.concat([cams, cams]), SiteConfig(), buffer_ft=1000)
    pd.testing.assert_frame_equal(a, b)


def test_empty_camera_pool_and_monotonic_buffers():
    sites, cams = inputs()
    empty = comparison_sites(sites, cams.iloc[:0], SiteConfig(), buffer_ft=1000)
    assert empty.comparison_eligible.all()
    assert np.isinf(empty.nearest_camera_ft).all()
    masks = [comparison_sites(sites, cams, SiteConfig(), buffer_ft=b).comparison_eligible
             for b in [None, 500, 1000, 1500]]
    assert all((~b | a).all() for a, b in zip(masks, masks[1:]))


@pytest.mark.parametrize("radius", [-1, np.nan, np.inf])
def test_invalid_radius(radius):
    with pytest.raises(ValueError):
        comparison_sites(*inputs(), SiteConfig(), buffer_ft=radius)


def test_mismatched_sites_missing_coordinates_and_crs_fail_closed():
    sites, cams = inputs()
    with pytest.raises(ValueError, match="IDs"):
        comparison_sites(sites.iloc[1:], cams, SiteConfig(), buffer_ft=1000)
    with pytest.raises(ValueError, match="coordinates"):
        comparison_sites(sites, cams.assign(x=np.nan), SiteConfig(), buffer_ft=1000)
    with pytest.raises(ValueError, match="EPSG"):
        comparison_sites(sites, cams, SiteConfig(crs="EPSG:26918"), buffer_ft=1000)


def test_first_exposure_is_earliest_camera_within_buffer():
    sites, cams = inputs()
    # A second, earlier camera 600 ft from site 8 only.
    cams = pd.concat([cams, pd.DataFrame({
        "site_id": pd.Series([pd.NA], dtype="Int64"), "x": [1600.], "y": [0.],
        "activation_date": pd.to_datetime(["2019-03-01"])})], ignore_index=True)
    flags = comparison_sites(sites, cams, SiteConfig(), buffer_ft=1000)
    assert flags.first_exposure_date.tolist() == pd.to_datetime(
        ["2020-06-01", "2019-03-01", "2019-03-01", "2016-08-01"]).tolist()
    # Static flags are unchanged by the extra column.
    assert flags.comparison_eligible.tolist() == [False, False, False, False]
    none = comparison_sites(sites, cams, SiteConfig(), buffer_ft=None)
    assert none.first_exposure_date.isna().all()


def test_exposure_status_is_staggered_and_absorbing():
    sites, cams = inputs()
    flags = comparison_sites(sites, cams, SiteConfig(), buffer_ft=1000)
    status = exposure_status(panel_for(sites), flags).set_index(["site_id", "year"])
    s = status.comparison_status
    # Camera host site is never comparison.
    assert (s.loc[7] == "camera_site").all()
    # Site 8 is 1,000 ft from the 2020 camera: unexposed before, exposed from 2020 on.
    assert (s.loc[8].loc[:2019] == "unexposed").all()
    assert (s.loc[8].loc[2020:] == "exposed").all()
    # Site 9 is just outside the buffer: always unexposed.
    assert (s.loc[9] == "unexposed").all()
    # Site 10 sits by a left-censored (2016) camera without hosting it: exposed throughout.
    assert (s.loc[10] == "exposed").all()


def test_exposure_status_requires_flags_for_every_site():
    sites, cams = inputs()
    flags = comparison_sites(sites, cams, SiteConfig(), buffer_ft=1000)
    with pytest.raises(ValueError, match="no comparison flags"):
        exposure_status(panel_for(sites), flags.iloc[1:])


def test_missing_activation_date_fails_closed():
    sites, cams = inputs()
    with pytest.raises(ValueError, match="activation_date"):
        comparison_sites(sites, cams.assign(activation_date=pd.NaT),
                         SiteConfig(), buffer_ft=1000)
