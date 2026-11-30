"""Stacked weekly ticket panel for the neighbor event study (#64).

Does a running camera A ticket less after camera B switches on nearby? Steps:

1. `camera_weekly_tickets`: weekly speed tickets per merged camera (`camera_neighbors`).
2. `select_events`: (A, B) pairs within `radius_ft`, B at least `min_gap_days` after
   A, A still ticketing at the end of the window, no other camera switching on near A
   during the window, and the window inside one schedule period.
3. `select_controls`: per event, the nearest running cameras `control_min_ft` to
   `control_max_ft` from A with no camera switching on near them during the window.
4. `stack_event_panel`: one row per event, camera and enforced week in the window,
   with `rel_week` (weeks since B switched on) and `log_tickets` = log(1 + tickets).
"""

import logging

import numpy as np
import pandas as pd

from data.reader import read_camera_data
from preprocessing.camera_neighbors import merge_camera_locations, neighbor_pairs
from preprocessing.cameras import SPEED, load_weekly_tickets
from preprocessing.config import CameraNeighborConfig, TicketEventConfig

log = logging.getLogger(__name__)

WEEK = pd.Timedelta(weeks=1)


def camera_weekly_tickets(weekly: pd.DataFrame, cameras: pd.DataFrame) -> pd.DataFrame:
    """Speed tickets per `camera_id` and `week`, summed over a camera's merged
    locations (`search_queries`)."""
    queries = (
        cameras[["camera_id", "search_queries"]]
        .assign(search_query=cameras["search_queries"].str.split(" | ", regex=False))
        .explode("search_query")
    )
    speed = weekly[weekly["violation_code"] == SPEED]
    out = (
        speed.merge(queries[["camera_id", "search_query"]], on="search_query")
        .groupby(["camera_id", "week"], as_index=False)["tickets"]
        .sum()
    )
    log.info(
        "camera_weekly_tickets: %d camera-weeks for %d cameras",
        len(out),
        out["camera_id"].nunique(),
    )
    return out


def _switch_ons_near(
    windows: pd.DataFrame,
    pairs: pd.DataFrame,
    cameras: pd.DataFrame,
    within_ft: float,
) -> pd.DataFrame:
    """For `windows` (`event_id`, `camera_id`, `window_start`, `window_end`), the
    cameras switching on within `within_ft` of `camera_id` during the window."""
    activation = cameras.set_index("camera_id")["activation_date"]
    near = pairs[pairs["distance_ft"] < within_ft]
    hits = windows.merge(near[["camera_id", "neighbor_id"]], on="camera_id")
    act = hits["neighbor_id"].map(activation)
    return hits[act.between(hits["window_start"], hits["window_end"])]


def select_events(
    cameras: pd.DataFrame,
    pairs: pd.DataFrame,
    enforced: pd.DataFrame,
    config: TicketEventConfig,
) -> pd.DataFrame:
    """One row per event: `event_id`, `camera_id` (A), `neighbor_id` (B),
    `event_week` (B's activation week) and the window's first and last week."""
    cam = cameras.set_index("camera_id")
    shift = config.placebo_shift_weeks * WEEK
    ev = pairs[
        pairs["distance_ft"].between(config.min_distance_ft, config.radius_ft, "left")
        & (pairs["days_apart"] - shift.days >= config.min_gap_days)
    ][["camera_id", "neighbor_id", "distance_ft"]].copy()
    n0 = len(ev)
    ev = ev[~ev["camera_id"].map(cam["left_censored"]).to_numpy()]
    ev["event_week"] = (
        ev["neighbor_id"]
        .map(cam["activation_date"])
        .dt.to_period("W-SUN")
        .dt.start_time
        - shift
    )
    ev["window_start"] = ev["event_week"] - config.window_weeks * WEEK
    ev["window_end"] = ev["event_week"] + config.window_weeks * WEEK
    n1 = len(ev)
    ev = ev[ev["camera_id"].map(cam["last_ticket_date"]) >= ev["window_end"]]
    n2 = len(ev)
    ev = ev.reset_index(drop=True)
    ev["event_id"] = ev.index

    windows = ev[["event_id", "camera_id", "window_start", "window_end"]]
    others = _switch_ons_near(windows, pairs, cameras, config.radius_ft)
    others = others[others["neighbor_id"] != others["event_id"].map(ev["neighbor_id"])]
    ev = ev[~ev["event_id"].isin(others["event_id"])]
    n3 = len(ev)

    weeks = enforced.set_index("week")["period_start"]
    first, last = weeks.index.min(), weeks.index.max()
    same_period = [
        start >= first and end <= last and weeks.loc[start:end].nunique() == 1
        for start, end in zip(ev["window_start"], ev["window_end"])
    ]
    ev = ev[same_period].reset_index(drop=True)
    log.info(
        "select_events: %d close pairs with B >= %d days after A; %d with A not "
        "left-censored, %d with A ticketing through the window, %d with no other "
        "camera switching on nearby, %d inside one schedule period",
        n0,
        config.min_gap_days,
        n1,
        n2,
        n3,
        len(ev),
    )
    return ev


