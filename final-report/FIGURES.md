# Final report figures

Built by `final-report/figures.ipynb` into `final-report/figures/`. Run the notebooks it lists in its header first. Files are numbered in the order the report tells the semester's story.

**Rules:**
- **A figure earns its place** only if it changes what a reader believes about the design or the answer. If a sentence can say it, use the sentence.
- **Charts carry no issue numbers or method shorthand** (θ, "g − 2", "placebo gate"). Provenance lives in the last column below and in the notebooks.

## Main text

| File | Story beat | What it shows / the decision it supports | Provenance |
|---|---|---|---|
| `f01_pipeline.png` (+ `.svg`) | How it fits together | Five analyses built on one site × year table and one camera table. The dashed first design failed its checks and led to the comparison with sites that got cameras later | README diagram; #79, #80, #87 |
| `f02_cameras_over_time.png` | The program | Speed cameras grew about fivefold; red light cameras only expanded in 2026. Why we study speed cameras | `eda.ipynb`; DOT, Nov 2026 |
| `f03_rollout_timeline.png` | The program | Most cameras switched on in 2019–21, alongside schedule changes, the 2019 KSI coding change, COVID and the 2024 NYPD location change. Why the design is staggered and which years are tricky | #23, `data/DATA_CHANGES.md` |
| `f04_risk_factors.png` | Midterm: where risk is | Future KSI follows past crash *volume* and intersections, not past KSI. This is why crash volume, not KSI history, drives the risk model | Midterm (#52) |
| `f05_everything_tried.png` | Midterm: where risk is | Feature selection: crash history does most of the work; what was kept and what was dropped; capture far above random | Midterm (#52) |
| `f06_before_after.png` | Why naive before–after misleads | Left: the 100 worst sites with no camera saw 65% fewer KSI anyway (midterm). Right: at first-camera sites, a naive −24% in injury crashes shrinks to −6% after correcting for the citywide trend, using sites that got cameras later, and excluding sites with other safety projects | Midterm (#52); #98 bridge |
| `f07_design_map.png` | The comparison design (DiD) | A first camera is compared with sites DOT chose for cameras later, observed before their own cameras arrived | #87 |
| `f08_did_vs_literature.png` | **The camera effect** | Injury crashes: no detectable change. Severe crashes (KSI): a modest decrease (about 33%) in line with published studies, with a very wide interval. The text adds that the injury estimate fails its pre-camera check, and that the version excluding sites with other safety projects passes it | #87, #90, #98; NYC DOT 2024; Sutton & Tilahun 2022; Gao et al. 2025; Wilson et al. 2010 |
| `f09_ticket_dropoff.png` | Behavior | Tickets per enforced hour fall 34% over the median camera's first year | #58 (Yihan) |
| `f10_ticket_spillover.png` | Behavior nearby | When a new camera switches on within ¼ mi, a running camera's tickets fall 4.2% (−7.6% to −0.7%, 644 events), with nothing at placebo dates. The drop is largest within 1,000 ft and fades by ¼ mi, which is the evidence for the comparison buffer | #64, #67 (Eric) |
| `f11_approach_effect.png` | DOT's direction question | Crashes on the approach a camera enforces fell no more than on the other approaches at the same site | #99 |
| `f12_camera_coverage.png` | Where cameras should go | Current cameras sit at sites holding 5% of predicted KSI; the same number of highest-risk school-zone sites hold 24% | #94, #97 |
| `coverage_map.html` | Where cameras should go | Interactive: the 500 highest-risk school-zone sites with no camera within ¼ mi, with today's cameras. Opens in any browser | #94, #97 |

**Said in a sentence instead of a chart** (the charts are in the appendix):
- **Who and where:** pedestrians and cyclists are half of KSI crashes but 12% of all crashes; one KSI crash in five is mid-block, which is why mid-block sites are included.
- **Capture:** the model's top 1,000 sites hold 25× the KSI of random sites (`a4`).
- **Calibration:** rankings are reliable; counts drift as crash recording falls, which is why the placement model is fit on 2022–25 (`a5`, `a6`).
- **Road data:** road features are year-matched; the 2026 snapshot made protected bike lanes look riskier (`a7`).

## Appendix

| File | What it shows | Provenance |
|---|---|---|
| `a1_camera_effect.png` | The camera effect by site type, with the pre-camera check (2 years before) | #87 |
| `a2_ksi_vs_injury.png` | KSI jumped 18% in 2019 while injury crashes held steady: a coding change. Why injury crashes became the effect outcome | #79, #80 |
| `a3_robustness.png` | Every robustness version: other safety projects, LION camera locations, 300 ft catchments | #90 |
| `a4_capture_vs_random.png` | Risk model capture curve vs. past crash volume, road design alone and random | Midterm (#52) |
| `a5_calibration.png` | Predicted vs. observed KSI by risk band | Midterm (#52) |
| `a6_crashes_vs_ksi.png` | Recorded crashes fell by more than half; KSI crashes didn't | Midterm (#52), #54 |
| `a7_lion_year_matched.png` | Year-matched vs. 2026 road data for bike lanes | Midterm, #49 |
| `a8_ticket_event_study.png` | Weekly ticket change at a running camera around a neighbor's switch-on, with the placebo | #64 (Eric) |

**Not in the report:** the year-by-year crash profile around activation (`experiments/outputs/did_first_camera/event_profile.png`). `f06` and `a1` cover it.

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
