"""Tests for the neighbor ticket event panel (preprocessing/ticket_events.py)."""

import pandas as pd
from pyproj import Transformer

from preprocessing.camera_neighbors import neighbor_pairs
from preprocessing.config import CameraNeighborConfig, SiteConfig, TicketEventConfig
from preprocessing.ticket_events import (
    add_event_geometry,
    camera_weekly_tickets,
    select_controls,
    select_events,
    stack_event_panel,
)

CONFIG = TicketEventConfig()
PAIRS_CONFIG = CameraNeighborConfig(search_ft=CONFIG.control_max_ft)
TO_LONLAT = Transformer.from_crs(SiteConfig().crs, "EPSG:4326", always_xy=True)


def _cameras():
    # camera_id: (x ft, activation date)
    layout = {
        0: (0, "2017-01-02"),  # A
        1: (1000, "2020-09-07"),  # B: switches on 1,000 ft from A
        2: (-3000, "2017-01-02"),  # control for A (4,000 ft from B)
        3: (-5200, "2017-01-02"),  # in A's control band, but E switches on next to it
        4: (-5700, "2020-10-05"),  # E (2,700 ft from the control)
        5: (20000, "2017-01-02"),  # A2
        6: (20500, "2022-09-05"),  # B2: window crosses the Aug 2022 schedule change
        7: (40000, "2017-01-02"),  # A3
        8: (40500, "2020-09-07"),  # two cameras switch on near A3
        9: (39500, "2020-11-02"),
    }
    return pd.DataFrame(
        {
            "camera_id": list(layout),
            "x": [float(x) for x, _ in layout.values()],
            "y": 0.0,
            "activation_date": pd.to_datetime([d for _, d in layout.values()]),
            "last_ticket_date": pd.Timestamp("2026-01-05"),
            "left_censored": False,
            "search_queries": [f"q{i}" for i in layout],
        }
    )


def _enforced():
    weeks = pd.date_range("2016-06-13", "2025-12-29", freq="7D")
    starts = pd.to_datetime(["2014-01-01", "2019-07-01", "2022-08-01"])
    period = starts[starts.searchsorted(weeks, "right") - 1]
    return pd.DataFrame({"week": weeks, "period_start": period, "enforced": True})


def _events_and_controls():
    cameras = _cameras()
    pairs = neighbor_pairs(cameras, PAIRS_CONFIG)
    events = select_events(cameras, pairs, _enforced(), CONFIG)
    return events, select_controls(events, cameras, pairs, CONFIG)


def test_select_events_drops_crossing_windows_and_crowded_cameras():
    events, _ = _events_and_controls()
    pairs = set(zip(events["camera_id"], events["neighbor_id"]))
    # (0, 1) is clean; (3, 4) is also a valid event; A2 crosses a schedule change
    # and A3 gets two new neighbors.
    assert pairs == {(0, 1), (3, 4)}
    ab = events[events["camera_id"] == 0].iloc[0]
    assert ab["event_week"] == pd.Timestamp("2020-09-07")
    assert ab["window_start"] == pd.Timestamp("2020-09-07") - pd.Timedelta(weeks=26)


def test_select_controls_skips_disturbed_and_new_cameras():
    events, controls = _events_and_controls()
    ab = events.loc[events["camera_id"] == 0, "event_id"].iloc[0]
    assert controls.loc[controls["event_id"] == ab, "camera_id"].tolist() == [2]
    # A (camera 0) is 5,200 ft from 3, but B switches on next to it: no controls.
    de = events.loc[events["camera_id"] == 3, "event_id"].iloc[0]
    assert de not in set(controls["event_id"])


def test_camera_weekly_tickets_sums_merged_locations_speed_only():
    cameras = pd.DataFrame({"camera_id": [0], "search_queries": ["a | b"]})
    weekly = pd.DataFrame(
        {
            "violation_code": [36, 36, 7],
            "search_query": ["a", "b", "a"],
            "week": pd.Timestamp("2020-01-06"),
            "tickets": [3, 4, 100],
        }
    )
    out = camera_weekly_tickets(weekly, cameras)
    assert out["tickets"].tolist() == [7]


def test_stack_event_panel_fills_missing_weeks_with_zero():
    events, controls = _events_and_controls()
    week = pd.Timestamp("2020-09-07")
    tickets = pd.DataFrame(
        {"camera_id": [0, 0, 2], "week": [week - pd.Timedelta(weeks=1), week, week]},
    ).assign(tickets=[10, 5, 8])
    panel = stack_event_panel(events, controls, tickets, _enforced())
    assert panel["event_id"].nunique() == 1  # the event without controls is dropped
    assert len(panel) == 2 * (2 * CONFIG.window_weeks + 1)
    a = panel[panel["treated"]].set_index("rel_week")["tickets"]
    assert a.loc[-1] == 10 and a.loc[0] == 5 and a.loc[-26] == 0
    assert panel["rel_week"].between(-26, 26).all()


def test_distance_ring_and_placebo_shift():
    cameras = _cameras()
    pairs = neighbor_pairs(cameras, PAIRS_CONFIG)
    ring = TicketEventConfig(min_distance_ft=600)  # keeps A-B (1,000 ft), not D-E (500)
    events = select_events(cameras, pairs, _enforced(), ring)
    assert set(zip(events["camera_id"], events["neighbor_id"])) == {(0, 1)}

    placebo = TicketEventConfig(placebo_shift_weeks=30)  # 52 would cross Jul 2019
    events = select_events(cameras, pairs, _enforced(), placebo)
    ab = events[events["camera_id"] == 0].iloc[0]
    assert ab["event_week"] == pd.Timestamp("2020-09-07") - pd.Timedelta(weeks=30)


def _directions(rows):
    """rows: (search_query, x ft, y ft, street, direction, bearing)."""
    out = []
    for query, dx, dy, street, direction, bearing in rows:
        lon, lat = TO_LONLAT.transform(1_000_000.0 + dx, 200_000.0 + dy)
        out.append(
            {
                "violation_code": 36,
                "search_query": query,
                "lion_street": street,
                "direction": direction,
                "bearing_deg": bearing,
                "bearing_confidence": "high",
                "latitude": lat,
                "longitude": lon,
            }
        )
    return pd.DataFrame(out)


def test_add_event_geometry_same_street_and_upstream():
    cameras = pd.DataFrame(
        {"camera_id": [0, 1, 2, 3, 4], "search_queries": ["a", "b1", "b2", "b3", "a2"]}
    )
    directions = _directions(
        [
            ("a", 0, 0, "MAIN STREET", "E", 90.0),  # A: eastbound traffic
            ("b1", -1000, 0, "MAIN STREET", "E", 90.0),  # west of A: upstream
            ("b2", 1000, 0, "MAIN STREET", "E", 90.0),  # east of A: downstream
            ("b3", 0, 1000, "OTHER STREET", "N", 0.0),
            ("a2", 0, -500, "MAIN STREET", "E", 90.0),  # two approaches
            ("a2", 0, -500, "MAIN STREET", "W", 270.0),
        ]
    )
    events = pd.DataFrame(
        {"event_id": range(4), "camera_id": [0, 0, 0, 4], "neighbor_id": [1, 2, 3, 2]}
    )
    out = add_event_geometry(events, cameras, directions, CONFIG)
    assert out["same_street"].tolist() == [True, True, False, True]
    assert out["b_upstream"].iloc[0] == True
    assert out["b_upstream"].iloc[1] == False
    assert out["b_upstream"].iloc[2:].isna().all()
