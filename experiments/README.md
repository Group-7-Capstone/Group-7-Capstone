# experiments/

One question per notebook. Each imports layer code and saves charts and tables to `outputs/` (git-ignored). Run order and the headless command are in [`REPRODUCE.md`](../REPRODUCE.md). Runtimes assume the site-year tables are already cached; the first notebook to need one builds it (about 1.3 min for the risk panel, about 3 min for the camera-effect panel).

**Camera effect and placement (final report)**

| Notebook | Question | Needs | Runtime |
|---|---|---|---|
| `did_first_camera.ipynb` | Do first speed cameras reduce injury crashes? Staggered comparison with future camera sites (#87) | Camera-effect panel | under 1 min |
| `did_robustness.ipynb` | Does the result survive Vision Zero co-treatment, LION camera locations, catchments, neighbor grouping and the comparison-site spike? How does naive before–after become the estimate? (#90, #98) | Camera-effect panel, Vision Zero | about 7 min |
| `approach_effect.ipynb` | Does the approach a camera enforces change more than the other approaches at the same site? (#99) | Camera-effect panel; approach counts (cached) | about 5 min |
| `ticket_dropoff.ipynb` | How much do a speed camera's tickets fall over its first year? Reproduces Yihan's #58 analysis (#58) | Ticket tables; caches weekly counts on first run | about 10 min first, under 1 min after |
| `placement.ipynb` | Where are cameras, compared with where KSI risk is, counting only school-zone sites? (#90, #97) | Risk panel, schools | about 4 min |
| `eb_group_sizing.ipynb` | How big are the comparison pool, cohorts and site types? Counts only (#72) | Raw data | about 1.5 min |
| `eb_spf.ipynb` | The EB safety performance function and its checks (#75) | Camera-effect panel | about 13 min |
| `eb_expected.ipynb` | EB expected KSI and camera effect at first-camera sites (#77, #79) | Camera-effect panel | about 3 min |
| `eb_injury.ipynb` | EB camera effect on injury crashes (#80) | Camera-effect panel | about 4 min |

**KSI risk model and exposure**

| Notebook | Question | Needs | Runtime |
|---|---|---|---|
| `ksi_crash_history_predictors.ipynb` | Which past crashes predict future KSI crashes? | Risk panel | about 3 min |
| `ksi_road_design_predictors.ipynb` (+ `.md` write-up) | Does road design predict KSI beyond crash history? Also camera directions and locations | Risk panel | Doesn't run on current code (since #49). Kept for its write-up; superseded by `midterm-report/ksi_model.ipynb` |
| `ksi_crash_types_and_road_design.ipynb` | Do crash types and road features improve the KSI model? (draft) | Risk panel | about 3 min |
| `pedestrian_exposure.ipynb` | Does NYC Walks foot traffic improve the site-features-only model? (#33: keep it) | Risk panel, NYC Walks | about 6 min |
| `traffic_exposure.ipynb` | Do DOT traffic counts help? (#35: no, too sparse) | Risk panel, traffic counts | about 10 min |
| `neighbor_ticket_event_study.ipynb` | Does a new speed camera change tickets at cameras nearby? (#64) | Camera tickets | about 14 min |
