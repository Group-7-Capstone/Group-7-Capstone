import numpy as np
import pandas as pd
import pytest

from preprocessing.comparison import comparison_sites
from preprocessing.config import SiteConfig


def inputs():
    sites = pd.DataFrame({"site_id": [7, 8, 9, 10],
                          "x": [0., 1000., 1001., 3000.], "y": [0.] * 4})
    cameras = pd.DataFrame({"site_id": pd.Series([7, pd.NA], dtype="Int64"),
                            "x": [0., 3000.], "y": [0., 0.]})
    return sites, cameras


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
