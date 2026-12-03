# Final report figures

All files are in `final-report/figures/`, numbered in the order the report tells the semester's story. [`figures.ipynb`](figures.ipynb) assembles them. Run the notebooks it lists in its header first.

**Rules:**
- **A figure earns its place** only if it changes what a reader believes about the design or the answer. If a sentence can say it, use the sentence.
- **Charts carry no issue numbers or method shorthand** (θ, "g − 2", "placebo gate"). Each row below links the notebook that makes the chart; issues are background reading.

## Main text

| File | What it shows / the decision it supports | Built in | Background |
|---|---|---|---|
| `f01_pipeline.png` (+ `.svg`) | Five analyses built on one site × year table and one camera table. The dashed first design failed its checks and led to the comparison with sites that got cameras later | [`figures.ipynb`](figures.ipynb) | #79, #80, #87 |
| `f02_cameras_over_time.png` | Speed cameras grew about fivefold; red light cameras only expanded in 2026. Why we study speed cameras | [`eda.ipynb`](eda.ipynb) | |
| `f03_rollout_timeline.png` | Most cameras switched on in 2019–21, alongside schedule changes, the 2019 KSI coding change, COVID and the 2024 NYPD location change. Why the design is staggered and which years are tricky | [`figures.ipynb`](figures.ipynb) | #23; [`DATA_CHANGES.md`](../data/DATA_CHANGES.md) |
| `f04_risk_factors.png` | Future KSI follows past crash *volume* and intersections, not past KSI. This is why crash volume drives the risk model | [`ksi_model.ipynb`](../midterm-report/ksi_model.ipynb) | #52 |
| `f05_everything_tried.png` | Feature selection: crash history does most of the work; what was kept and what was dropped; capture far above random | [`ksi_model.ipynb`](../midterm-report/ksi_model.ipynb) | #52 |
| `f06_before_after.png` | Left: the 100 worst sites with no camera saw 65% fewer KSI anyway. Right: at first-camera sites, a naive −24% in injury crashes shrinks to −6% after correcting for the citywide trend, using sites that got cameras later, and excluding sites with other safety projects | [`figures.ipynb`](figures.ipynb), from [`ksi_model.ipynb`](../midterm-report/ksi_model.ipynb) and [`did_robustness.ipynb`](../experiments/did_robustness.ipynb) | #98 |
| `f07_design_map.png` | A first camera is compared with sites DOT chose for cameras later, observed before their own cameras arrived | [`figures.ipynb`](figures.ipynb) | #87 |
| `f08_did_vs_literature.png` | **The camera effect.** Injury crashes: no detectable change. Severe crashes (KSI): a modest decrease (about 33%) in line with published studies, with a very wide interval. The text adds that the injury estimate fails its pre-camera check, and that the version excluding sites with other safety projects passes it | [`figures.ipynb`](figures.ipynb), from [`did_robustness.ipynb`](../experiments/did_robustness.ipynb) | #87, #90, #98. Published: NYC DOT 2024; Sutton & Tilahun 2022; Gao et al. 2025; Wilson et al. 2010 |
| `f09_ticket_dropoff.png` | Tickets per enforced hour fall 34% over the median camera's first year | [`ticket_dropoff.ipynb`](../experiments/ticket_dropoff.ipynb) | #58 (Yihan) |
| `f10_ticket_spillover.png` | When a new camera switches on within ¼ mi, a running camera's tickets fall 4.2% (−7.6% to −0.7%, 644 events), with nothing at placebo dates. The drop is largest within 1,000 ft and fades by ¼ mi, which is the evidence for the comparison buffer | [`neighbor_ticket_event_study.ipynb`](../experiments/neighbor_ticket_event_study.ipynb) | #64, #67 (Eric) |
| `f11_approach_effect.png` | Crashes on the approach a camera enforces fell no more than on the other approaches at the same site | [`approach_effect.ipynb`](../experiments/approach_effect.ipynb) | #99 |
| `f12_camera_coverage.png` | Current cameras sit at sites holding 5% of predicted KSI; the same number of highest-risk school-zone sites hold 24% | [`placement.ipynb`](../experiments/placement.ipynb) | #94, #97 |
| `coverage_map.html` | Interactive: the 500 highest-risk school-zone sites with no camera within ¼ mi, with today's cameras, on a street basemap. A single file that opens in any web browser (needs an internet connection for the map tiles); share it as a file or a link | [`figures.ipynb`](figures.ipynb), from [`placement.ipynb`](../experiments/placement.ipynb) | #94, #97 |

