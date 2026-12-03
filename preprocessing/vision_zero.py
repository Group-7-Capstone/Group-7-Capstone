"""Dated Vision Zero safety projects near each site, for the co-treatment check (#90).

DOT publishes its Vision Zero View layers on NYC Open Data. The ones with a date
and a location are read here (`VISION_ZERO_LAYERS`):
street improvement projects (intersections and corridors), leading pedestrian
interval signals, speed humps, turn traffic calming, enhanced crossings and raised
crosswalks. A camera site (or a comparison site) with one of these nearby during
its analysis window may have changed for reasons other than the camera.
"""

import json
import logging

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import shape

from data.reader import read_table
from preprocessing.config import SiteConfig

log = logging.getLogger(__name__)

# Local table -> (date field, geometry source). DOT publishes shapefile-truncated
# field names. Most layers carry WGS84 GeoJSON in `the_geom`; raised crosswalks carry
# state-plane feet (EPSG:2263) in `x`, `y`.
VISION_ZERO_LAYERS = {
    "vz_sip_intersections": ("end_date", "the_geom"),
    "vz_sip_corridors": ("end_date", "the_geom"),
    "vz_lpi_signals": ("install_da", "the_geom"),
    "vz_speed_humps": ("date_insta", "the_geom"),
    "vz_turn_calming": ("completion", "the_geom"),
    "vz_enhanced_crossings": ("date_imple", "the_geom"),
    "vz_raised_crosswalks": ("date", "xy_2263"),
}


def project_geometries(raw: pd.DataFrame, project_type: str, date_field: str,
                       geometry: str, site_config: SiteConfig) -> gpd.GeoDataFrame:
    """One row per project: `project_type`, `year` and geometry in the site CRS.

    Rows with no geometry or an unreadable date are dropped (logged). Dates
    before 1990 are placeholders in the source (e.g. 1899-12-30) and dropped too.
    """
    date = pd.to_datetime(raw[date_field], errors="coerce")
    if geometry == "the_geom":
        has_geom = raw["the_geom"].notna()
    else:
        has_geom = raw["x"].notna() & raw["y"].notna()
    keep = has_geom & date.notna() & (date.dt.year >= 1990)
    log.info("project_geometries: %s: kept %d of %d (no geometry %d, bad date %d)",
             project_type, keep.sum(), len(raw), (~has_geom).sum(),
             (has_geom & ~keep).sum())
    attrs = {"project_type": project_type, "year": date[keep].dt.year.to_numpy()}
    if geometry == "the_geom":
        geoms = [shape(json.loads(g)) for g in raw.loc[keep, "the_geom"]]
        out = gpd.GeoDataFrame(attrs, geometry=geoms, crs="EPSG:4326")
    else:
        xy = raw.loc[keep, ["x", "y"]].astype(float)
        out = gpd.GeoDataFrame(attrs, geometry=gpd.points_from_xy(xy["x"], xy["y"]),
                               crs="EPSG:2263")
    out = out.to_crs(site_config.crs)
    finite = np.isfinite(out.geometry.bounds.to_numpy()).all(axis=1)
    if (~finite).any():
        log.info("project_geometries: %s: dropped %d with coordinates that don't project",
                 project_type, (~finite).sum())
    return out[finite].reset_index(drop=True)


def load_vision_zero_projects(site_config: SiteConfig | None = None) -> gpd.GeoDataFrame:
    """Every dated Vision Zero project from the local cache (`data.download.download_vision_zero`)."""
    site_config = site_config or SiteConfig()
    return pd.concat(
        [project_geometries(read_table(t), t.removeprefix("vz_"), date, geom, site_config)
         for t, (date, geom) in VISION_ZERO_LAYERS.items()],
        ignore_index=True,
    )


def site_projects(sites: pd.DataFrame, projects: gpd.GeoDataFrame,
                  radius_ft: float) -> pd.DataFrame:
    """(`site_id`, `project_type`, `year`) for every project within `radius_ft` of a
    site centroid (distance to the project's point or line)."""
    points = gpd.GeoSeries(gpd.points_from_xy(sites["x"], sites["y"]), crs=projects.crs)
    site_i, proj_i = projects.sindex.query(points, predicate="dwithin", distance=radius_ft)
    out = pd.DataFrame({
        "site_id": sites["site_id"].to_numpy()[site_i],
        "project_type": projects["project_type"].to_numpy()[proj_i],
        "year": projects["year"].to_numpy()[proj_i],
    }).drop_duplicates()
    log.info("site_projects: %d site-project pairs within %.0f ft for %d sites",
             len(out), radius_ft, out["site_id"].nunique())
    return out


def flag_cotreated(stacked: pd.DataFrame, nearby: pd.DataFrame,
                   window: tuple[int, int]) -> pd.Series:
    """True for `stacked` rows whose site had a project dated within the cohort's
    analysis window, cohort + window[0] to cohort + window[1] (e.g. (-4, 2))."""
    pairs = stacked[["cohort", "site_id"]].drop_duplicates().merge(nearby, on="site_id")
    inside = pairs["year"].between(pairs["cohort"] + window[0], pairs["cohort"] + window[1])
    hit = set(map(tuple, pairs.loc[inside, ["cohort", "site_id"]].to_numpy()))
    keys = list(zip(stacked["cohort"], stacked["site_id"]))
    return pd.Series([k in hit for k in keys], index=stacked.index)
