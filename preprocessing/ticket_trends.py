"""First-year drop-off in speed-camera tickets (#58).

Reproduces the core of Yihan's #58 analysis (`yihan/pipeline-integration`,
`experiments/camera-ticket-trends/issue58-review/README.md`) on the shared ticket
tables, without its clustering. Steps:

1. `load_weekly_ticket_counts`: weekly tickets per camera from every ticket table
   (`cameras.load_weekly_tickets`), cached because it reads ~40M tickets.
2. `camera_weeks`: one row per speed camera and week, from the first Monday on or
   after activation through its last full week of ticketing, zero-filled.
3. `calendar_hours`: permitted enforcement hours per week, summed day by day from
   DOT's schedule (so boundary weeks and pre-2019 summers come out right).
4. `corrected_rates`: tickets per permitted hour, divided by the leave-one-out mean
   of established cameras in the same calendar week. This removes citywide shocks
   (summers, holidays, COVID, schedule changes) that hit each camera at a different
   point in its first year.
5. `first_year_declines`: per camera, 100 x (1 - mean(weeks 40-52) / mean(weeks
   1-13)) of the corrected rate, with the eligibility rules of the #58 review.

These are ticket trends at the camera, not crashes, and fewer tickets can mean
slower driving or drivers avoiding the street.
"""

import logging

import numpy as np
import pandas as pd

from data.reader import read_camera_data
from preprocessing.base import cached_frames
from preprocessing.cameras import (
    SPEED,
    load_weekly_tickets,
    permitted_hours_per_week,
    permitted_months,
)
from preprocessing.config import CameraActivationConfig, TicketDropoffConfig

log = logging.getLogger(__name__)


def load_weekly_ticket_counts(
    config: CameraActivationConfig | None = None,
) -> pd.DataFrame:
    """`cameras.load_weekly_tickets`' weekly counts, reused from `data/processed/`
    when nothing they depend on changed (`preprocessing.base.cached_frames`)."""
    config = config or CameraActivationConfig()
    return cached_frames("weekly_tickets", [config],
                         lambda: (load_weekly_tickets(config)[0],))[0]


def calendar_hours(weeks: pd.Series, schedule: pd.DataFrame) -> pd.Series:
    """Permitted hours for each Monday-start week, summed day by day.

    Days outside every schedule period are missing, so a week touching one is
    missing; weekends and out-of-season days inside a period count as zero.
    """
    weeks = pd.DatetimeIndex(pd.to_datetime(weeks)).unique().sort_values()
    if weeks.empty or (weeks.dayofweek != 0).any():
        raise ValueError("calendar_hours needs Monday-start weeks")
    days = pd.date_range(weeks.min(), weeks.max() + pd.Timedelta(days=6))
    hours = pd.Series(np.nan, index=days)
    for row in schedule.itertuples(index=False):
        end = days.max() if pd.isna(row.end_date) else pd.Timestamp(row.end_date)
        period = (days >= pd.Timestamp(row.start_date)) & (days <= end)
        n_days = 7 if row.days_of_opp.strip().lower() == "all" else 5
        daily = permitted_hours_per_week(row.hours_of_opp, row.days_of_opp) / n_days
        allowed = days.month.isin(list(permitted_months(row.months_of_opp)))
        allowed &= (days.dayofweek < 5) | (n_days == 7)
        hours[period] = np.where(allowed[period], daily, 0.0)
    weekly = hours.groupby(days.to_period("W-SUN").start_time).sum(min_count=7)
    return weekly.reindex(weeks)


