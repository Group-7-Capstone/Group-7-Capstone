"""Site x year table for the camera-effect analyses.

Unlike the risk panel (`panel.load_panel`), this keeps every year from `first_year`
to `last_year` and has no crash-history features. Each row carries its site type,
`comparison_status` and the year a speed camera nearby first activated; camera
sites come back separately from `comparison.treated_sites`.
"""

import logging

import numpy as np
import pandas as pd

from data.reader import read_camera_data
from preprocessing.base import cached_frames
from preprocessing.camera_neighbors import load_camera_neighbors
from preprocessing.comparison import comparison_sites, exposure_status, treated_sites
from preprocessing.config import CrashConfig, PanelConfig, SiteConfig
from preprocessing.crashes import load_crashes
from preprocessing.panel import (
    add_site_features,
    assign_cameras,
    build_lion_sites,
    count_site_years,
)
from preprocessing.pedestrians import add_pedestrian_features, load_pedestrian_features
from preprocessing.sites import project_coordinates

log = logging.getLogger(__name__)

SITE_TYPES = ["Intersection, high foot traffic", "Intersection, low foot traffic", "Mid-block"]


def add_site_type(rows: pd.DataFrame, config: PanelConfig) -> pd.DataFrame:
    """Add `site_type` (one of `SITE_TYPES`): intersections split at
    `config.foot_traffic_cut` people in the weekday peak hours, mid-block sites
    together (they take the pooled effect). Sites without NYC Walks data carry the
    median-filled volume from `add_pedestrian_features`, which is below the cut.
    Also adds `facility` ("intersection" / "mid-block")."""
    high = rows["log_ped_volume"] >= np.log1p(config.foot_traffic_cut)
    site_type = np.where(
        rows["midblock"] == 1, SITE_TYPES[2], np.where(high, SITE_TYPES[0], SITE_TYPES[1])
    )
    return rows.assign(
        facility=np.where(rows["midblock"] == 1, "mid-block", "intersection"),
        site_type=pd.Categorical(site_type, SITE_TYPES),
    )


def load_site_years(
    crash_config: CrashConfig | None = None,
    site_config: SiteConfig | None = None,
    config: PanelConfig | None = None,
    buffer_ft: float | None = None,
    activations: pd.DataFrame | None = None,
    cache: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """`build_site_years`, reused from `data/processed/` when nothing it depends on
    changed (`preprocessing.base.cached_frames`). `cache=False` always rebuilds."""
    args = (crash_config, site_config, config, buffer_ft, activations)
    if not cache:
        return build_site_years(*args)
    key = [crash_config or CrashConfig(), site_config or SiteConfig(),
           config or PanelConfig(), buffer_ft,
           None if activations is None
           else int(pd.util.hash_pandas_object(activations, index=False).sum())]
    return cached_frames("site_years", key, lambda: build_site_years(*args))


def build_site_years(
    crash_config: CrashConfig | None = None,
    site_config: SiteConfig | None = None,
    config: PanelConfig | None = None,
    buffer_ft: float | None = None,
    activations: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (site_years, treated).

    `site_years`: one row per site and year with crash counts, `midblock`,
    `log_ped_volume`, `facility`, `site_type`, the site centroid (`x`, `y`),
    `comparison_status` at `buffer_ft` (default `config.comparison_buffer_ft`) and
    `first_exposure_year`. `treated`: one row per speed-camera site from
    `treated_sites`. `activations` defaults to `camera_activation_dates` (raw
    geocodes); pass `camera_locations.lion_located_activations(...)` for
    LION-placed cameras.
    """
    site_config = site_config or SiteConfig()
    config = config or PanelConfig()
    buffer_ft = config.comparison_buffer_ft if buffer_ft is None else buffer_ft

    crashes = project_coordinates(load_crashes(crash_config), site_config)
    sites, crashes = build_lion_sites(crashes, site_config)
    rows = count_site_years(crashes, sites, config)
    rows = add_pedestrian_features(
        rows, load_pedestrian_features(sites, site_config=site_config)
    )
    rows = add_site_type(add_site_features(rows, sites), config)
    rows = rows.merge(sites[["site_id", "x", "y"]], on="site_id", how="left")

    if activations is None:
        activations = read_camera_data("camera_activation_dates")
    cameras = assign_cameras(activations, sites, site_config, config)
    treated = treated_sites(load_camera_neighbors(activations=activations)[0], sites, config)
    flags = comparison_sites(
        sites, cameras[cameras["camera_type"] == "Speed"], site_config, buffer_ft=buffer_ft
    )
    # Red-light and merged speed-camera host sites are never comparison either.
    flags["camera_site"] = flags["site_id"].isin(
        set(cameras["site_id"].dropna()) | set(treated["site_id"])
    )
    rows = exposure_status(rows, flags)
    # Year a speed camera within the buffer first activated (any camera, own included);
    # used to keep comparison sites free of nearby cameras.
    rows["first_exposure_year"] = rows["site_id"].map(
        flags.set_index("site_id")["first_exposure_date"].dt.year
    )
    log.info(
        "load_site_years: %d site-years for %d sites, %d-%d, buffer %.0f ft",
        len(rows),
        rows["site_id"].nunique(),
        rows["year"].min(),
        rows["year"].max(),
        buffer_ft,
    )
    return rows, treated
