"""Nearby speed cameras: how far, and whether they were running first.

Defines first cameras (no running camera within `radius_ft`) and groups cameras as
isolated or clustered. Steps:

1. `merge_camera_locations`: speed cameras only, geocodes outside NYC dropped, and
   locations within `merge_ft` merged into one camera.
2. `neighbor_pairs`: every pair of cameras within `search_ft`, with distance and
   whether the neighbor was already active when the camera switched on.
3. `neighbor_status`: per camera, distance to the nearest active camera and status
   within `radius_ft`: `neighbor_already_active`, `cluster` (switched on within
   `active_lag_days` of each other) or `isolated`, plus later neighbors.

Distances are straight-line (`neighbor_method`). Left-censored cameras count as
neighbors, but their own status is NA because their true activation is unknown.
"""

import logging

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from data.reader import read_camera_data
from preprocessing.config import CameraNeighborConfig, SiteConfig
from preprocessing.sites import project_coordinates

log = logging.getLogger(__name__)

STATUSES = ["neighbor_already_active", "cluster", "isolated"]


def merge_camera_locations(
    activations: pd.DataFrame, config: CameraNeighborConfig
) -> pd.DataFrame:
    """One row per speed camera from `camera_activation_dates` rows.

    Returns `camera_id`, projected `x`, `y` (feet), `activation_date` (earliest),
    `last_ticket_date` (latest), `left_censored` (any), the `activation_confidence`
    of the earliest row, `n_locations` and `search_queries` (" | "-joined).
    """
    speed = activations[activations["camera_type"] == "Speed"].copy()
    inside = speed["Latitude"].between(*config.lat_bounds) & speed["Longitude"].between(
        *config.lon_bounds
    )
    log.info(
        "merge_camera_locations: dropped %d of %d speed rows geocoded outside NYC",
        (~inside).sum(),
        len(speed),
    )
    speed = project_coordinates(
        speed[inside].rename(
            columns={"Latitude": "latitude", "Longitude": "longitude"}
        ),
        SiteConfig(),
    ).reset_index(drop=True)
    speed["activation_date"] = pd.to_datetime(speed["inferred_activation_date"])
    speed["last_ticket_date"] = pd.to_datetime(speed["last_ticket_date"])

    xy = speed[["x", "y"]].to_numpy()
    pairs = cKDTree(xy).query_pairs(config.merge_ft, output_type="ndarray")
    n = len(xy)
    graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), (n, n))
    _, speed["camera_id"] = connected_components(graph, directed=False)

    speed = speed.sort_values(["camera_id", "activation_date"])
    cameras = (
        speed.groupby("camera_id")
        .agg(
            x=("x", "mean"),
            y=("y", "mean"),
            activation_date=("activation_date", "first"),
            last_ticket_date=("last_ticket_date", "max"),
            left_censored=("left_censored", "any"),
            activation_confidence=("activation_confidence", "first"),
            n_locations=("search_query", "size"),
            search_queries=("search_query", " | ".join),
        )
        .reset_index()
    )
    log.info(
        "merge_camera_locations: %d speed rows -> %d cameras (%d merged)",
        len(speed),
        len(cameras),
        (cameras["n_locations"] > 1).sum(),
    )
    return cameras


def neighbor_pairs(cameras: pd.DataFrame, config: CameraNeighborConfig) -> pd.DataFrame:
    """Every ordered pair of cameras within `search_ft`.

    Returns `camera_id`, `neighbor_id`, `distance_ft`, `days_apart` (neighbor's
    activation minus the camera's) and `active_at_activation` (the neighbor
    activated at least `active_lag_days` earlier and was still ticketing).
    """
    xy = cameras[["x", "y"]].to_numpy()
    dist = cKDTree(xy).sparse_distance_matrix(
        cKDTree(xy), config.search_ft, output_type="coo_matrix"
    )
    keep = dist.row != dist.col
    i, j = dist.row[keep], dist.col[keep]
    act = cameras["activation_date"].to_numpy()
    last = cameras["last_ticket_date"].to_numpy()
    days_apart = (act[j] - act[i]) / np.timedelta64(1, "D")
    pairs = pd.DataFrame(
        {
            "camera_id": cameras["camera_id"].to_numpy()[i],
            "neighbor_id": cameras["camera_id"].to_numpy()[j],
            "distance_ft": dist.data[keep],
            "days_apart": days_apart.astype(int),
            "active_at_activation": (days_apart <= -config.active_lag_days)
            & (last[j] >= act[i]),
        }
    ).sort_values(["camera_id", "distance_ft"], ignore_index=True)
    log.info("neighbor_pairs: %d pairs within %.0f ft", len(pairs), config.search_ft)
    return pairs


def neighbor_status(
    cameras: pd.DataFrame, pairs: pd.DataFrame, config: CameraNeighborConfig
) -> pd.DataFrame:
    """Add neighbor columns to `cameras`.

    `nearest_active_ft`: distance to the nearest camera active at activation (NA if
    none within `search_ft`). Within `radius_ft`: `n_active_neighbors`,
    `neighbor_status`, `n_later_neighbors` and `first_later_neighbor_date` (neighbors
    activating more than `active_lag_days` after the camera). Status columns are NA
    for left-censored cameras. `neighbor_method` records the distance rule.
    """
    active = pairs[pairs["active_at_activation"]]
    near = pairs[pairs["distance_ft"] < config.radius_ft]
    later = near[near["days_apart"] > config.active_lag_days]
    cluster = near["days_apart"].abs() < config.active_lag_days
    near_active = near[near["active_at_activation"]]

    activation = cameras.set_index("camera_id")["activation_date"]
    later_dates = later["neighbor_id"].map(activation).groupby(later["camera_id"])
    out = cameras.assign(
        nearest_active_ft=cameras["camera_id"].map(
            active.groupby("camera_id")["distance_ft"].min()
        ),
        n_active_neighbors=cameras["camera_id"]
        .map(near_active.groupby("camera_id").size())
        .fillna(0)
        .astype(int),
        n_later_neighbors=cameras["camera_id"]
        .map(later.groupby("camera_id").size())
        .fillna(0)
        .astype(int),
        first_later_neighbor_date=cameras["camera_id"].map(later_dates.min()),
    )
    has_cluster = out["camera_id"].isin(near.loc[cluster, "camera_id"])
    out["neighbor_status"] = np.select(
        [out["n_active_neighbors"] > 0, has_cluster],
        STATUSES[:2],
        default=STATUSES[2],
    )
    censored = out["left_censored"]
    out.loc[censored, ["nearest_active_ft", "neighbor_status"]] = np.nan
    out["neighbor_status"] = pd.Categorical(out["neighbor_status"], STATUSES)
    out["neighbor_method"] = f"straight_line_{config.radius_ft:.0f}ft"
    log.info(
        "neighbor_status: %s (%d left-censored set to NA)",
        out["neighbor_status"].value_counts().to_dict(),
        censored.sum(),
    )
    return out


def load_camera_neighbors(
    config: CameraNeighborConfig | None = None,
    activations: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Speed cameras with neighbor columns, and the camera-neighbor pairs.

    `activations` defaults to `camera_activation_dates`; pass
    `camera_locations.lion_located_activations(...)` to use LION-placed coordinates.
    """
    config = config or CameraNeighborConfig()
    if activations is None:
        activations = read_camera_data("camera_activation_dates")
    cameras = merge_camera_locations(activations, config)
    pairs = neighbor_pairs(cameras, config)
    return neighbor_status(cameras, pairs, config), pairs
