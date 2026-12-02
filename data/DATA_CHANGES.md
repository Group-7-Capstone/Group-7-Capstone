# Changes in the open data that shaped our decisions

Each entry gives what changed and when, how big the effect is in our data, and what we decided. Numbers come from the linked issues and notebooks. Items marked **(open PR)** describe work not yet on `main`.

## Crash reporting (NYPD Motor Vehicle Collisions)

| When | Change | Effect in our data | Decision |
|---|---|---|---|
| Mar 2016 | NYPD moved crash reports to an electronic system (FORMS). Person-level data starts Apr 2016. | Earlier years aren't comparable. | Crash data starts **Jan 1, 2017** (`CrashConfig.start_date`). |
| 2017–25 | Recorded crashes fell from 217k (2017) to 83k (2025), almost all of it property-damage-only. Injury and KSI crashes held steady. | A risk model trained on 2022 predicts about **22% too few** KSI for 2023–25; the ranking is unaffected (#54). | Read risk counts for ranking, not as levels. Recalibration is open (#54). |
| 2019 | Serious-injury coding changed (MMUCC 4th edition): new injury categories, and the KSI share of injury crashes jumps. | In the comparison pool, KSI rose **18%** in 2019 while injury crashes fell **5%**. The KSI camera effect came out at θ = 1.42, with the same 1.4× excess in a placebo year *before* activation (#79). | The risk model uses KSI features from **2019 on**. The camera effect uses **injury crashes** as its outcome; KSI is secondary (#80). |
| 2020 | COVID: crashes and injuries dropped. | Injury crashes per 100 comparison site-years: 21.8 (2019) to 15.7 (2020). | Absorbed by year effects in every model. 2020 isn't dropped. |
| Q3 2024 | NYPD records crash locations differently. "Street only" records fell from about 21% to 10% of crashes; "on X at Y" (placed at the intersection) rose from about 49% to 60%, and to 71% of KSI in 2025. | The mid-block share of crashes barely moved (25% → 27%). | The camera effect is re-run with after-periods ending in **2023** as a check (#80). |
| All years | About half of crashes (58% of KSI) are recorded as "on X at Y" and geocoded to the intersection, wherever they happened along the block. | Mid-block sites record few crashes: 0.28 a year vs. 2.0 at intersections, camera or not. | Mid-block sites take the **pooled** camera effect. Block-level check in #74. |
| All years | 7.3% of crashes have missing or out-of-NYC coordinates; 21,589 have no time. | Dropped from site counts (`drop_ungeocoded`). | Logged in `preprocessing/crashes.py`. |
| Our cache | In our `crashes` table, `cross_street_name` holds house-number addresses and `off_street_name` holds cross streets. | No code reads these columns yet. | Check `data/download.py` before using them. |

## Camera tickets (Parking Violations Issued)

| When | Change | Effect in our data | Decision |
|---|---|---|---|
| Ticket data starts mid-May to June 2016; cameras have run since 2014 | Cameras already running look like 2016 activations. | **446** locations (284 speed) activate before Sept 18, 2016. | Flagged `left_censored` and left out of before/after comparisons (#23). |
| Fiscal-year tables overlap | The same ticket appears in two tables. | 1.9M duplicate tickets. | Counted once by `summons_number`. |
| All years | Typos and mis-split location text create fake "cameras." | 1,017 locations with no sustained run and under 100 tickets. | Dropped (`drop_ticket_fragments`). |
| All years | One camera appears under several location texts, and texts lack a borough. | 785 location rows share coordinates; some geocode to the wrong borough. | Texts within 100 ft are merged into one camera **(open PR #65)**. Borough check in #45. LION placement isn't used yet (see `preprocessing/CAMERAS.md`). |

## Speed-camera program (DOT schedule and rollout)

| When | Change | Effect in our data | Decision |
|---|---|---|---|
| Until June 2019 | Cameras ran 7am–5pm on school-year weekdays only. | Summer weeks have no tickets. | Activation is judged only on weeks the schedule allowed (#23). |
| July 2019 | Hours expanded to 6am–10pm on weekdays, year-round; the cap became **750 school zones**. | Tickets per camera changed. | Activations within 4 weeks after the change get "medium" confidence (95 speed rows). |
| Aug 1, 2022 | **24/7** enforcement. | Tickets per camera fell: median 51 a week before 2019, 18 since 24/7. | The weekly ticket threshold is **not** scaled by hours; the scaled version is kept as a stress test. |
| 2019–21 | The rollout. Non-left-censored speed activations: 75 (2017), 59 (2018), 299 (2019), 625 (2020), 572 (2021), 284 (2022), 119 (2023), 306 (2024), 162 (2025). | Coverage became dense. Unexposed comparison sites at ¼ mi fell from about 128k (2017) to 37k (2025). **63%** of camera sites already had a running camera within ¼ mi. | Staggered comparison pool (#27). Two estimands: first-camera and marginal. Comparison radius ¼ mi, provisional until #28. |
| 2016–25 | Cameras stop or move. | **1,018 of 2,990** speed location texts have their last ticket before 2026. Some are relocations; some are text variants. | A camera's after-period ends at its last-ticket year **(open PR #73)**. |
| 2017–24 | Few red-light cameras were added. | 26 red-light activations not left-censored. | The camera effect is estimated for **speed** cameras only (agreed with DOT, Nov 2026). |

## Road and context data

| Source | Change | Decision |
|---|---|---|
| DCP LION | One release per year. 22d was never published. 16d lacks `POSTED_SPEED`; 16d–19d lack `TRUCK_ROUTE_TYPE`. | Road features are **year-matched** (the last release before Jan 1 of each year). Missing fields are filled from the site's next release **(open PR #76)**. |
| MIT NYC Walks | One modeled 2018–19 snapshot. | A fixed site feature; it can't show change over time. |
| DOT traffic counts | Short counts at 4.5% of sites. | Not used: too sparse (#35). |
