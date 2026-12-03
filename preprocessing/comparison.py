"""Comparison-site eligibility for #27; reuse the panel's sites and cameras.

`comparison_sites` flags each site once: the distance to its nearest camera, a static
ever-observed buffer flag, and `first_exposure_date` (the earliest activation of
any camera within the buffer). `exposure_status` turns that into a per-site-year
status for the staggered EB comparison pool: a site-year is `unexposed` until a
camera within the buffer activates, then `exposed` for good. `treated_sites` turns
speed cameras (with #63 neighbor status) into one row per camera site with its
cohort and before/after years.
"""

import logging

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from preprocessing.config import PanelConfig, SiteConfig, StaggeredConfig
from preprocessing.panel import nearest_site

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

    Cameras need `activation_date` (as from assign_cameras). `first_exposure_date`
    is the earliest one within `buffer_ft` (NaT if none, or if buffer_ft is None).
    Left-censored cameras keep their 2016 date, so they expose neighbors from the
    data start.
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

    if cameras.activation_date.isna().any():
        raise ValueError("cameras has missing activation_date values; review first.")

    distance = np.full(len(sites), np.inf)
    first_exposure = pd.Series(pd.NaT, index=sites.index, dtype="datetime64[ns]")
    if len(cameras) and len(sites):
        camera_tree = cKDTree(cameras[["x", "y"]].to_numpy())
        site_xy = sites[["x", "y"]].to_numpy()
        distance, _ = camera_tree.query(site_xy)
        if buffer_ft is not None:
            first_exposure[:] = _first_exposure(
                camera_tree, site_xy, cameras.activation_date, buffer_ft
            )
    out = sites.copy()
    out["nearest_camera_ft"] = distance
    out["camera_site"] = out.site_id.isin(assigned)
    out["within_buffer"] = False if buffer_ft is None else distance <= buffer_ft
    out["first_exposure_date"] = first_exposure
    out["comparison_eligible"] = ~(out.camera_site | out.within_buffer)
    log.info(
        "comparison_sites: %d/%d eligible; %d camera sites; %d additional buffer "
        "exclusions; %d cameras unmatched to sites; buffer=%s ft",
        out.comparison_eligible.sum(), len(out), out.camera_site.sum(),
        (out.within_buffer & ~out.camera_site).sum(),
        cameras.site_id.isna().sum(), buffer_ft,
    )
    return out


def _first_exposure(
    camera_tree: cKDTree, site_xy: np.ndarray, activation: pd.Series, buffer_ft: float
) -> np.ndarray:
    """Earliest camera activation within `buffer_ft` of each site (NaT if none)."""
    neighbors = camera_tree.query_ball_point(site_xy, r=buffer_ft)
    dates = pd.to_datetime(activation).to_numpy(dtype="datetime64[ns]")
    first = np.full(len(site_xy), np.datetime64("NaT", "ns"), dtype="datetime64[ns]")
    for i, cams in enumerate(neighbors):
        if cams:
            first[i] = dates[cams].min()
    return first


def exposure_status(panel: pd.DataFrame, flags: pd.DataFrame) -> pd.DataFrame:
    """Add `comparison_status` to each site-year from `comparison_sites` output.

    - `camera_site`: the site hosts a camera (any year), so it is never comparison.
    - `unexposed`: the year is before the first activation within the buffer.
    - `exposed`: from that activation's calendar year on. Exposure starts in the
      activation year to cover anticipation (#64) and is absorbing, so a camera
      that later stops doesn't return its neighbors to the pool.

    Mark any other host sites (e.g. red-light sites in a speed-only run) in
    `flags.camera_site` before calling.
    """
    missing = ~panel.site_id.isin(flags.site_id)
    if missing.any():
        raise ValueError(f"{missing.sum()} panel rows have no comparison flags.")
    site = flags.set_index("site_id")
    exposure_year = panel.site_id.map(site.first_exposure_date.dt.year)
    status = np.where(
        panel.site_id.map(site.camera_site).to_numpy(dtype=bool),
        "camera_site",
        np.where(panel.year.to_numpy() >= exposure_year.to_numpy(), "exposed", "unexposed"),
    )
    out = panel.assign(comparison_status=pd.Categorical(
        status, categories=["unexposed", "exposed", "camera_site"]))
    log.info("exposure_status: %s", out.comparison_status.value_counts().to_dict())
    return out