def camera_weeks(
    weekly: pd.DataFrame, cameras: pd.DataFrame, last_week: pd.Timestamp
) -> pd.DataFrame:
    """One row per speed camera and Monday week, from its anchor (the first Monday
    on or after `inferred_activation_date`) through the earlier of its last ticket
    week and `last_week`, with `tickets` zero-filled. Keeps `activation`, `anchor`,
    `activation_confidence` and `left_censored`."""
    cams = cameras[cameras["camera_type"] == "Speed"].copy()
    cams["activation"] = pd.to_datetime(cams["inferred_activation_date"])
    cams["anchor"] = cams["activation"] + pd.to_timedelta(
        (-cams["activation"].dt.dayofweek) % 7, unit="D")
    last = pd.to_datetime(cams["last_ticket_date"])
    end = (last - pd.to_timedelta(last.dt.dayofweek, unit="D")).clip(upper=last_week)
    n = ((end - cams["anchor"]).dt.days // 7 + 1).clip(lower=0).astype(int)
    rows = cams.loc[cams.index.repeat(n), ["search_query", "activation", "anchor",
                                           "activation_confidence", "left_censored"]]
    offset = np.concatenate([np.arange(k) for k in n]) if n.sum() else np.array([], int)
    rows["week"] = rows["anchor"] + pd.to_timedelta(7 * offset, unit="D")
    speed = weekly[weekly["violation_code"] == SPEED][["search_query", "week", "tickets"]]
    out = rows.merge(speed, on=["search_query", "week"], how="left")
    out["tickets"] = out["tickets"].fillna(0).astype("int64")
    log.info("camera_weeks: %d speed cameras, %d camera-weeks (%d with no tickets)",
             len(cams), len(out), (out["tickets"] == 0).sum())
    return out.reset_index(drop=True)


def corrected_rates(
    panel: pd.DataFrame, hours: pd.Series, config: TicketDropoffConfig
) -> pd.DataFrame:
    """Add `tickets_per_hour` and `corrected_rate`: tickets per permitted hour ÷ the
    leave-one-out mean of established cameras (running `established_weeks` or more,
    confidence in `activation_confidences`) in the same week. Weeks with no
    permitted hours, or fewer than `minimum_references` reference cameras, are NA."""
    out = panel.copy()
    out["permitted_hours"] = out["week"].map(hours)
    out["tickets_per_hour"] = out["tickets"] / out["permitted_hours"].where(
        out["permitted_hours"] > 0)
    age = (out["week"] - out["activation"]).dt.days / 7
    reference = (age >= config.established_weeks) & out["activation_confidence"].isin(
        config.activation_confidences)
    ref = out["tickets_per_hour"].where(reference)
    total = ref.groupby(out["week"]).transform("sum")
    count = ref.groupby(out["week"]).transform("count")
    own = ref.notna().astype(int)
    out["reference_count"] = count - own
    out["reference_mean"] = (total - ref.fillna(0)) / out["reference_count"].where(
        out["reference_count"] > 0)
    usable = (out["reference_count"] >= config.minimum_references) & (out["reference_mean"] > 0)
    out["corrected_rate"] = (out["tickets_per_hour"] / out["reference_mean"]).where(usable)
    log.info("corrected_rates: %d of %d camera-weeks usable",
             out["corrected_rate"].notna().sum(), len(out))
    return out


def first_year_declines(
    corrected: pd.DataFrame, cameras: pd.DataFrame, config: TicketDropoffConfig
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (outcomes, curves).

    `outcomes`: one row per speed camera with `outcome_status` (first that applies:
    left_censored, low_activation_confidence, incomplete_first_year,
    insufficient_corrected_weeks, zero_baseline, else eligible), the window means
    and `decline_52w_pct`. `curves`: corrected rate by camera and `relative_week`
    1..`horizon_weeks`, eligible cameras only.
    """
    h, w = config.horizon_weeks, config.window_weeks
    rows = corrected.assign(
        relative_week=(corrected["week"] - corrected["anchor"]).dt.days // 7 + 1)
    rows = rows[rows["relative_week"].between(1, h)]
    panel = rows.pivot(index="search_query", columns="relative_week",
                       values="corrected_rate")
    weeks_seen = rows.groupby("search_query")["relative_week"].nunique()
    cams = cameras[cameras["camera_type"] == "Speed"].set_index("search_query")
    out = cams[["inferred_activation_date", "activation_confidence", "left_censored"]].copy()
    panel = panel.reindex(index=out.index, columns=range(1, h + 1))
    early, late = panel.iloc[:, :w], panel.iloc[:, -w:]
    out["early_weeks"], out["late_weeks"] = early.count(axis=1), late.count(axis=1)
    out["early_mean"], out["late_mean"] = early.mean(axis=1), late.mean(axis=1)
    complete = out.index.map(weeks_seen).fillna(0).to_numpy() >= h
    few = (out["early_weeks"] < config.minimum_window_weeks) | (
        out["late_weeks"] < config.minimum_window_weeks)
    out["outcome_status"] = np.select(
        [out["left_censored"].astype(bool),
         ~out["activation_confidence"].isin(config.activation_confidences),
         ~complete, few, ~(out["early_mean"] > 0)],
        ["left_censored", "low_activation_confidence", "incomplete_first_year",
         "insufficient_corrected_weeks", "zero_baseline"], default="eligible")
    ok = out["outcome_status"] == "eligible"
    out["decline_52w_pct"] = (100 * (1 - out["late_mean"] / out["early_mean"])).where(ok)
    log.info("first_year_declines: %s", out["outcome_status"].value_counts().to_dict())
    curves = panel[ok].rename_axis(columns="relative_week")
    return out.reset_index(), curves


def build_ticket_dropoff(
    config: TicketDropoffConfig | None = None,
    activation_config: CameraActivationConfig | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (outcomes, curves, corrected) from the cached weekly counts."""
    config = config or TicketDropoffConfig()
    weekly = load_weekly_ticket_counts(activation_config)
    cameras = read_camera_data("camera_activation_dates")
    last_week = weekly["week"].max() - pd.Timedelta(days=7)  # the final week may be partial
    panel = camera_weeks(weekly, cameras, last_week)
    hours = calendar_hours(panel["week"], read_camera_data("speed_camera_schedule"))
    corrected = corrected_rates(panel, hours, config)
    outcomes, curves = first_year_declines(corrected, cameras, config)
    return outcomes, curves, corrected