def select_controls(
    events: pd.DataFrame,
    cameras: pd.DataFrame,
    pairs: pd.DataFrame,
    config: TicketEventConfig,
) -> pd.DataFrame:
    """Per event, up to `n_controls` comparison cameras: `event_id`, `camera_id`."""
    cam = cameras.set_index("camera_id")
    band = pairs[
        pairs["distance_ft"].between(config.control_min_ft, config.control_max_ft)
    ]
    c = events[
        ["event_id", "camera_id", "event_week", "window_start", "window_end"]
    ].merge(band[["camera_id", "neighbor_id", "distance_ft"]], on="camera_id")
    c = c.drop(columns="camera_id").rename(columns={"neighbor_id": "camera_id"})
    mature = c["camera_id"].map(cam["activation_date"]) <= c[
        "event_week"
    ] - pd.Timedelta(days=config.min_gap_days)
    running = c["camera_id"].map(cam["last_ticket_date"]) >= c["window_end"]
    c = c[mature & running & ~c["camera_id"].map(cam["left_censored"]).to_numpy()]
    disturbed = _switch_ons_near(c, pairs, cameras, config.control_min_ft)
    c = c[
        ~c.set_index(["event_id", "camera_id"]).index.isin(
            disturbed.set_index(["event_id", "camera_id"]).index
        )
    ]
    out = (
        c.sort_values(["event_id", "distance_ft"])
        .groupby("event_id")
        .head(config.n_controls)[["event_id", "camera_id"]]
        .reset_index(drop=True)
    )
    log.info(
        "select_controls: %d controls for %d of %d events",
        len(out),
        out["event_id"].nunique(),
        len(events),
    )
    return out


def stack_event_panel(
    events: pd.DataFrame,
    controls: pd.DataFrame,
    tickets: pd.DataFrame,
    enforced: pd.DataFrame,
) -> pd.DataFrame:
    """One row per event, camera and enforced week in the window: `event_id`,
    `camera_id`, `treated` (A), `week`, `rel_week`, `tickets` (0 if none) and
    `log_tickets`. Events without controls are dropped."""
    events = events[events["event_id"].isin(controls["event_id"])]
    units = pd.concat(
        [
            events[["event_id", "camera_id"]].assign(treated=True),
            controls.assign(treated=False),
        ]
    )
    weeks = enforced.loc[enforced["enforced"], ["week"]]
    windows = events[["event_id", "event_week", "window_start", "window_end"]].merge(
        weeks, how="cross"
    )
    windows = windows[
        windows["week"].between(windows["window_start"], windows["window_end"])
    ]
    panel = (
        units.merge(windows[["event_id", "event_week", "week"]], on="event_id")
        .merge(tickets, on=["camera_id", "week"], how="left")
        .fillna({"tickets": 0})
    )
    panel["rel_week"] = (
        ((panel["week"] - panel["event_week"]) / WEEK).round().astype(int)
    )
    panel["log_tickets"] = np.log1p(panel["tickets"])
    log.info(
        "stack_event_panel: %d rows, %d events, %.0f%% zero-ticket weeks",
        len(panel),
        panel["event_id"].nunique(),
        100 * (panel["tickets"] == 0).mean(),
    )
    return panel.drop(columns="event_week").sort_values(
        ["event_id", "treated", "camera_id", "week"], ignore_index=True
    )


def load_ticket_event_panel(
    config: TicketEventConfig | None = None,
    weekly: pd.DataFrame | None = None,
    enforced: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The stacked panel and its events. Pass `weekly`, `enforced` (from
    `cameras.load_weekly_tickets`) to skip re-reading the ticket tables."""
    config = config or TicketEventConfig()
    if weekly is None or enforced is None:
        weekly, enforced = load_weekly_tickets()
    neighbor_config = CameraNeighborConfig(
        radius_ft=config.radius_ft, search_ft=config.control_max_ft
    )
    cameras = merge_camera_locations(
        read_camera_data("camera_activation_dates"), neighbor_config
    )
    pairs = neighbor_pairs(cameras, neighbor_config)
    events = select_events(cameras, pairs, enforced, config)
    controls = select_controls(events, cameras, pairs, config)
    tickets = camera_weekly_tickets(weekly, cameras)
    return stack_event_panel(events, controls, tickets, enforced), events