**Said in a sentence instead of a chart** (the charts are in the appendix):
- **Who and where:** pedestrians and cyclists are half of KSI crashes but 12% of all crashes; one KSI crash in five is mid-block, which is why mid-block sites are included.
- **Capture:** the model's top 1,000 sites hold 25× the KSI of random sites (`a3`).
- **Calibration:** rankings are reliable; counts drift as crash recording falls, which is why the placement model is fit on 2022–25 (`a4`, `a5`).
- **The 2019 KSI coding change:** KSI jumped in 2019 while injury crashes held steady, which is why injury crashes became the effect outcome (`a5`).
- **Road data:** road features are year-matched; the 2026 snapshot made protected bike lanes look riskier (`a6`).

## Appendix

| File | What it shows | Built in | Background |
|---|---|---|---|
| `a1_camera_effect.png` | The camera effect by site type, with the pre-camera check (2 years before) | [`did_first_camera.ipynb`](../experiments/did_first_camera.ipynb) | #87 |
| `a2_robustness.png` | Every robustness version: other safety projects, LION camera locations, 300 ft catchments | [`did_robustness.ipynb`](../experiments/did_robustness.ipynb) | #90 |
| `a3_capture_vs_random.png` | Risk model capture curve vs. past crash volume, road design alone and random | [`ksi_model.ipynb`](../midterm-report/ksi_model.ipynb) | #52 |
| `a4_calibration.png` | Predicted vs. observed KSI by risk band | [`ksi_model.ipynb`](../midterm-report/ksi_model.ipynb) | #52 |
| `a5_crashes_vs_ksi.png` | Recorded crashes fell by more than half while KSI and injury crashes didn't; the 2019 KSI coding change | [`ksi_model.ipynb`](../midterm-report/ksi_model.ipynb) | #52, #54, #79 |
| `a6_lion_year_matched.png` | Year-matched vs. 2026 road data for bike lanes | [`ksi_model.ipynb`](../midterm-report/ksi_model.ipynb) | #49 |
| `a7_ticket_event_study.png` | Weekly ticket change at a running camera around a neighbor's switch-on, with the placebo | [`neighbor_ticket_event_study.ipynb`](../experiments/neighbor_ticket_event_study.ipynb) | #64 (Eric) |

**Not in the report:**
- the year-by-year crash profile around activation (`experiments/outputs/did_first_camera/event_profile.png`), which `f06` and `a1` cover;
- the KSI vs. injury trend at sites with no camera, which `a5` covers.

## What the data can answer, and what it can't

| Question | Answer | What we found |
|---|---|---|
| Does a camera change crashes **at one site**? | **No** | About 0.07 KSI and about 1 injury crash per camera site per year; a single site's before/after is noise |
| Do first speed cameras reduce **injury crashes**? | **Not detectably** | The comparison's pre-camera check fails. In the subset that passes (no other Vision Zero project nearby), 0.94 (0.76–1.15): reductions above about 24% are ruled out. Published 12–14% reductions sit inside that interval |
| …**KSI** specifically? | **A modest decrease, imprecise** | About 0.6–0.7 in every version, in line with published studies, but the interval is very wide (main: 0.43–0.98) |
| Do before–after numbers overstate the effect? | **Yes** | A naive −24% mostly also happened at sites with no camera; cameras go where crashes just spiked; 44% of sites got another safety project at the same time |
| Do cameras change behavior? | **Yes, for ticketed speeding** | Tickets fall 34% at the median camera in its first year, and about 4% at running cameras within ¼ mi of a new one |
| Does the enforced direction matter? | **Not detectably** | No extra benefit on the enforced approach |
| Where is risk relative to current cameras? | **Yes** | 5% of predicted KSI at camera sites vs. 24% possible within school zones |
