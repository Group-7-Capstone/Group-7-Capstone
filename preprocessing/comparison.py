"""Comparison-site eligibility for #27; reuse the panel's sites and cameras."""

import logging

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from preprocessing.config import SiteConfig

log = logging.getLogger(__name__)


def comparison_sites(
    sites: pd.DataFrame,
    cameras: pd.DataFrame,
    site_config: SiteConfig,
    *,
    buffer_ft: float | None,
) -> pd.DataFrame:
    """Flag sites outside a camera buffer, without changing their IDs or order.

    Pass the SAME sites used by the panel and cameras from panel.assign_cameras.
    Coordinates must be EPSG:2263 feet. All supplied cameras count, including
    cameras not assigned to a site. None disables the buffer; 0 excludes exact
    coordinate matches. A camera's assigned site is always excluded.

    This is a conservative, ever-observed-camera comparison pool, not a
    year-specific treatment flag. Pass both types to exclude any camera, as #27
    requests. Filtering to Speed alone is a separate sensitivity specification.
    Missing/nonfinite coordinates fail closed rather than silently admitting
    potentially exposed comparison sites. Finite geocoding errors still need #45.
    """
    if site_config.crs != "EPSG:2263":
        raise ValueError("Use the team's EPSG:2263 sites and projected cameras.")
    if buffer_ft is not None and (not np.isfinite(buffer_ft) or buffer_ft < 0):
        raise ValueError("buffer_ft must be None or a finite nonnegative distance.")
    if sites.site_id.isna().any() or not sites.site_id.is_unique:
        raise ValueError("sites must have unique, nonmissing site_id values.")
    for name, frame in (("sites", sites), ("cameras", cameras)):
        if not np.isfinite(frame[["x", "y"]].to_numpy(dtype=float)).all():
            raise ValueError(f"{name} has missing/nonfinite coordinates; review first.")
    assigned = cameras.site_id.dropna()
    if not assigned.isin(sites.site_id).all():
        raise ValueError("Camera site IDs do not belong to the supplied sites.")

    distance = np.full(len(sites), np.inf)
    if len(cameras) and len(sites):
        distance, _ = cKDTree(cameras[["x", "y"]].to_numpy()).query(
            sites[["x", "y"]].to_numpy()
        )
    out = sites.copy()
    out["nearest_camera_ft"] = distance
    out["camera_site"] = out.site_id.isin(assigned)
    out["within_buffer"] = False if buffer_ft is None else distance <= buffer_ft
    out["comparison_eligible"] = ~(out.camera_site | out.within_buffer)
    log.info(
        "comparison_sites: %d/%d eligible; %d camera sites; %d additional buffer "
        "exclusions; %d cameras unmatched to sites; buffer=%s ft",
        out.comparison_eligible.sum(), len(out), out.camera_site.sum(),
        (out.within_buffer & ~out.camera_site).sum(),
        cameras.site_id.isna().sum(), buffer_ft,
    )
    return out
