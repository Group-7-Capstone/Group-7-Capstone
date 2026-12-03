# Current Status

> Temporary context. Update it as items are finished and delete what's resolved. The lasting rules are in `AGENTS.md`, and background and findings are in `README.md`.

## Direction
DOT agreed (Nov 2026) that we focus on **speed cameras**: about 3,000 switched on between 2017 and 2024, against a few dozen red light cameras. The analysis is complete and merged; the final report remains:
1. **Camera effect:** not detectable in injury crashes at a first camera's site. The cleanest estimate is 0.94 (0.76–1.15), which rules out reductions above about 24%. KSI is suggestive (0.58–0.67) but imprecise.
2. **Direction:** no extra benefit on the enforced approach (#99).
3. **Placement:** cameras sit at sites holding 5% of predicted KSI, against 24% for the best school-zone sites (#97).

Because the effect isn't identified, risk × effect siting (Nguyen 2026) can't be ranked. Placement is reported as coverage instead. Caveats and their evidence: `final-report/VALIDITY.md`.

## Plan
| Step | What | Status |
|---|---|---|
| Site × year table | LION intersection and mid-block sites, crash counts, year-matched road features, camera flags (`preprocessing/panel.py`, `eb_panel.py`), cached (#93) | Done |
| Camera dates, locations, directions | `preprocessing/cameras.py` (#23), LION placement (#45), directions; see `preprocessing/CAMERAS.md` | Done |
| KSI risk model | `NegativeBinomialModel`, top-k and calibration validation (midterm notebook) | Done |
| EB baseline and effect | SPF (#75), expected counts (#77), effect: KSI θ 1.42 with a matching placebo (#79); injury θ 1.17 with a failed trend check (#80) | Done: failed checks, kept as the record of why the design changed |
| Staggered comparison | Future camera sites as comparison (#87): injury placebo gate fails (pre-activation spike) | Merged (#91) |
| Robustness | Vision Zero co-treatment (gate passes when dropped, θ 0.94), LION locations, catchments (#90) | Merged (#92) |
| Gap checks, bound, bridge | Neighbor grouping, comparison-site spike, published estimates, naive → estimate bridge (#98) | Merged (#103) |
| Approach-level effect | Enforced vs. other approaches at the same site (#99) | Merged (#104) |
| Placement | Coverage (#94) and school-zone eligibility (#97) | Merged (#94, #102) |
| Figures and reproducibility | Report figures (#95); one download command, `REPRODUCE.md`, caching (#93, #101) | Merged (#93, #95, #101) |
| Validity table, README, status | `final-report/VALIDITY.md`, README findings and diagram (#100) | Merged (#105) |
| Ticket drop-off | First-year ticket decline per speed camera, reproducing Yihan's #58 on the shared pipeline: median −34%, 81% decline | Merged (#106). #58 stays open for Yihan's clustering, which is only on her branch |

**All merged Dec 3** (#91–#95, #101–#106); #87, #90 and #97–#100 are closed.

**Outcomes:**
- **Camera effect:** injury crashes are the primary outcome. The 2019 KSI coding change makes KSI before–after comparisons spanning 2019 unusable (#79, #80). KSI is secondary.
- **Risk model:** KSI, with KSI-based features from 2019 onward.
- **Comparison buffer:** ¼ mi, settled Dec 3 (#100). #64's ticket rings bound spillover beyond ¼ mi at about 3%.

## Things to ask DOT
- **School zones:** how many of the 750 zones are in use, and the current zone list. We approximate eligibility with 1,320 ft of any K-12 school (#97).
- **Lens orientation:** is the ticketed direction the way the camera faces (#99)?
- **Per-approach speed data:** the only data that could show whether direction matters.

## Things to verify
- **Weekly camera-effect model:** the README mentions one in `archive/eric/`, but it isn't on `main` or `eric-eda`. Ask Eric.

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
- **Highway exit-ramp exclusion** (VTL §1180-b): not applied to school-zone eligibility (#97).
- **#54 (KSI count recalibration):** the placement model, fit on 2022–25, predicts 2026 totals in line with recent observed KSI, so it isn't needed for coverage.
- **Cyclist exposure (limitation):** not in NYC Walks, which covers pedestrian trips only. DOT bike counters were tested with no significant gain (#51, Jacob, branch `jacob-bicycle-feature`, not merged). Citi Bike wasn't tested: its coverage is uneven and expanded over the study period. Cyclists are about 16% of KSI.
