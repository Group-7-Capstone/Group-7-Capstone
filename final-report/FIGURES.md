# Report and poster figures: what earns a place

Built by `final-report/figures.ipynb` into `final-report/figures/`. Run the experiment notebooks it reads first (see its header).

## What the data can answer, and what it can't

The figures should only support claims the data can carry. Updated Dec 2 with the results of #79, #80, #87 and #90.

| Question | Can the data answer it? | What we found |
|---|---|---|
| Does a camera change crashes **at one site**? | **No** | About 0.07 KSI and about 1 injury crash per camera site per year. A single site's before/after is noise. |
| Do first speed cameras reduce **injury crashes**? | **Not detectably** | The staggered comparison's pre-trend check fails (#87). In the subset that passes it (no other Vision Zero project nearby, #90), θ = 0.94 (0.76–1.15): reductions above about 24% are ruled out. The published 12–14% reductions (Gao et al. 2025; NYC DOT 2024; Chicago, UIC 2022) are inside that interval (#98). |
| …**KSI** specifically? | **Suggestive only** | θ ≈ 0.6–0.7 in every version, but about ±47% in the main analysis. Not used for siting. |
| Do before–after numbers at camera sites overstate the effect? | **Yes** | A naive before–after shows −24%, most of which also happened at sites with no camera (#98). Cameras also go where crashes just spiked, and 44% of first-camera sites got another Vision Zero project at the same time. |
| Does camera or crash geocoding drive the results? | **No** | LION locations and 300 ft catchments change no verdict (#90). |
| Does the approach a camera enforces matter? | **Not detectably** | Comparing approaches at the same site, both placebo gates pass; the enforced approach changed 1.09× (0.80–1.40) against the opposite direction and 0.99× (0.72–1.31) against cross streets (#99). |
| Do cameras change driver behavior? | **Yes, for ticketed speeding** | Tickets per enforced hour fall 34% over the median camera's first year; 81% of cameras decline (#58) |
| Where is risk relative to current cameras? | **Yes** | Camera sites hold 5% of predicted 2026 KSI; the same number of highest-risk school-zone sites hold 24% (26% counting every site). 155 of the top 1,000 sites are in school zones with no camera within ¼ mi (#97). |
| What does **adding a camera next to one already running** do? | **Out of scope** | Needs the exposed-pool trend fixed. |

## Shortlist

"Poster" means it also fits the poster.

### Design: make the setup obvious

| # | Figure | File | Shows |
|---|---|---|---|
| D1 | Map of one neighborhood: a first camera, its future-camera comparison sites, cameras already running, ¼-mi ring | `d1_design_map.png` | The comparison design in one picture. **Poster.** |
| D2 | Rollout timeline with data and program events | `d2_rollout_timeline.png` | Why the design is staggered and which years are tricky. **Poster.** |
| D4 | KSI vs. injury crashes per site-year, 2017–25 | `d4_ksi_vs_injury.png` | Why injury crashes are the effect outcome |

D3 (one EB site explained) is dropped: EB is no longer the main design. The equivalent intuition is in R1b.

### Results

| # | Figure | File | Shows |
|---|---|---|---|
| R1 | Camera effect with the placebo gate (injury and KSI) | `r1_camera_effect.png` | The main answer and its credibility check together. **Poster.** |
| R1b | Year-by-year profile around activation | `r1b_event_profile.png` | The crash spike before cameras arrive, then flat. **Poster** if space allows. |
| R1c | Bridge from naive before–after to the estimate | `r1c_bridge.png` | How −24% becomes −6%, one correction at a time; connects DOT's before–after numbers to ours (#98). **Poster.** |
| R3 | Enforced approach vs. other approaches at the same site | `r3_approach_effect.png` | DOT's direction question: no extra benefit on the enforced approach (#99) |
| R4 | First-year ticket drop-off | `r4_ticket_dropoff.png` | Behavior changes even where crashes don't show it (#58). **Poster** if space allows |
| R2 | Placement coverage, school-zone sites against all sites | `r2_camera_coverage.png` | Where cameras are relative to risk, against the benchmark DOT could reach (#97). **Poster.** |

Equity is out of scope (`CURRENT_STATUS.md`).

### Appendix only

| # | Figure | File or source | Why it's not in the main text |
|---|---|---|---|
| A1 | Robustness: co-treatment, LION locations, catchments | `a_robustness.png` | Supports R1; the main text states the conclusion. The #98 gap checks (neighbor grouping, comparison-site spike) are in `experiments/outputs/did_robustness/gap_checks.csv` |
| A2 | Where NYPD places crashes ("on X at Y" vs. address) | Numbers in `data/DATA_CHANGES.md` | Explains a limitation, not a result |
| A3 | SPF checks: held-out calibration and CURE | `experiments/outputs/eb_spf/` | Method quality for the EB designs |
| A4 | The KSI EB analysis: θ = 1.42 with the matching placebo (#79) | `experiments/outputs/eb_expected/` | Shows why the outcome and design changed |

**Rule for adding a figure:** it has to change what a reader believes about the design or the answer. If a sentence can say it, use the sentence.
