# Current Status

> Temporary context. Update it as items are finished and delete what's resolved. The lasting rules are in `AGENTS.md`, and background is in `README.md`.

## Direction
DOT agreed (Nov 2026) that we focus on **speed cameras**. About 3,000 speed cameras switched on between 2017 and 2024, so we can measure their effect. Only a few dozen red light cameras did. The project now has two parts:
1. **Camera effect:** how much a speed camera cuts crashes, and at which kinds of sites.
2. **Placement:** does ranking sites by **risk × effect** beat placing cameras where crashes are highest? This idea comes from Nguyen (2026), "Learning to allocate automated speed enforcement" (*Case Studies on Transport Policy*). We keep its policy comparison and stress tests, at site level instead of borough level, and without its reinforcement learning.

## Plan
| Step | What | Status |
|---|---|---|
| Site × year table | LION intersection and mid-block sites, crash counts, road features, camera flags (`preprocessing/panel.py`) | Done |
| KSI risk model | `NegativeBinomialModel` with top-k and calibration validation (midterm notebook) | Done. Still to do: exclude or flag sites that already have a camera, so risk means "without a camera" |
| Speed-camera activation dates | `camera_activation_dates.csv` | Needs a speed-specific rule (see below) |
| Speed-camera locations | `camera_locations.py`, `camera_directions.py` | Needs a location check (see below) |
| Comparison group | Staggered: a non-camera site-year is `unexposed` until a speed camera within ¼ mi (provisional, see below) activates, then `exposed` for good (`preprocessing/comparison.py`, #27). Isolated/cluster cameras are compared with unexposed site-years (first-camera effect); neighbor-already-active cameras (#63) with exposed ones (marginal effect). Unexposed sites at ¼ mi: 128k in 2017, 37k in 2025 | Done (#27). Treated sites: `treated_sites` (#72) |
| Baseline | SPF (#75): four negative binomial fits (unexposed/exposed × intersection/mid-block) on site features only, year-matched roads 2017–25 (`experiments/eb_spf.ipynb`). EB expected counts for first-camera sites (#77): 146.9 ± 7.8 after-period KSI without cameras; calibration checks −2.0% and +1.3%. Before the marginal effect, fix the exposed-pool year factors (5–25% above never-exposed at intersections after 2020) | SPF and first-camera EB in review; marginal EB to do |
| Camera effect | EB can't identify it: KSI θ 1.42 with a matching placebo excess (#79); injury θ 1.17 with a failed EB check, a composition-biased trend (θ 1.04 with a fixed-composition trend) (#80). Staggered comparison with not-yet-treated camera sites (#87): injury placebo gate fails (pre-activation spike, then flat); KSI 0.67 (±47%). **Effect not identified with public data. Finish checks: #90** (co-treatment, LION locations, catchments, placement, figures). Earlier design: EB before–after at camera sites. Site types fixed Nov 30: intersection × high/low foot traffic, with mid-block sites taking the pooled effect because NYPD places most crashes at intersections (`model/EB_AND_SITING.md`; block-level check #74). Checks: the Q3 2024 NYPD location-recording change; staggered rollout; enforced vs. unenforced hours; the August 2022 switch to 24/7 | To do |
| Placement comparison | The effect isn't identified, so risk × effect can't be ranked. Instead (#90 item 4, `experiments/placement.ipynb`): current speed cameras (LION-placed) sit at sites holding **5%** of predicted 2026 KSI, against **24%** for the same number of highest-risk **school-zone** sites (26% counting every site). School zones (1,320 ft of a K-12 school, VTL §1180-b) cover 73% of sites and 81% of predicted KSI (#97). 155 of the top 1,000 sites are in school zones with no camera within ¼ mi. Under *assumed* 10–30% KSI effects, 100 new cameras there would prevent about 6–17 KSI a year. Caveats: eligibility is approximate (school points, no exit-ramp rule, DOT's zone list isn't public); risk is measured with cameras in place | Done (in review) |
| Equity report | Who gets cameras under each rule, using Census data (#34) for evaluation only, not as model features | To do |

**Outcomes (changed Dec 1):**
- **Camera effect:** injury crashes are now the primary outcome (#80). KSI is secondary.
  - Why: the 2019 KSI coding change raised KSI 18% in 2019 while injury crashes fell 5%. The comparison group did **not** cancel it.
  - The KSI effect came out at θ = 1.42, with the same 1.39× excess in a placebo year before activation (#79).
- **Risk model and siting:** stay on KSI.
  - Siting uses benefit = KSI risk × (1 − injury CMF), assuming cameras cut KSI at least as much as injury crashes.
  - Checks: KSI vs. injury θ by site type, and the stress test.
- **Risk model features:** KSI history from 2019 onward, as before.

## Speed-camera data fixes (do these first)
- **Activation rule (#23), in review:** `preprocessing/cameras.py` replaces the `archive/eric/` notebook (rebuild with `uv run python -m preprocessing.cameras`, about 10 minutes). Speed cameras are judged only on weeks the schedule allowed (no pre-2019 summers, no school holidays). 446 cameras running before the June 2016 data start are flagged `left_censored`: leave them out of before–after comparisons. 95 speed activations right after the July 2019 and August 2022 schedule changes get "medium" confidence. Tickets listed in two fiscal-year tables (1.9M) are counted once, and 1,017 locations with no sustained run and under 100 tickets (text typos) are dropped. The default threshold is **not** scaled by hours, because tickets per camera fall as hours grow (median 51 a week before 2019, 18 since 24/7). For stress tests, the file also has `activation_date_unadjusted` (no schedule), `activation_date_hours_scaled` and `first_ticket_date`; they move 32, 113 and 187 speed cameras to a different year.
- **Locations (#45):** 603 speed-camera rows share coordinates with another row, and some block-style locations are geocoded to the wrong borough (e.g. "1 AV E 7 ST – E 14 ST" lands in Brooklyn). Add a borough-consistency check.
- **Spillover:** speed cameras slow a whole corridor, so leave sites near a camera out of the comparison group (#27, #28).

## Things to verify
- **School zones:** we don't filter sites by school zone. A ¼-mile radius around schools covers most of the city, there's no public list of the 750 camera zones, and public school data is incomplete. Placement produces a ranked list that DOT screens for eligibility at the end. Still worth asking DOT how many of the 750 zones are in use and whether the cap changed after 2022, since that sets how many new cameras are realistic.
- **Comparison radius (¼ mi) is provisional.** It matches #63, which gives no reason for it; ask Eric where it came from (possibly the school-zone ¼-mi rule, which is about siting, not spillover). Interim evidence is #64's ticket rings: about −5% out to 1,000 ft, −1.8% (n.s.) at 1,000–1,320 ft and about 0 beyond ¼ mi. That is tickets, not crashes, so #28's crash rings set the final value.
- **Weekly camera-effect model:** README mentions one in `archive/eric/`, but it isn't on `main` or `eric-eda`. Ask Eric.

## Open decisions
- Which layer holds the benefit calculation and the placement comparison?
## Data issues
- **Crash cache column swap:** in our `crashes` table, `cross_street_name` holds house-number addresses and `off_street_name` holds cross streets. No code reads them yet; check `data/download.py` before anyone does.

## External data
- **Pending, don't build against yet:** DOT crash narratives (MV-104), which may be released later for QA/QC.

**NYC Walks pedestrian volume (#33), in review.**
- **What we use:** City Form Lab's ([project page](https://cityform.mit.edu/projects/nycwalks); Sevtsuk et al., *Nature Cities*, doi:10.1038/s44284-025-00383-y) published SHP of modeled peak-hour pedestrian volume per sidewalk and crosswalk segment for a typical 2018–19 weekday. No license is stated, so cite the paper. Download it with `data.download.download_nycwalks()`.
- **Features:** `preprocessing/pedestrians.py` takes the busiest segment within 100 ft of each site (weekday 8–9 AM + 12:30–1:30 PM + 5–6 PM) and gives `FEATURE_SETS["pedestrian"]`. 97% of intersections and 95% of mid-block sites match; the rest get the median and `ped_missing`.
- **Not used:** the paper's `.pckl` files are Random Forest calibrators. Rerunning them needs their `madina` network model and proprietary InfoGroup business data, so we use the published estimates only.
- **Caveats:** it's a pre-COVID snapshot, so it's a fixed site feature, not change over time. It underestimates the busiest places (held-out R² about 0.7 on weekdays).
- **Holdout check** (`experiments/pedestrian_exposure.ipynb`): **keep it in the EB baseline.**
  - Without crash history, top-1,000 KSI capture rises from 6.0% to 7.6% (+1.6 points, 95% interval +0.9 to +2.4), about 1.5× expected KSI per doubling of foot traffic.
  - With crash history the change is within noise (+0.2 points).
  - Speed-camera sites are busier on foot (standardized difference 0.27), but road features already explain that (about 0 after them).
- **Still to check (later robustness checks):** injury and pedestrian-injury outcomes. The earlier convergence failure may be fixed by `start_alpha` (#76). For pedestrian KSI, foot traffic is the natural exposure. The main KSI outcome mixes pedestrians, cyclists and occupants, so the foot-traffic term partly stands in for density.
- **MapPLUTO (#33 part 2):** test it only as an addition to road-only + pedestrian.

Combine it with the other exposure proxies: LION road class and lanes, and Citi Bike (#51). Following the paper, report results under several exposure versions rather than relying on one.

**Traffic counts (#35), in review: don't use.** `preprocessing/traffic.py` turns DOT's Automated Traffic Volume Counts (`7ym2-wayt`, `data.download.download_traffic_counts()`) into weekday daily traffic per site, and `experiments/traffic_exposure.ipynb` tests it.
- Counts reach only 4.5% of sites (11.5% of KSI, 9.4% of speed-camera sites), mostly big roads. Filling in the rest from road features gives a cross-validated R² of 0.24.
- On the road-only + pedestrian model, no version (counted flag, imputed, counted-else-imputed, counted sites only) changes top-k KSI capture beyond noise. After road and pedestrian features, traffic is 1.05× KSI per doubling (0.95 to 1.17).
- Only a source that covers every segment (e.g. NYSDOT AADT) would be worth revisiting.

## Out of scope (decided Dec 2, time)
- **Marginal effect** (a camera added next to a running one): needs the exposed-pool trend fixed, and selection dominates anyway (#87).
- **Mid-block block-level check (#74):** mid-block sites can't carry an effect either way.
- **311 complaints, MapPLUTO, equity report (#34), pedestrian-KSI robustness:** none changes the identification conclusion.
- **Cyclist exposure (limitation):** not in NYC Walks, which covers pedestrian trips only. DOT bike counters were tested with no significant gain (#51, Jacob, branch `jacob-bicycle-feature`, not merged). Citi Bike wasn't tested: its coverage is uneven and expanded over the study period. Cyclists are about 16% of KSI.
