# experiments/

One question per notebook. Each imports layer code and saves charts and tables to `outputs/` (git-ignored). Run order, inputs and runtimes are in [`REPRODUCE.md`](../REPRODUCE.md); the methods are in [`METHODS.md`](../METHODS.md).

**Camera effect, behavior and placement (final report)**
- `did_first_camera.ipynb`: do first speed cameras reduce injury and KSI crashes, compared with sites that got cameras later?
- `did_robustness.ipynb`: does that survive other safety projects, LION camera locations, 300 ft catchments and neighbor grouping? How does the naive before–after become the estimate?
- `approach_effect.ipynb`: did crashes fall more on the approach a camera enforces than on the other approaches at the same site?
- `ticket_dropoff.ipynb`: how much do a speed camera's tickets fall over its first year?
- `neighbor_ticket_event_study.ipynb`: does a new camera change tickets at cameras already running nearby?
- `placement.ipynb`: where are cameras, compared with where KSI risk is, within school zones?

**KSI risk model and exposure**
- `ksi_crash_history_predictors.ipynb`: which past crashes predict future KSI crashes?
- `ksi_crash_types_and_road_design.ipynb`: do crash types and road features improve the model? (draft)
- `pedestrian_exposure.ipynb`: does NYC Walks foot traffic help? Yes, kept.
- `traffic_exposure.ipynb`: do DOT traffic counts help? No, they cover too few sites.

**Design history: the first design we tried (Empirical Bayes), in `design_history/`**
- `design_history/eb_design.py`: code only these notebooks use (EB expected counts, the SPF's road features and checks).
- `design_history/eb_group_sizing.ipynb`: sizes of the comparison pool, cohorts and site types.
- `design_history/eb_spf.ipynb`: the safety performance function and its checks.
- `design_history/eb_expected.ipynb`: expected KSI and the camera effect; fails its pre-camera check.
- `design_history/eb_injury.ipynb`: the same for injury crashes; the trend check fails.
