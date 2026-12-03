"""School-zone eligibility for speed cameras (#97).

State law (VTL 1180-b) limits NYC speed cameras to school speed zones, a radius of up
to 1,320 ft from a school building, entrance or exit. Schools come from DCP's
Facilities Database (`data.download.download_schools`), one point per school.
"""

import logging

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from data.reader import read_table
from preprocessing.config import SiteConfig

log = logging.getLogger(__name__)


def school_points(raw: pd.DataFrame) -> pd.DataFrame:
    """`facname`, `facsubgrp`, `x`, `y` (state-plane feet, the site CRS) per school.

    Rows without coordinates are dropped (logged).
    """
    xy = raw[["xcoord", "ycoord"]].apply(pd.to_numeric, errors="coerce")
    keep = xy.notna().all(axis=1)
    log.info("school_points: kept %d of %d schools (no coordinates %d)",
             keep.sum(), len(raw), (~keep).sum())
    return pd.DataFrame({
        "facname": raw.loc[keep, "facname"].to_numpy(),
        "facsubgrp": raw.loc[keep, "facsubgrp"].to_numpy(),
        "x": xy.loc[keep, "xcoord"].to_numpy(),
        "y": xy.loc[keep, "ycoord"].to_numpy(),
    })


def load_schools(site_config: SiteConfig | None = None) -> pd.DataFrame:
    """Every K-12 school from the local cache. The Facilities Database gives
    `xcoord`, `ycoord` in EPSG:2263, which must be the site CRS."""
    site_config = site_config or SiteConfig()
    if site_config.crs != "EPSG:2263":
        raise ValueError(f"school points are EPSG:2263; site CRS is {site_config.crs}")
    return school_points(read_table("schools"))


def nearest_school_ft(sites: pd.DataFrame, schools: pd.DataFrame) -> pd.Series:
    """Straight-line distance (ft) from each site (`x`, `y`) to the nearest school."""
    dist, _ = cKDTree(schools[["x", "y"]].to_numpy()).query(sites[["x", "y"]].to_numpy())
    return pd.Series(np.asarray(dist), index=sites.index, name="nearest_school_ft")
