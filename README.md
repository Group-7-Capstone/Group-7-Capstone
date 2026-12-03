# Group 7: Automated Traffic Enforcement in NYC

A three-month Columbia data science capstone with **NYC DOT Town+Gown**, under **Vision Zero**.

**Team 7:** Claire Gallagher, Eric Yi, Yihan Hu, Fei Xue, Jacob Boyar

## The problem
NYC runs over 2,000 school-zone **speed cameras**. State law limits them to school speed zones (750 at a time since July 2019), so every placement has to count. DOT asked what makes a camera effective, and where and in which direction future cameras should go. We set out to measure each camera's effect on crashes against a pre-installation baseline, then compare placement rules on evidence.

## What we found
1. **No detectable change in injury crashes at a first speed camera's own site.**
   - The cleanest estimate is θ = 0.94 (0.76–1.15). That rules out reductions above about 24%, but it can't confirm or rule out the 12–14% reductions published elsewhere.
   - KSI points down in every version (0.58–0.67) but is too imprecise to rely on.
2. **Naive before–after numbers overstate the effect.** A naive comparison shows −24% at camera sites. Most of that drop happened at sites with no camera too. The rest is a crash spike before cameras arrive that fades on its own, at sites that often got other Vision Zero projects at the same time.
3. **The enforced approach gets no extra benefit.** Crashes on the approach a camera tickets fell no more than on the other approaches at the same site. Crash data give no basis for choosing a camera's direction; that rests on per-approach speed data, which DOT holds.
4. **Cameras sit at sites holding 5% of predicted KSI.** The same number of highest-risk sites inside school zones hold 24%. School zones cover 73% of sites, so the legal limit barely narrows the gap. 155 of the 1,000 highest-risk sites are in school zones with no camera within ¼ mi.

