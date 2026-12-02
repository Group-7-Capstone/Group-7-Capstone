import numpy as np
import pandas as pd

from preprocessing.eb_panel import SPF_FEATURES, add_spf_features


def test_spf_features_split_by_facility():
    assert "legs_4" in SPF_FEATURES["intersection"]
    assert "legs_4" not in SPF_FEATURES["mid-block"]
    assert "log_block_length" in SPF_FEATURES["mid-block"]
    assert "midblock" not in SPF_FEATURES["intersection"] + SPF_FEATURES["mid-block"]
    for feats in SPF_FEATURES.values():
        assert {"log_ped_volume", "log_ped_volume_sq"} <= set(feats)


def test_add_spf_features_centers_on_sites_not_rows():
    sites = pd.DataFrame({"site_id": [1, 2]})
    # Site 1 has three years, site 2 one: the center is the site mean (2), not the row mean.
    rows = pd.DataFrame({"site_id": [1, 1, 1, 2], "year": [2017, 2018, 2019, 2017],
                         "log_ped_volume": [1.0, 1.0, 1.0, 3.0], "midblock": [0, 0, 0, 1]})
    out = add_spf_features(rows, sites)
    assert np.allclose(out.log_ped_volume_sq, [1.0, 1.0, 1.0, 1.0])
    assert out.facility.tolist() == ["intersection"] * 3 + ["mid-block"]


def test_add_site_type_splits_intersections_at_the_cut():
    from preprocessing.config import PanelConfig
    from preprocessing.eb_panel import add_site_type

    rows = pd.DataFrame({"midblock": [0, 0, 1],
                         "log_ped_volume": np.log1p([519.0, 518.0, 5000.0])})
    out = add_site_type(rows, PanelConfig())
    assert out.site_type.tolist() == ["Intersection, high foot traffic",
                                      "Intersection, low foot traffic", "Mid-block"]
