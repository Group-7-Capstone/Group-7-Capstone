"""Site x year table for the EB baseline.

Unlike the risk panel (`panel.load_panel`), this keeps every year from `first_year`
to `last_year` and has no crash-history features: the SPF uses site features only
(`archive/design_history/EB_AND_SITING.md`). Each row carries its `comparison_status`, and
camera sites come back separately from `comparison.treated_sites`.
"""

import logging

import numpy as np
import pandas as pd

from data.reader import read_camera_data
from preprocessing.base import cached_frames
from preprocessing.camera_neighbors import load_camera_neighbors
from preprocessing.comparison import comparison_sites, exposure_status, treated_sites
from preprocessing.config import CrashConfig, PanelConfig, RoadwayConfig, SiteConfig
from preprocessing.crashes import load_crashes
from preprocessing.panel import (
    FEATURE_SETS,
    add_site_features,
    assign_cameras,
    build_lion_sites,
    count_site_years,
)
from preprocessing.pedestrians import add_pedestrian_features, load_pedestrian_features
from preprocessing.roadway import add_roadway_features, load_roadway_features_by_year
from preprocessing.sites import project_coordinates

log = logging.getLogger(__name__)

# SPF features: site description only, built from the risk model's road and
# pedestrian sets so site types mean the same thing in both. Intersections and
# mid-block sites get separate SPFs (as in the Highway Safety Manual), and foot
# traffic gets a squared term: on comparison sites this cut held-out deviance and
# the top-1% over-prediction (experiments/design_history/eb_spf.ipynb).
_ROAD = FEATURE_SETS["road"] + FEATURE_SETS["pedestrian"] + ["log_ped_volume_sq"]
_LEGS = ["legs_3", "legs_4", "legs_5plus"]
SPF_FEATURES = {
    "intersection": _ROAD,
    "mid-block": [f for f in _ROAD if f not in _LEGS] + ["log_block_length"],
}


def add_spf_features(rows: pd.DataFrame, sites: pd.DataFrame) -> pd.DataFrame:
    """Add `log_ped_volume_sq`: squared `log_ped_volume`, centered on its mean over
    sites (one value per site, so the center doesn't depend on the years or pool),
    and `facility` ("intersection" / "mid-block") naming the site's SPF."""
    per_site = rows.groupby("site_id")["log_ped_volume"].first()
    center = per_site.reindex(sites["site_id"]).mean()
    return rows.assign(
        log_ped_volume_sq=(rows["log_ped_volume"] - center) ** 2,
        facility=np.where(rows["midblock"] == 1, "mid-block", "intersection"),
    )


SITE_TYPES = ["Intersection, high foot traffic", "Intersection, low foot traffic", "Mid-block"]


def add_site_type(rows: pd.DataFrame, config: PanelConfig) -> pd.DataFrame:
    """Add `site_type` (one of `SITE_TYPES`): intersections split at
    `config.foot_traffic_cut` people in the weekday peak hours, mid-block sites
    together (they take the pooled effect). Sites without NYC Walks data carry the
    median-filled volume from `add_pedestrian_features`, which is below the cut."""
    high = rows["log_ped_volume"] >= np.log1p(config.foot_traffic_cut)
    site_type = np.where(
        rows["midblock"] == 1, SITE_TYPES[2], np.where(high, SITE_TYPES[0], SITE_TYPES[1])
    )
    return rows.assign(site_type=pd.Categorical(site_type, SITE_TYPES))


def load_eb_panel(
    crash_config: CrashConfig | None = None,
    site_config: SiteConfig | None = None,
    config: PanelConfig | None = None,
    buffer_ft: float | None = None,
    activations: pd.DataFrame | None = None,
    cache: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """`build_eb_panel`, reused from `data/processed/` when nothing it depends on
    changed (`preprocessing.base.cached_frames`). `cache=False` always rebuilds."""
    args = (crash_config, site_config, config, buffer_ft, activations)
    if not cache:
        return build_eb_panel(*args)
    key = [crash_config or CrashConfig(), site_config or SiteConfig(),
           config or PanelConfig(), buffer_ft, RoadwayConfig(),
           None if activations is None
           else int(pd.util.hash_pandas_object(activations, index=False).sum())]
    return cached_frames("eb_panel", key, lambda: build_eb_panel(*args))


def build_eb_panel(
    crash_config: CrashConfig | None = None,
    site_config: SiteConfig | None = None,
    config: PanelConfig | None = None,
    buffer_ft: float | None = None,
    activations: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (site_years, treated).

    `site_years`: one row per site and year with crash counts, `facility` and the
    `SPF_FEATURES` for it (year-matched road features from
    `early_release_by_year + release_by_year`)
    and `comparison_status` at `buffer_ft` (default `config.comparison_buffer_ft`).
    `treated`: one row per speed-camera site from `treated_sites`.
    `activations` defaults to `camera_activation_dates` (raw geocodes); pass
    `camera_locations.lion_located_activations(...)` for LION-placed cameras.
    """
    site_config = site_config or SiteConfig()
    config = config or PanelConfig()
    buffer_ft = config.comparison_buffer_ft if buffer_ft is None else buffer_ft
    road_config = RoadwayConfig()

    crashes = project_coordinates(load_crashes(crash_config), site_config)
    sites, crashes = build_lion_sites(crashes, site_config)
    rows = count_site_years(crashes, sites, config)

    roads = load_roadway_features_by_year(
        sites,
        road_config,
        site_config,
        road_config.early_release_by_year + road_config.release_by_year,
    )
    rows = add_roadway_features(rows, roads)
    rows = add_pedestrian_features(
        rows, load_pedestrian_features(sites, site_config=site_config)
    )
    rows = add_spf_features(add_site_features(rows, sites), sites)
    rows = add_site_type(rows, config)
    rows = rows.merge(sites[["site_id", "x", "y"]], on="site_id", how="left")

    if activations is None:
        activations = read_camera_data("camera_activation_dates")
    cameras = assign_cameras(
        activations, sites, site_config, config
    )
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
    features = sorted(set(SPF_FEATURES["intersection"] + SPF_FEATURES["mid-block"]))
    missing = rows[features].isna().any(axis=1).sum()
    if missing:
        raise ValueError(f"{missing} site-years have missing SPF features.")
    log.info(
        "load_eb_panel: %d site-years for %d sites, %d-%d, buffer %.0f ft",
        len(rows),
        rows["site_id"].nunique(),
        rows["year"].min(),
        rows["year"].max(),
        buffer_ft,
    )
    return rows, treated
