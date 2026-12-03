# Reproducing the results

Everything runs from a fresh clone with public data. Commands work the same on macOS and Windows.

## 1. Setup (5 minutes)
```bash
uv sync           # create .venv from uv.lock
uv run pytest     # all tests should pass
```
Optional: copy `.env.example` to `.env` and add a free [Socrata app token](https://data.cityofnewyork.us/profile/app_tokens). Pulls work without one but are throttled harder.

## 2. Download the raw data (one command, about 5 hours the first time)
```bash
uv run python -m data.download
```
It pulls, in order, and skips anything already downloaded:

| Step | What | Size on disk |
|---|---|---|
| 1 | NYPD crashes, vehicles and persons, 2017 on (`h9gi-nx95`, `bm4k-52h4`, `f55k-p6yu`) | 305 MB |
| 2 | Camera tickets (violation codes 7 and 36), fiscal years 2017–27, one dataset per year | 680 MB |
| 3 | DCP LION 26c, which defines sites | 170 MB |
| 4 | DCP LION 16d–25d, for year-matched road features | 1.6 GB |
| 5 | MIT NYC Walks pedestrian network | 430 MB |
| 6 | DOT traffic counts (`7ym2-wayt`) | 4 MB |
| 7 | DOT Vision Zero View layers (seven datasets) | 2 MB |
| 8 | K-12 schools, DCP Facilities Database (`ji82-xba5`) | under 1 MB |

About **3.1 GB** in all, into `data/raw/`, `data/lion/` and `data/nycwalks/` (all git-ignored). Camera tickets take most of the time: on our last pull, fiscal years 2018–27 took about 4 hours (timestamps in the provenance log below). An interrupted run starts again at the first dataset it hadn't finished. Every pull is logged with its dataset ID, query and time in the `_provenance` table of `data/raw/nyc_open_data.duckdb`. Dataset IDs and queries are named constants in [`data/download.py`](data/download.py).

The camera files in `data/camera_data/` are committed, because the geocodes behind them can't be re-downloaded. To rebuild the two that come from tickets (optional, after step 2):
```bash
uv run python -m preprocessing.cameras             # camera_activation_dates.csv
uv run python -m preprocessing.camera_directions   # camera_directions.csv
```

## 3. Run the notebooks
Run them in this order, either in Jupyter (`uv run jupyter lab`, `.venv` kernel) or headless from the repo root:
```bash
uv run jupyter nbconvert --to notebook --execute --inplace experiments/did_first_camera.ipynb
```
Charts and tables go to each folder's `outputs/` (git-ignored); `final-report/figures/` is committed.

**Cached tables.** The two site-year tables take a while to build, so the first notebook to need one builds it and saves a copy in `data/processed/`. Later notebooks reuse it. The copy is rebuilt automatically whenever the raw data, the settings or the code in `data/` or `preprocessing/` changes, so it never goes stale.
- **Risk panel** (`load_panel`): first build about 1.3 min.
- **Camera-effect panel** (`load_eb_panel`): first build about 3 min.

Runtimes below were measured on a Windows laptop with both tables already cached.

### Main results (the final report)
| # | Notebook | Answers | Needs | Runtime |
|---|---|---|---|---|
| 1 | `experiments/did_first_camera.ipynb` | Camera effect, staggered comparison (#87) | Camera-effect panel | under 1 min |
| 2 | `experiments/did_robustness.ipynb` | Robustness: Vision Zero co-treatment, LION camera locations, catchments (#90) | Camera-effect panel; Vision Zero (downloads if missing) | about 7 min |
| 2b | `experiments/approach_effect.ipynb` | Does the camera's direction matter? Enforced vs. other approaches (#99) | Camera-effect panel; builds and caches crash counts by approach on first run | about 5 min |
| 2c | `experiments/ticket_dropoff.ipynb` | First-year drop-off in speed-camera tickets (#58) | Ticket tables; builds and caches weekly counts on first run | about 10 min first, under 1 min after |
| 3 | `experiments/placement.ipynb` | Where cameras sit relative to KSI risk, and school-zone eligibility (#90, #97) | Risk panel; schools (downloads if missing) | about 4 min |
| 4 | `final-report/figures.ipynb` | Report and poster figures | **Notebooks 1–3 first** (it copies their charts) | under 1 min |
| 5 | `final-report/eda.ipynb` | Camera rollout and ticket EDA | Camera files only | under 1 min |

### The Empirical Bayes analyses (why the design changed)
| # | Notebook | Answers | Needs | Runtime |
|---|---|---|---|---|
| 6 | `experiments/eb_group_sizing.ipynb` | Group sizes and site types, counts only (#72) | Raw data | about 1.5 min |
| 7 | `experiments/eb_spf.ipynb` | The safety performance function (#75) | Camera-effect panel | about 13 min |
| 8 | `experiments/eb_expected.ipynb` | KSI expected counts and effect; failed placebo (#77, #79) | Camera-effect panel | about 3 min |
| 9 | `experiments/eb_injury.ipynb` | Injury effect; failed trend check (#80) | Camera-effect panel | about 4 min |

### KSI risk model and earlier experiments
| # | Notebook | Answers | Needs | Runtime |
|---|---|---|---|---|
| 10 | `midterm-report/ksi_model.ipynb` | The standard KSI risk model | Risk panel | about 9 min |
| 11 | `experiments/ksi_crash_history_predictors.ipynb` | Which past crashes predict KSI | Risk panel | about 3 min |
| 12 | `experiments/ksi_road_design_predictors.ipynb` | Road design beyond crash history | Risk panel | **Doesn't run on current code (since #49).** Kept for its Nov write-up; superseded by `midterm-report/ksi_model.ipynb`, which uses year-matched road features |
| 13 | `experiments/ksi_crash_types_and_road_design.ipynb` | Crash types and road features (draft) | Risk panel | about 3 min |
| 14 | `experiments/pedestrian_exposure.ipynb` | NYC Walks foot traffic (#33) | Risk panel | about 6 min |
| 15 | `experiments/traffic_exposure.ipynb` | DOT traffic counts (#35) | Risk panel | about 10 min |
| 16 | `experiments/neighbor_ticket_event_study.ipynb` | Does a new camera change tickets at cameras nearby (#64) | Camera tickets | about 14 min |

Notebooks within a table don't depend on each other, except `figures.ipynb`. Running all of them takes about 85 minutes, including the two first builds. `neighbor_ticket_event_study` was timed while another job ran, so its runtime may be a little high.

## Troubleshooting
- **`... not found; run data.download...`:** a raw file is missing. Rerun step 2.
- **A rebuild you didn't expect:** the cache key includes every file under `data/raw`, `data/lion`, `data/nycwalks` and `data/camera_data`, and the code in `data/` and `preprocessing/`. Editing any of these rebuilds on the next load. Old copies in `data/processed/` can be deleted safely.
