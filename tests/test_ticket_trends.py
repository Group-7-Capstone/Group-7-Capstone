"""Tests for the first-year ticket drop-off (#58)."""

import numpy as np
import pandas as pd
import pytest

from preprocessing.config import TicketDropoffConfig
from preprocessing.ticket_trends import (
    calendar_hours,
    camera_weeks,
    corrected_rates,
    first_year_declines,
)

SCHEDULE = pd.DataFrame({
    "start_date": ["2014-01-01", "2019-07-01", "2022-08-01"],
    "end_date": ["2019-06-30", "2022-07-31", None],
    "hours_of_opp": ["7am-5pm", "6am-10pm", "All"],
    "days_of_opp": ["Mon-Fri", "Mon-Fri", "All"],
    "months_of_opp": ["September-June", "All", "All"],
})


def test_calendar_hours_by_period_summer_and_boundary_week():
    weeks = pd.to_datetime(["2018-07-09", "2018-10-01", "2019-06-24", "2021-03-01", "2022-08-01"])
    h = calendar_hours(pd.Series(weeks), SCHEDULE)
    assert h[pd.Timestamp("2018-07-09")] == 0  # pre-2019 summer
    assert h[pd.Timestamp("2018-10-01")] == 50  # 10 h x 5 days
    # Mon Jun 24-Sun 30 2019: Sun Jun 30 is old period; Mon-Fri at 10 h
    assert h[pd.Timestamp("2019-06-24")] == 50
    assert h[pd.Timestamp("2021-03-01")] == 80
    assert h[pd.Timestamp("2022-08-01")] == 168


def test_calendar_hours_rejects_non_monday_weeks():
    with pytest.raises(ValueError):
        calendar_hours(pd.Series(pd.to_datetime(["2021-03-02"])), SCHEDULE)


def _cameras(**overrides):
    base = {"search_query": ["A"], "camera_type": ["Speed"], "violation_code": [36],
            "inferred_activation_date": ["2021-03-03"], "last_ticket_date": ["2021-04-01"],
            "activation_confidence": ["high"], "left_censored": [False]}
    base.update(overrides)
    return pd.DataFrame(base)


def test_camera_weeks_anchors_on_next_monday_zero_fills_and_clips():
    weekly = pd.DataFrame({"violation_code": [36, 36, 7], "search_query": ["A", "A", "A"],
                           "week": pd.to_datetime(["2021-03-08", "2021-03-22", "2021-03-15"]),
                           "tickets": [5, 3, 99]})
    out = camera_weeks(weekly, _cameras(), last_week=pd.Timestamp("2021-03-22"))
    assert out["week"].min() == pd.Timestamp("2021-03-08")  # Wed Mar 3 -> Mon Mar 8
    assert out["week"].max() == pd.Timestamp("2021-03-22")  # clipped at last_week
    assert out["tickets"].tolist() == [5, 0, 3]  # red-light row ignored, gap filled


def test_corrected_rates_leave_one_out_and_minimum_references():
    cfg = TicketDropoffConfig(established_weeks=0, minimum_references=2)
    week = pd.Timestamp("2021-03-01")
    panel = pd.DataFrame({"search_query": list("ABC"), "week": [week] * 3,
                          "activation": [week] * 3, "tickets": [80, 160, 240],
                          "activation_confidence": ["high"] * 3})
    out = corrected_rates(panel, pd.Series({week: 80.0}), cfg).set_index("search_query")
    # A's rate 1.0 vs the mean of B and C (2.0, 3.0) = 2.5
    assert out.loc["A", "corrected_rate"] == pytest.approx(0.4)
    strict = corrected_rates(panel, pd.Series({week: 80.0}),
                             TicketDropoffConfig(established_weeks=0, minimum_references=3))
    assert strict["corrected_rate"].isna().all()  # only 2 references besides itself


def test_first_year_declines_formula_and_status():
    cfg = TicketDropoffConfig()
    anchor = pd.Timestamp("2021-03-01")
    rate = np.r_[np.full(13, 2.0), np.full(26, 1.5), np.full(13, 1.0)]
    rows = pd.DataFrame({"search_query": "A", "anchor": anchor,
                         "week": anchor + pd.to_timedelta(7 * np.arange(52), unit="D"),
                         "corrected_rate": rate})
    short = rows.iloc[:30].assign(search_query="B")
    cams = pd.concat([_cameras(), _cameras(search_query=["B"]),
                      _cameras(search_query=["C"], left_censored=[True])])
    out, curves = first_year_declines(pd.concat([rows, short]), cams, cfg)
    out = out.set_index("search_query")
    assert out.loc["A", "decline_52w_pct"] == pytest.approx(50.0)
    assert out.loc["B", "outcome_status"] == "incomplete_first_year"
    assert out.loc["C", "outcome_status"] == "left_censored"
    assert list(curves.index) == ["A"] and curves.shape[1] == 52
