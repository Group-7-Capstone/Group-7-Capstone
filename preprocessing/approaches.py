"""Crashes by approach at single-approach speed-camera sites.

A speed camera tickets traffic in one direction, the enforced approach
(`camera_directions.py`). NYPD records each vehicle's travel direction. Splitting a
site's crashes by direction lets the enforced approach be compared with the other
approaches at the same site, in the same years. Steps:

1. `crash_directions`: per crash, the set of grid directions its vehicles traveled.
2. `single_approach_sites`: sites whose speed cameras all enforce one direction.
3. `classify_approaches`: enforced, opposite (same street, other way), cross or unknown.
4. `approach_site_years`: injury crashes per site, year and approach, zero-filled.
5. `approach_stacked`: the camera-effect stacked rows with the enforced approach as "treated"
   and a comparison approach as "comparison", for `model.did`.

Directions are street-grid codes as in `camera_directions.GRID_BEARINGS`. A crash
counts on the enforced approach if any vehicle traveled in the enforced direction.
"""

import logging

import numpy as np
import pandas as pd
from pyproj import Transformer

from data.reader import read_camera_data, read_table
from preprocessing.base import cached_frames
from preprocessing.config import CrashConfig, PanelConfig, SiteConfig
from preprocessing.crashes import load_crashes
from preprocessing.panel import build_lion_sites, nearest_site
from preprocessing.sites import project_coordinates

log = logging.getLogger(__name__)

APPROACHES = ["enforced", "opposite", "cross", "unknown"]
# NYPD `travel_direction` values -> grid codes; "Unknown" and blanks map to NA.
TRAVEL_DIRECTIONS = {
    "North": "N", "South": "S", "East": "E", "West": "W",
    "Northeast": "NE", "Northwest": "NW", "Southeast": "SE", "Southwest": "SW",
    "N": "N", "S": "S", "E": "E", "W": "W",
}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E",
            "NE": "SW", "SW": "NE", "NW": "SE", "SE": "NW"}


def crash_directions(vehicles: pd.DataFrame) -> pd.Series:
    """`collision_id` -> frozenset of grid directions its vehicles traveled.

    Crashes with no readable direction are absent (classified "unknown" later).
    """
    v = vehicles.assign(
        collision_id=pd.to_numeric(vehicles["collision_id"]).astype("int64"),
        direction=vehicles["travel_direction"].map(TRAVEL_DIRECTIONS),
    ).dropna(subset=["direction"])
    log.info("crash_directions: %d vehicle rows with a readable direction", len(v))
    return v.groupby("collision_id")["direction"].agg(frozenset)


def single_approach_sites(
    directions: pd.DataFrame, sites: pd.DataFrame, site_config: SiteConfig,
    config: PanelConfig,
) -> pd.DataFrame:
    """(`site_id`, `enforced`) for sites whose speed-camera approaches, placed at
    their LION coordinates and matched to the nearest site within
    `config.camera_radius_ft`, all enforce one direction and have a bearing."""
    d = directions[(directions["camera_type"] == "Speed")
                   & directions["direction"].notna()
                   & directions["bearing_deg"].notna()].copy()
    to_crs = Transformer.from_crs("EPSG:4326", site_config.crs, always_xy=True)
    d["x"], d["y"] = to_crs.transform(d["longitude"].to_numpy(), d["latitude"].to_numpy())
    d["site_id"] = nearest_site(d, sites, config)
    per_site = d.dropna(subset=["site_id"]).groupby("site_id")["direction"].agg(set)
    single = per_site[per_site.map(len) == 1]
    log.info("single_approach_sites: %d of %d camera sites enforce one direction",
             len(single), len(per_site))
    return pd.DataFrame({"site_id": single.index.astype("int64"),
                         "enforced": single.map(lambda s: next(iter(s))).to_numpy()})