5. **Cameras do change ticketed behavior.** At the median speed camera, tickets per enforced hour fall 34% over its first year, after removing citywide shocks, and 81% of cameras decline (#58, from Yihan's analysis). The behavior change is real. Whether it reaches crashes, at a size public data can detect, isn't shown.

Every analysis plan was fixed in a GitHub issue before it ran. Each caveat and the check behind it is in [`final-report/VALIDITY.md`](final-report/VALIDITY.md).

**Why speed cameras, not red light cameras (agreed with DOT, Nov 2026):** about 3,000 speed cameras switched on between 2017 and 2024, which gives before and after periods to estimate an effect. Only a few dozen red light cameras did.

We use **public data only**. DOT's internal camera data can't be released, so we reconstruct camera locations, activation dates and orientation from open data. DOT will cross-check any discrepancies we find.

## Pipeline
```
data/ → preprocessing/ → model/ → validation/
```
| Layer | Role |
|---|---|
| `data/` | Download **raw** data into a local database. `reader.py` returns DataFrames. |
| `preprocessing/` | All cleaning, filtering, joins, spatial snapping and features, plus the inferred camera attributes |
| `model/` | Fit models on preprocessed data |
| `validation/` | Standard metrics and data QA/QC for any model |
| `experiments/` | Analyses built on the layers, one question per notebook |
| `archive/` | Early R&D notebooks by team member, kept for provenance (see its README) |
| `tests/` | `pytest` tests |
| `final-report/`, `midterm-report/` | Report notebooks and figures |

### How the pieces fit
```
 DATA                          PREPROCESSING                  ANALYSES                              RESULTS
 crashes, vehicles (NYPD) ──┐
 LION roads (year-matched) ─┼──► site × year table ──┬──► EB before–after (#79, #80) ───────────► ✗ failed checks
 NYC Walks pedestrians ─────┘                        │    level correction worked; trend didn't      (why the design changed)
                                                     │
 camera tickets ─┐                                   ├──► staggered comparison (#87) ─────────────► camera effect + placebo gate
 DOT schedule ───┴──► activation dates, locations, ──┤    vs. future camera sites                   + robustness (#90, #98)
                      directions                     │                                              + bridge from naive before–after
 Vision Zero projects ───────────────────────────────┤
                                                     ├──► enforced vs. other approaches (#99) ────► does direction matter?
                                                     │
 K-12 schools (Facilities DB) ───────────────────────┴──► KSI risk model ─────────────────────────► placement coverage
                                                                                                   + school-zone eligibility (#97)
```
- **EB before–after (#79, #80):** the level correction for regression to the mean worked. The trend failed both times: the 2019 KSI coding change, then composition bias in the comparison pool. That's why the design changed.
- **Staggered comparison (#87):** camera sites are compared with sites DOT chose for cameras later, observed before their own cameras. The placebo gate fails because of a pre-camera crash spike. It passes once sites with other Vision Zero projects are dropped (#90).
- **Approaches (#99):** the enforced approach is compared with the other approaches at the same site, which cancels site-level confounds.
- **Placement (#94, #97):** the standard KSI risk model, scored for 2026, against where current cameras sit, counting only sites within 1,320 ft of a school.

Decisions and results are recorded in [`model/EB_AND_SITING.md`](model/EB_AND_SITING.md).

### Key documents
| Document | What it covers |
|---|---|
| [`final-report/VALIDITY.md`](final-report/VALIDITY.md) | Every caveat, sorted into tested / shapes the answer / can't test, with its evidence |
| [`model/EB_AND_SITING.md`](model/EB_AND_SITING.md) | Method and decision record: comparison design, outcome choice, results, published estimates |
| [`preprocessing/CAMERAS.md`](preprocessing/CAMERAS.md) | Exactly how camera locations and activation dates are inferred, field by field |
| [`data/DATA_CHANGES.md`](data/DATA_CHANGES.md) | Changes in the open data (crash reporting, tickets, camera program) and the decisions they drove |
| [`final-report/FIGURES.md`](final-report/FIGURES.md) | What the data can and can't answer; ranked report and poster figures |
| [`REPRODUCE.md`](REPRODUCE.md) | Download command, notebook run order and runtimes |
| [`experiments/README.md`](experiments/README.md) | One line per analysis notebook |
| [`CURRENT_STATUS.md`](CURRENT_STATUS.md) | Work in progress and open decisions |

## Setup
**To reproduce every result from a fresh clone (one download command, then the notebooks in order), follow [`REPRODUCE.md`](REPRODUCE.md).**

The team uses [uv](https://docs.astral.sh/uv/) on both macOS and Windows.
```bash
uv sync              # create or update .venv from uv.lock
uv run pytest        # run the tests
uv run jupyter lab   # notebooks: select the .venv kernel
```
To add a package, run `uv add <pkg>`. Dev tools go in the dev group: `uv add --dev <pkg>`.

Optional: copy `.env.example` to `.env` and add your own free Socrata app token from the
[NYC Open Data portal](https://data.cityofnewyork.us/profile/app_tokens). The API works without one, but larger or repeated pulls are throttled harder unauthenticated.

## Data sources (NYC Open Data)
| Dataset | ID |
|---|---|
| [Motor Vehicle Collisions – Crashes](https://data.cityofnewyork.us/Public-Safety/Motor-Vehicle-Collisions-Crashes/h9gi-nx95) | `h9gi-nx95` |
| [Motor Vehicle Collisions – Person](https://data.cityofnewyork.us/Public-Safety/Motor-Vehicle-Collisions-Person/f55k-p6yu) | `f55k-p6yu` |
| [Motor Vehicle Collisions – Vehicles](https://data.cityofnewyork.us/Public-Safety/Motor-Vehicle-Collisions-Vehicles/bm4k-52h4) | `bm4k-52h4` |
| [LION street network](https://www.nyc.gov/content/planning/pages/resources/datasets/lion): sites from release **26c**; road features year-matched (16d–25d, via `data.download.download_lion`) | `2v4z-66xt` |
| [Automated Traffic Volume Counts](https://data.cityofnewyork.us/Transportation/Automated-Traffic-Volume-Counts/7ym2-wayt) | `7ym2-wayt` |
| DOT Vision Zero View layers: street improvement projects, leading pedestrian intervals, speed humps, turn calming, enhanced and raised crossings (co-treatment check) | see `data.download.VISION_ZERO_DATASETS` |
| [Facilities Database](https://data.cityofnewyork.us/d/ji82-xba5) (DCP): K-12 schools, for school-zone eligibility | `ji82-xba5` |
| [MapPLUTO](https://data.cityofnewyork.us/City-Government/Primary-Land-Use-Tax-Lot-Output-Map-MapPLUTO-/f888-ni5f) | `f888-ni5f` |
| [DOF Parking Violation Codes](https://data.cityofnewyork.us/Transportation/DOF-Parking-Violation-Codes/ncbg-6agr) | `ncbg-6agr` |
| Parking Violations Issued (one dataset per fiscal year), e.g. [FY2027](https://data.cityofnewyork.us/City-Government/Parking-Violations-Issued-Fiscal-Year-2027/pvqr-7yc4) | `pvqr-7yc4` |

**From DOT:** `data/camera_data/speed_camera_schedule.csv` is the speed-camera operating schedule (hours, days, months and permitted school zones for each period). Cameras ran 7am–5pm on school-year weekdays until June 2019, 6am–10pm on weekdays until July 2022, and 24/7 since August 1, 2022. Activation dates and effect estimates have to account for when cameras were allowed to issue tickets.

**Crash data start dates:** NYPD moved crash reports to an electronic system (FORMS) in March 2016, so person-level data starts in April 2016 and our crash data starts on January 1, 2017. The injury coding changed in 2019, so KSI-based features use only 2019 onward, and the camera effect is measured on injury crashes, whose definition didn't change. See [`data/DATA_CHANGES.md`](data/DATA_CHANGES.md) for this and other changes in the open data.

## KSI crash model: shared assumptions
Every KSI model uses the defaults in `preprocessing/config.py` and `validation/validate.py`:
- **Sites:** LION intersections, plus one mid-block site per street segment for crashes more than 100 ft from an intersection.
- **Outcome:** a KSI proxy, using only years under the post-2019 injury coding. Features cover the 3 years before each prediction year.
- **Test:** a pooled holdout. The model trains on prediction year 2022 and is scored on each site's total KSI for 2023–25.
- **Features:** the standard sets in `preprocessing.panel.FEATURE_SETS`. Road features come from the last LION release before each prediction year (`RoadwayConfig.release_by_year`, `roadway.load_roadway_features_by_year`).
- **Cameras:** `data/camera_data/camera_activation_dates.csv`. Cameras label sites but aren't model features.

**Known limitations**
- **LION version:** road features are year-matched, but site locations still come from 26c, and a single release per year can't show changes within that year. Using the 26c snapshot instead overstated protected bike lanes by about a third and pushed their estimated risk from 1.00 up to 1.10.
- **Speed camera locations:** the default is ArcGIS geocodes of each camera's ticket text ("street @ cross street"), so most mid-block cameras land on intersection sites. LION-placed locations (`camera_locations.lion_located_activations`, #45) change the camera-effect verdicts nowhere (#90) and are the primary locations for placement (#94). See [`preprocessing/CAMERAS.md`](preprocessing/CAMERAS.md).

The weekly camera-effect model (`archive/eric/`), the STGCN graph model (`jacob-branch`) and the ticket trends (Yihan's notebook, PR #15) answer different questions and don't follow these defaults.

**Pending:** DOT crash narratives (MV-104).

**Pedestrian exposure:** the MIT "NYC Walks" model ([City Form Lab](https://cityform.mit.edu/projects/nycwalks)) is publicly downloadable: estimated peak-period pedestrian volume on every sidewalk and crosswalk segment, 2018–2019. It is a single modeled snapshot, so it can describe how busy a site is but not changes over time.

## Contributing
Work is tracked in GitHub Issues grouped into epics. Keep PRs to one issue and under about 500 lines. Rules for coding agents and contributors are in [`AGENTS.md`](AGENTS.md), and current work is in [`CURRENT_STATUS.md`](CURRENT_STATUS.md).
