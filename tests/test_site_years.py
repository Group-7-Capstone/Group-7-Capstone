import numpy as np
import pandas as pd

from preprocessing.config import PanelConfig
from preprocessing.site_years import add_site_type


def test_add_site_type_splits_intersections_at_the_cut():
    rows = pd.DataFrame({"midblock": [0, 0, 1],
                         "log_ped_volume": np.log1p([519.0, 518.0, 5000.0])})
    out = add_site_type(rows, PanelConfig())
    assert out.site_type.tolist() == ["Intersection, high foot traffic",
                                      "Intersection, low foot traffic", "Mid-block"]
    assert out.facility.tolist() == ["intersection", "intersection", "mid-block"]