def classify_approaches(enforced: pd.Series, vehicle_dirs: pd.Series) -> pd.Series:
    """Per crash: "enforced" if any vehicle traveled the enforced direction, else
    "opposite" if any traveled the opposite one, else "cross"; "unknown" if no
    vehicle direction is readable. Both inputs are aligned by index."""
    out = []
    for e, dirs in zip(enforced, vehicle_dirs):
        if not isinstance(dirs, frozenset) or not dirs:
            out.append("unknown")
        elif e in dirs:
            out.append("enforced")
        elif OPPOSITE[e] in dirs:
            out.append("opposite")
        else:
            out.append("cross")
    return pd.Series(out, index=enforced.index, dtype="object")


def approach_site_years(
    crashes: pd.DataFrame, enforced: pd.DataFrame, vehicle_dirs: pd.Series,
    config: PanelConfig,
) -> pd.DataFrame:
    """Injury crashes per (`site_id`, `year`, `approach`) at `enforced` sites, on a
    complete grid (zero where none). Injury matches `panel.count_site_years`: anyone
    injured or a KSI crash."""
    c = crashes.merge(enforced, on="site_id")
    c = c[c["crash_date"].dt.year.between(config.first_year, config.last_year)]
    injured = (c["number_of_persons_injured"].fillna(0) > 0) | c["ksi"]
    c = c[injured]
    c = c.assign(year=c["crash_date"].dt.year,
                 approach=classify_approaches(c["enforced"],
                                              c["collision_id"].map(vehicle_dirs)))
    counts = c.groupby(["site_id", "year", "approach"]).size().rename("injury")
    grid = pd.MultiIndex.from_product(
        [sorted(enforced["site_id"]), range(config.first_year, config.last_year + 1),
         APPROACHES], names=["site_id", "year", "approach"])
    out = counts.reindex(grid, fill_value=0).reset_index()
    log.info("approach_site_years: %d injury crashes at %d sites; by approach %s",
             len(c), enforced["site_id"].nunique(),
             c["approach"].value_counts().to_dict())
    return out


def build_approach_counts(
    crash_config: CrashConfig | None = None, site_config: SiteConfig | None = None,
    config: PanelConfig | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (approach_site_years, single_approach_sites) from raw data."""
    crash_config, site_config = crash_config or CrashConfig(), site_config or SiteConfig()
    config = config or PanelConfig()
    crashes = project_coordinates(load_crashes(crash_config), site_config)
    sites, crashes = build_lion_sites(crashes, site_config)
    enforced = single_approach_sites(read_camera_data("camera_directions"), sites,
                                     site_config, config)
    vehicle_dirs = crash_directions(read_table("vehicles", ["collision_id", "travel_direction"]))
    return approach_site_years(crashes, enforced, vehicle_dirs, config), enforced


def load_approach_counts(
    crash_config: CrashConfig | None = None, site_config: SiteConfig | None = None,
    config: PanelConfig | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """`build_approach_counts`, reused from `data/processed/` when nothing it depends
    on changed (`preprocessing.base.cached_frames`)."""
    key = [crash_config or CrashConfig(), site_config or SiteConfig(), config or PanelConfig()]
    return cached_frames("approach_counts", key,
                         lambda: build_approach_counts(crash_config, site_config, config))


def approach_stacked(stacked: pd.DataFrame, counts: pd.DataFrame,
                     comparison: str) -> pd.DataFrame:
    """First-camera rows (`comparison.stacked_cohorts`) at single-approach sites, as
    two rows per site-year: the enforced approach (role "treated") and the
    `comparison` approach ("opposite" or "cross", role "comparison"), each with its
    `injury` count. Feeds `model.did.site_sums`."""
    t = stacked.loc[stacked["role"] == "treated", ["cohort", "site_id", "year", "event_time"]]
    wide = counts.pivot_table(index=["site_id", "year"], columns="approach",
                              values="injury", fill_value=0).reset_index()
    t = t.merge(wide, on=["site_id", "year"])
    parts = [t.assign(role="treated", injury=t["enforced"]),
             t.assign(role="comparison", injury=t[comparison])]
    out = pd.concat(parts, ignore_index=True)[["cohort", "role", "site_id", "year",
                                               "event_time", "injury"]]
    log.info("approach_stacked: %d sites, comparison approach %s",
             t["site_id"].nunique(), comparison)
    return out.assign(injury=out["injury"].astype(np.int64))