def treated_sites(
    cameras: pd.DataFrame, sites: pd.DataFrame, config: PanelConfig
) -> pd.DataFrame:
    """One row per speed-camera site for the EB before-after comparison.

    `cameras` is `camera_neighbors.load_camera_neighbors()[0]`: merged speed cameras
    with projected `x`, `y`, `activation_date`, `last_ticket_date`, `left_censored`
    and `neighbor_status`. Each camera goes to the nearest site within
    `camera_radius_ft` (as `assign_cameras`); unmatched cameras are dropped (logged).

    A site with several cameras takes its earliest activation, that camera's
    `neighbor_status` and point (`camera_x`, `camera_y`), the latest `last_ticket_date`, and is `left_censored` if any
    camera is. Windows exclude the activation year itself:
    - `before_years`: `first_year` to activation - 1.
    - `after_years`: activation + 1 to the earlier of `last_year` and the year of
      the last ticket, so a camera that moved stops counting at the old site.
    `in_cohort` keeps sites that are not left-censored, have at least one before
    and one after year (cohorts `first_year`+1 to `last_year`-1 at most).
    """
    cams = cameras.assign(site_id=nearest_site(cameras, sites, config))
    log.info("treated_sites: dropped %d cameras with no site", cams.site_id.isna().sum())
    cams = cams[cams.site_id.notna()].sort_values(["site_id", "activation_date"])
    out = cams.groupby("site_id").agg(
        activation_date=("activation_date", "first"),
        neighbor_status=("neighbor_status", "first"),
        camera_x=("x", "first"),
        camera_y=("y", "first"),
        last_ticket_date=("last_ticket_date", "max"),
        left_censored=("left_censored", "any"),
        n_cameras=("camera_id", "size"),
    ).reset_index()
    cohort = out.activation_date.dt.year
    after_end = np.minimum(out.last_ticket_date.dt.year, config.last_year)
    out["cohort"] = cohort
    out["before_years"] = (cohort - config.first_year).clip(lower=0)
    out["after_years"] = (after_end - cohort).clip(lower=0)
    out["in_cohort"] = ~out.left_censored & (out.before_years > 0) & (out.after_years > 0)
    log.info(
        "treated_sites: %d camera sites; %d in cohort (%d left-censored, %d without a "
        "before or after year)",
        len(out), out.in_cohort.sum(), out.left_censored.sum(),
        (~out.left_censored & ~out.in_cohort).sum(),
    )
    return out


FIRST_CAMERA = ("isolated", "cluster")


def stacked_cohorts(
    rows: pd.DataFrame,
    treated: pd.DataFrame,
    config: StaggeredConfig,
    panel_config: PanelConfig,
) -> pd.DataFrame:
    """Site-years for the staggered comparison with not-yet-treated camera sites (#87).

    For each cohort g in `config.first_cohort`..`config.last_cohort`:
    - **treated**: first-camera sites (`neighbor_status` isolated or cluster), not
      left-censored, activated in g and still ticketing through g + after_years;
    - **comparison**: camera sites of any neighbor status, not left-censored,
      activated in g + after_years + anticipation_years + 1 or later.
    Rows cover the before years (see `StaggeredConfig`) and g + 1 .. g + after_years;
    `event_time` = year - g. `rows` are site-years (`load_eb_panel`); `treated` is
    `treated_sites` output, which has every camera site with its `cohort`.
    """
    lead = config.after_years + config.anticipation_years + 1
    last_year = treated["last_ticket_date"].dt.year
    parts = []
    for g in range(config.first_cohort, config.last_cohort + 1):
        before = range(
            max(panel_config.first_year, g - config.anticipation_years - config.max_before_years),
            g - config.anticipation_years,
        )
        after = range(g + 1, g + config.after_years + 1)
        ok = ~treated["left_censored"]
        is_treated = (
            ok
            & (treated["cohort"] == g)
            & treated["neighbor_status"].isin(FIRST_CAMERA)
            & (last_year >= g + config.after_years)
        )
        is_control = ok & (treated["cohort"] >= g + lead)
        roles = pd.concat(
            [
                treated.loc[is_treated, ["site_id"]].assign(role="treated"),
                treated.loc[is_control, ["site_id"]].assign(role="comparison"),
            ]
        )
        years = rows[rows["year"].isin([*before, *after])]
        part = years.merge(roles, on="site_id").assign(cohort=g)
        part["event_time"] = part["year"] - g
        parts.append(part)
        log.info(
            "stacked_cohorts: cohort %d: %d treated, %d comparison sites; before %s, after %s",
            g,
            is_treated.sum(),
            is_control.sum(),
            f"{before.start}-{before.stop - 1}" if len(before) else "none",
            f"{after.start}-{after.stop - 1}",
        )
    return pd.concat(parts, ignore_index=True)


def catchment_rows(
    rows: pd.DataFrame, treated: pd.DataFrame, radius_ft: float, y_cols: list[str]
) -> pd.DataFrame:
    """Camera-site rows with `y_cols` replaced by the sum over every site whose centroid
    lies within `radius_ft` of the site's camera point (`treated.camera_x/_y`).

    Makes small location errors, in camera geocodes or in where NYPD places a crash,
    stop deciding which crashes count (#90 item 3b). Other columns keep the camera
    site's own values. Adds `catchment_sites`, the number of sites summed.
    """
    centroids = rows.drop_duplicates("site_id")[["site_id", "x", "y"]]
    tree = cKDTree(centroids[["x", "y"]].to_numpy())
    hits = tree.query_ball_point(treated[["camera_x", "camera_y"]].to_numpy(), radius_ft)
    members = pd.DataFrame(
        [(cam, int(centroids["site_id"].iat[j])) for cam, js in zip(treated["site_id"], hits)
         for j in js],
        columns=["camera_site", "site_id"],
    )
    summed = (
        rows[["site_id", "year", *y_cols]].merge(members, on="site_id")
        .groupby(["camera_site", "year"])[y_cols].sum()
    )
    size = members.groupby("camera_site").size().rename("catchment_sites")
    own = rows[rows["site_id"].isin(treated["site_id"])].drop(columns=y_cols)
    out = own.merge(summed, left_on=["site_id", "year"], right_index=True, how="left")
    out[y_cols] = out[y_cols].fillna(0)
    out["catchment_sites"] = out["site_id"].map(size).fillna(0).astype(int)
    log.info("catchment_rows: %d camera sites; median %d sites within %.0f ft",
             out["site_id"].nunique(), size.median() if len(size) else 0, radius_ft)
    return out
