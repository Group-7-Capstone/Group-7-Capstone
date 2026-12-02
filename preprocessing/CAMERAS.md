# Camera locations and activation dates: exact logic

There is no public list of camera locations or install dates, so both are inferred from ticket data. This file says exactly how, which fields are used, and how precise each result is. Steps marked **(open PR)** aren't on `main` yet.

## 1. Source data

| Source | Fields used | Precision |
|---|---|---|
| Parking Violations Issued, one dataset per fiscal year (NYC Open Data), cached as `tickets_fy2017`–`tickets_fy2027` | `summons_number`, `violation_code` (36 = school-zone speed, 7 = red light), `street_name`, `intersecting_street`, `issue_date` | `issue_date` is a **day**; time of day isn't used. Treated as the violation date (not verified with DOT). |
| `data/camera_data/speed_camera_schedule.csv` (from DOT) | `start_date`, `months_of_opp`, `days_of_opp`, `hours_of_opp` | Periods: 7am–5pm school-year weekdays until June 2019; 6am–10pm weekdays until July 2022; 24/7 since Aug 1, 2022 |
| `data/camera_data/yearly_camera_coordinates.csv` | `search_query`, `Latitude`, `Longitude` | One **ArcGIS** geocode per location text, made in `archive/eric/all_tickets.ipynb`. It's the same point in every year (0 of 4,529 locations vary). |

The ticket data starts in mid-May to June 2016, and the earliest camera ticket is May 16, 2016. Cameras have run since 2014.

## 2. What a "camera" is

The unit is a **location text**, `search_query`, built from `street_name + " " + intersecting_street` (`camera_directions.camera_search_query`):
- converted to upper case
- direction tokens (NB, S/B, …) and anything in parentheses removed
- "@" becomes "AND"
- spaces collapsed, then ", NEW YORK, NY" appended

Example: `ASTORIA BLVD S (E/B) @ 77TH ST` becomes `ASTORIA BLVD S AND 77TH ST, NEW YORK, NY`.

