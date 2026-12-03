# Automated Traffic Enforcement in NYC

A Columbia Data Science Institute capstone with **NYC DOT Town+Gown**, under **Vision Zero**. Team: Claire Gallagher, Eric Yi, Yihan Hu, Fei Xue, Jacob Boyar.

## The question
NYC runs about 2,000 school-zone **speed cameras**. State law limits them to school speed zones, so every placement matters. DOT asked three things: what makes a camera effective, where future cameras should go, and which direction they should face. We studied speed cameras rather than red light cameras because about 3,000 speed cameras switched on between 2017 and 2024, enough to compare before and after; only a few dozen red light cameras did.

Everything uses **public data**. Camera locations, activation dates and directions are rebuilt from ticket records, because no public camera dataset exists.

## What we found
| Question | Answer |
|---|---|
| Do first speed cameras reduce **injury crashes** at their site? | **Not detectably.** The cleanest estimate is 0.94 (95% interval 0.76–1.15): reductions larger than about 24% are ruled out, but the 12–14% reductions in published studies can't be confirmed or ruled out. |
| …**serious and fatal (KSI)** crashes? | A modest decrease (about 33%), consistent with published studies, but the interval is too wide to rely on (2%–57% fewer). |
| Do simple before–after numbers overstate the effect? | **Yes.** A naive before–after shows −24%. Most of that drop also happened at sites with no camera; the rest is a crash spike before cameras arrive that fades on its own, often at sites that got other safety projects at the same time. |
| Does the direction a camera enforces matter? | **Not detectably.** Crashes on the enforced approach fell no more than on the other approaches at the same site. |
| Do cameras change driver behavior? | **Yes, for ticketed speeding.** Tickets per enforced hour fall 34% over a camera's first year, and about 4% at cameras already running within ¼ mile of a new one. |
| Are cameras where the risk is? | Current cameras sit at sites holding 5% of predicted KSI; the same number of highest-risk sites inside school zones hold 24%. 155 of the 1,000 highest-risk sites are in school zones with no camera within ¼ mile ([interactive map](https://group-7-capstone.github.io/Group-7-Capstone/final-report/figures/coverage_map.html)). |

## Documents
| Document | What it covers |
|---|---|
| [`METHODS.md`](METHODS.md) | How every analysis works, step by step, in plain language |
| [`final-report/VALIDITY.md`](final-report/VALIDITY.md) | Every caveat, what was tested, and what public data can't answer |
| [`final-report/FIGURES.md`](final-report/FIGURES.md) | The report's figures and the notebook that makes each one |
| [`preprocessing/CAMERAS.md`](preprocessing/CAMERAS.md) | How camera dates, locations and directions are inferred from tickets |
| [`data/DATA_CHANGES.md`](data/DATA_CHANGES.md) | Changes in the open data and the decisions they drove |
| [`REPRODUCE.md`](REPRODUCE.md) | Download the data and rerun every notebook, with runtimes |
| [`PROVENANCE.md`](PROVENANCE.md) | Where each analysis was planned and reviewed (GitHub issues) |

## Code layout
Each layer reads only from the one before it.

| Folder | Role |
|---|---|
| `data/` | Download raw public data and read it back (`python -m data.download`) |
| `preprocessing/` | Cleaning, sites, camera reconstruction, the site × year table and every derived feature |
| `model/` | Count models and the comparison estimates |
| `validation/` | Metrics for the risk model |
| `viz/` | Shared chart style |
| `experiments/` | One analysis per notebook; `design_history/` keeps the first design we tried |
| `final-report/`, `midterm-report/` | Report figures and notebooks |
| `tests/` | `pytest` tests |
| `archive/` | Early exploration and the project's decision record |

## Setup
```bash
uv sync                          # install from uv.lock
uv run python -m data.download   # pull all public data (about 5 hours, 3.1 GB, the first time)
uv run pytest                    # run the tests
```
Then run the notebooks in the order in [`REPRODUCE.md`](REPRODUCE.md). An optional free [NYC Open Data app token](https://data.cityofnewyork.us/profile/app_tokens) in `.env` makes downloads faster.

## Data sources
| Data | Source |
|---|---|
| Crashes, people and vehicles | NYPD Motor Vehicle Collisions (`h9gi-nx95`, `f55k-p6yu`, `bm4k-52h4`), 2017 on |
| Camera tickets | NYC DOF Parking Violations Issued, one dataset per fiscal year, violation codes 7 (red light) and 36 (speed) |
| Speed-camera schedule | DOT, in `data/camera_data/speed_camera_schedule.csv` |
| Street network | DCP LION, one release per year |
| Foot traffic | MIT City Form Lab, [NYC Walks](https://cityform.mit.edu/projects/nycwalks) |
| Other safety projects | DOT Vision Zero View layers |
| Schools | DCP Facilities Database (`ji82-xba5`), K-12 schools |

Rules for contributors and coding agents are in [`AGENTS.md`](AGENTS.md).
