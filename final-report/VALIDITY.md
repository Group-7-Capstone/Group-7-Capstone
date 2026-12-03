# Threats to validity

Every caveat on the results, sorted by what it does to the answer, with the evidence for each. How each analysis works is in [`METHODS.md`](../METHODS.md). Notebooks are in `experiments/` unless another folder is named.

## Tier 1: tested, doesn't change the answer

| Threat | Check | Result | Notebook |
|---|---|---|---|
| Camera geocodes put cameras at the wrong site | Rebuild camera sites from LION-placed coordinates | 351 treated sites change. Pre-camera check 0.77 (fails, as before); after ÷ expected 0.84 (0.75–0.95); KSI 0.62 | `did_robustness`, LION locations |
| Crash or camera points are off by a block | Count all crashes within 300 ft of each camera instead of its assigned site | Pre-camera check 0.90 (fails, as before); 0.92 (0.86–0.99) | `did_robustness`, catchments |
| Comparison sites include mid-block sites | Intersection-only comparison sites | 0.89 | `did_first_camera` |
| The effect differs by site type | High vs. low foot-traffic intersections | 0.89 vs. 0.87 | `did_first_camera` |
| Grouping cameras as isolated vs. clustered matters | The estimate and its check separately by neighbor status | Isolated (559 sites): check 0.76 fails, 0.87 (0.76–1.00), as in the main analysis. Clustered (94 sites) is too few to tell apart: 0.98 (0.75–1.28) | `did_robustness`, neighbor grouping |
| The ¼ mi buffer is too small (spillover reaches farther) | Ticket changes at running cameras by distance from a new camera | Beyond ¼ mi, spillover is bounded at about 3% (¼–½ mi: −0.4%, −3.2% to +2.5%, 887 events). The effect fades between 1,000 ft and ¼ mi. DOT's own control corridors also use ¼ mi | `neighbor_ticket_event_study` |
| Site-level confounds (spike, other projects, coding, trend) hide an effect on the enforced approach | Enforced vs. other approaches at the same site | Checks pass (1.00, 0.83). Enforced approach 1.09 (0.80–1.40) vs. the opposite direction; 0.99 (0.72–1.31) vs. cross streets | `approach_effect` |
| Placement coverage depends on camera geocodes | Raw vs. LION-placed camera locations | 4.0% vs. 5.1% of predicted KSI at camera sites; same conclusion | `placement` |

## Tier 2: shapes or bounds the answer

| Threat | What it does | Evidence | Notebook |
|---|---|---|---|
| **Citywide decline** | Most of a naive before–after drop happened at sites with no camera too | Naive −24% (0.76); after the citywide trend −8% (0.92, 0.83–1.03) | `did_robustness`, bridge |
| **Cameras go where crashes just spiked** (regression to the mean) | Before–after windows that include the spike credit the camera with its fade; the pre-camera check fails | Camera sites ran 1.26× (1.05–1.48) three years before activation, then held level after. Injury check 0.78 (0.67–0.93) | `did_first_camera` |
| **Other Vision Zero projects at the same time** | Much of the spike sits at sites DOT treated in several ways at once | 44% of first-camera sites had another project within 150 ft during their window. Dropping them, the check passes, 0.85 (0.67–1.06), and the estimate is 0.94 (0.76–1.15) | `did_robustness`, other safety projects |
| **Comparison sites near a running camera** | If a nearby camera already lowered crashes at comparison sites, the main estimate understates any effect | Keeping only comparison sites with no running camera within ¼ mi: 0.79 (0.65–0.97) vs. 0.89 | `did_first_camera` |
| **Comparison sites' own pre-camera spike** | Can pull the estimate down, flattering cameras | Keeping only comparison sites that switch on 6+ years later raises it from 0.85 to 0.93 on the same cohorts; the check passes only because the interval widens | `did_robustness`, comparison spike |
| **2019 KSI coding change** | Makes KSI before–after comparisons spanning 2019 unreliable, so injury crashes became the main outcome | KSI rose 18% in 2019 while injury crashes didn't. The first design's KSI estimate of 1.42 had a matching 1.39× excess before any camera | `midterm-report/ksi_model` (a5); `design_history/eb_expected` |
| **Shrinking comparison pool** | The first design's trend came out biased, which ended that design | It under-predicted injury crashes by about 10% at sites with no camera. With a fixed-composition trend, 1.04 (0.98–1.10) | `design_history/eb_injury` |
| **Power** | Effects the size reported elsewhere can't be confirmed or ruled out | The cleanest interval, 0.76–1.15, contains the published 12–14% reductions (NYC DOT 2024; Sutton & Tilahun 2022; Gao et al. 2025) and rules out reductions above about 24% | `did_robustness`, published estimates |
| **KSI imprecision** | KSI points to a modest decrease consistent with published studies, but the interval is too wide to rely on | 0.58–0.67 in every version; main 0.67 (0.43–0.98) | `did_first_camera`, `did_robustness` |
| **Approach-level power** | A benefit specific to the enforced direction can't be ruled out | Reductions on the enforced approach of up to about 20% fit the data | `approach_effect` |
| **School-zone eligibility** (placement) | Limits which sites could hold a camera | The benchmark drops from 26% to 24%. School zones cover 73% of sites and 81% of predicted KSI. 93.2% of current cameras are within 1,320 ft of a school point (99.5% within 2,000 ft) | `placement` |
| **Risk measured with cameras in place** (placement) | If cameras cut crashes at their own sites, those sites look less risky, lowering the camera sites' share | Not separable with public data; it pushes the 5% down | `placement` |

## Tier 3: can't test with public data

| Limitation | Why it matters | What we did instead |
|---|---|---|
| **DOT's camera install dates and exact locations** | Every before–after comparison depends on them | Inferred from tickets: activation = first sustained ticketing ([`CAMERAS.md`](../preprocessing/CAMERAS.md)). 446 cameras running before June 2016 are left out |
| **Lens orientation** | "Enforced approach" is the ticketed traffic; whether that's the way the lens faces is unconfirmed | Assumed the camera photographs from behind |
| **DOT's list of designated zones under the 750-zone cap** | Defines which eligible sites DOT could actually use | Approximated eligibility as within 1,320 ft of any K-12 school |
| **Traffic volume at every site** | Standard crash models use it as exposure | DOT counts reach only 4.5% of sites. NYC Walks pedestrian volume is used where relevant |
| **Cyclist exposure** | Cyclists are about 16% of KSI | Not in NYC Walks. Bike counters didn't help; Citi Bike wasn't tested (uneven coverage) |
| **Per-approach speeds** | Where a camera's direction would show up | DOT holds speed data; the law already directs it to weigh speed data (VTL §1180-b) |
| **Compliance vs. diversion** | Fewer tickets can mean slower driving or drivers avoiding the street | Tickets aren't used as the crash outcome |
| **Crash narratives (MV-104)** | Would allow checking severity coding and location | Not released |

**Things to ask DOT:**
- Install dates and exact locations for every camera, to replace the ticket-based reconstruction.
- How many of the 750 school zones are in use, and the current zone list.
- Whether the ticketed direction is the way the camera faces.
- Per-approach speed data: the only data that could show whether direction matters.
- MV-104 crash narratives, for checking severity coding and location.

## Not done
- **The added effect of a camera next to a running one:** needs a different comparison pool, and selection dominates anyway.
- **The law's highway exit-ramp exclusion:** not applied to eligibility.
- **Equity analysis, MapPLUTO, 311 complaints, a pedestrian-KSI-only check, a block-level check of mid-block sites:** none would change the conclusion about the camera effect.