Consequences:
- **One location text can be several physical cameras,** for example both directions of an approach. `camera_directions.py` splits them into enforced approaches.
- **One physical camera can appear under several texts** (typos, different street order). 785 rows of `camera_activation_dates.csv` share coordinates with another row.
  - **(open PR #65):** `camera_neighbors.merge_camera_locations` treats texts whose geocodes are under 100 ft apart as **one camera**, with its earliest activation, its latest last ticket, and left-censored if any of its texts is.

## 3. Activation date (`preprocessing/cameras.py`, #23)

All thresholds are in `CameraActivationConfig`.

1. **Count tickets per location per week.** Weeks start on **Monday**. A ticket listed in two fiscal-year tables (same `summons_number`) is counted once. Tickets missing either street, or issued before Jan 1, 2016, are dropped.
2. **Decide which weeks count, for speed cameras.**
   - The schedule must permit that month: before July 2019, September–June only.
   - Citywide speed tickets must reach **25%** of the median week in that schedule period. This drops school holidays.
   - Red-light cameras count every week.
3. **The activation is the Monday that starts the first run of 3 counted weeks in a row with ≥ 5 tickets each** (`inferred_activation_date`).
   - Weeks with no tickets count as 0, so they break a run.
   - A location with no such run falls back to its first ticket week (`activation_method = first_ticket_week`).
4. **Drop fragments:** locations with no sustained run and fewer than **100 tickets** in total are typos, not cameras.
5. **Flags:**
   - `left_censored`: activation before **Sept 18, 2016**. These cameras were already running when the data starts. It includes the return from the summer 2016 break (117 "activations" in the first two weeks of Sept 2016, against ≤ 5 in 2017 and 2018). **Excluded from before/after comparisons.**
   - `activation_confidence`:
     - "low": fallback date (331 rows)
     - "medium": a speed activation within **4 weeks after** a schedule change (July 2019, August 2022), since the extra tickets may be more hours, not a new camera (95 rows)
     - "high": everything else (3,167 rows)
6. **Coordinates:** each location's ArcGIS geocode is joined by `search_query`. Locations that were never geocoded are dropped.

**Alternative dates for stress tests**, in the same file:

| Column | Rule | Speed cameras that change year |
|---|---|---|
| `activation_date_unadjusted` | No schedule | 32 |
| `activation_date_hours_scaled` | Threshold scaled by permitted hours | 113 |
| `first_ticket_date` | First ticket week | 187 |

**Precision.**
- Dates are **weeks** (always a Monday). For a typical camera the first ticket falls in its activation week (median lag 0 weeks).
- There may be a **warning or installation period** before the first ticket. #64 saw tickets at nearby cameras start falling 6–8 weeks before a new camera's first ticket. Ask DOT how long the warning period is.
- `last_ticket_date` is the Monday of the last week with any ticket. It marks when a location stopped (or the end of the data, Aug 2026).

**Output:** `data/camera_data/camera_activation_dates.csv`
- 3,593 location rows: 2,990 speed and 603 red light
- 446 left-censored (284 of them speed)
- Rebuild with `uv run python -m preprocessing.cameras` (about 10 minutes).

## 4. Location

There are two versions of each camera's location.

1. **Raw geocode** (`Latitude`, `Longitude`): ArcGIS's reading of the location text. **This is what the pipeline uses today.**
   - The query has no borough, so some locations land in the wrong borough. Example: "1 AV E 7 ST – E 14 ST" lands in Brooklyn (#45).
   - Mid-block cameras ("STREET. CROSS1 - CROSS2") usually snap to an intersection.
2. **LION-placed** (`camera_locations.locate_cameras`):
   - The camera's street is the longest LION street name that starts the text.
   - The cross street or streets come later in the text.
   - The point is the LION node where they meet, or the midpoint of two intersections for a mid-block camera.
   - Repeated street pairs in two boroughs take the node nearest the raw geocode ("medium").
   - Unmatched texts keep the raw geocode ("unverified": 325 of 3,593).

   **Not yet used for sites.** In Fei's #27 run it changed the site for **1,144 of 3,593** records and moved 391 by more than 500 ft. This is the largest known location error in the pipeline. Switching to it is an open decision.

## 5. From camera to site, and to analysis groups

| Step | Rule | Where |
|---|---|---|
| Camera → site | Nearest site centroid within **150 ft** (`PanelConfig.camera_radius_ft`). 3,522 of 3,593 raw geocodes match. | `panel.assign_cameras`, `panel.nearest_site` |
| Risk panel flags | `speed_active` / `rlc_active` in year *t* = activated **before Jan 1 of *t***. `camera_site` = the site has any camera, ever. | `panel.add_camera_flags` |
| Comparison exposure | A non-camera site is `exposed` from the **calendar year** a speed camera within **¼ mi** (straight line, provisional) activates, for good; earlier years are `unexposed`. Left-censored cameras expose from the start. | `comparison.exposure_status` (#27) |
| Neighbor status **(open PR #65)** | At activation, another speed camera within ¼ mi that activated ≥ 90 days earlier and was still ticketing means `neighbor_already_active`; within ±90 days means `cluster`; otherwise `isolated`. | `camera_neighbors.neighbor_status` |
| Treated site **(open PR #73)** | The earliest activation among a site's merged cameras, and its neighbor status. Cohort = activation **year**. Before = 2017 to cohort − 1. The activation year is in neither period. After = cohort + 1 to the earlier of 2025 and the last-ticket year. Kept only if not left-censored and with ≥ 1 before and ≥ 1 after year. | `comparison.treated_sites` |

## 6. Known limitations, in order of likely impact

1. **Raw geocodes, not LION placement:** about a third of records would change site. This mostly **dilutes** effects toward no change.
2. **Calendar-year resolution in the analysis:** a camera activated in December and one activated in January of the next year land in different cohorts. The activation year is dropped from both periods to limit this.
3. **Location text ≠ physical camera:** merging texts within 100 ft (#65) is a heuristic.
4. **Warning period unknown:** the true start may come weeks before the first ticket.
5. **Schedule-change confusion:** 95 "medium" activations may be existing cameras ticketing more hours.
