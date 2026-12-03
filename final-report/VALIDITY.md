# Threats to validity

Every caveat raised in #79, #80, #87, #90 and #97–#99, sorted by what it does to the answer. Each row gives its evidence.

**How the report uses this:**
- **Tier 2** goes in the main text. It is what a reader needs to understand the result.
- **Tier 1** gets one line in the main text ("we tested N alternative choices; none changed the conclusion"), with this table in the appendix.
- **Tier 3** goes in the limitations.
- Every analysis plan was fixed in its GitHub issue before it ran.

**The result these rows qualify:** first speed cameras show no detectable change in injury crashes at their own site. The cleanest estimate is θ = 0.94 (0.76–1.15), which rules out reductions above about 24%. KSI points down (0.58–0.67 in every version) but is too imprecise to rely on. Cameras sit at sites holding 5% of predicted KSI, against 24% for the same number of highest-risk school-zone sites.

**Supporting evidence (behavior, #58):** at the median speed camera, tickets per enforced hour fall 34% between weeks 1–13 and weeks 40–52, after correcting for enforced hours and citywide shocks. 81% of 2,167 cameras decline, and the result holds across reference definitions (33.7%–34.5%). This reproduces Yihan's #58 analysis on the shared pipeline (`experiments/ticket_dropoff.ipynb`). Cameras change behavior on the approach they enforce, even where the crash effect isn't detectable.

## Tier 1: tested, doesn't change the answer

| Threat | Check | Result | Source |
|---|---|---|---|
| Camera geocodes put cameras at the wrong site | Rebuild camera sites from LION-placed coordinates | 351 treated sites change. Injury gate 0.77 (fails, as before); θ 0.84 (0.75–0.95); KSI 0.62 | #90 item 3 |
| Crash or camera points are off by a block | Count all crashes within 300 ft of each camera instead of its assigned site | Gate 0.90 (fails, as before); θ 0.92 (0.86–0.99) | #90 item 3b |
| The comparison pool is defined badly | Future camera sites with no camera within ¼ mi; intersection-only comparison sites | 0.79 (0.65–0.97); 0.89 | #87 |
| The effect differs by site type | High vs. low foot-traffic intersections | 0.89 vs. 0.87 | #87 |
| Grouping cameras as isolated vs. clustered matters | θ and gate separately by neighbor status | Isolated (559 sites) reproduces #87: gate 0.76 fails, θ 0.87 (0.76–1.00). Cluster (94 sites) is too few to tell apart: 0.98 (0.75–1.28) | #98 item 8a |
| The ¼ mi comparison buffer is too small (spillover) | #64's ticket distance rings | Beyond ¼ mi, spillover is bounded at about 3% (¼–½ mi ring: −0.4%, −3.2% to +2.5%, 887 events). The effect fades between 1,000 ft and ¼ mi, so ¼ mi is the conservative edge. DOT's own control corridors use ¼ mi too | #64, #100 |
| Site-level confounds (spike, co-treatment, coding, trend) hide an effect on the enforced approach | Enforced vs. other approaches at the same site | Gates pass (1.00, 0.83). Enforced approach 1.09 (0.80–1.40) vs. opposite direction, 0.99 (0.72–1.31) vs. cross streets | #99 |
| Placement coverage depends on camera geocodes | Raw vs. LION-placed camera locations | 4.0% vs. 5.1% of predicted KSI at camera sites; same conclusion | #94 |

## Tier 2: shapes or bounds the answer

| Threat | What it does | Evidence | Source |
|---|---|---|---|
| **Citywide decline** | Most of a naive before–after drop happened at sites with no camera too | Naive −24% (0.76); after the citywide trend −8% (0.92, 0.83–1.03) | #98 bridge |
| **Cameras go where crashes just spiked** (regression to the mean) | Before–after windows that include the spike credit the camera with the fade; the placebo gate fails | Treated sites ran 1.26× (1.05–1.48) at g − 3, then held level after activation. Injury gate 0.78 (0.67–0.93) | #87 |
| **Other Vision Zero projects at the same time** | Much of the spike sits at sites DOT treated in several ways at once | 44% of first-camera sites had another project within 150 ft during their window. Dropping them, the gate passes: 0.85 (0.67–1.06); θ 0.94 (0.76–1.15) | #90 item 2 |
| **Comparison sites' own pre-camera spike** | Can pull θ down, flattering cameras | Keeping only comparison cohorts ≥ g + 6 raises θ from 0.85 to 0.93 on the same cohorts; the gate passes only on width | #98 item 8b |
| **2019 KSI coding change** | Makes KSI before–after comparisons spanning 2019 unusable, so injury crashes became the outcome | KSI rose 18% in 2019 while injury crashes didn't. The EB KSI θ of 1.42 had a matching 1.39× placebo excess | #79, #80 |
| **Shrinking comparison pool** (composition bias) | The EB trend comes out biased, which ends the EB design | EB under-predicts injury crashes by about 10% at sites with no camera. With a fixed-composition trend, θ = 1.04 (0.98–1.10) | #80 |
| **Power** | Effects the size reported elsewhere can't be confirmed or ruled out | The cleanest interval, 0.76–1.15, contains the published 12–14% reductions (Gao et al. 2025; NYC DOT 2024; Chicago, UIC 2022) and rules out reductions above about 24% | #98 item 9 |
| **KSI imprecision** | KSI suggests a reduction but can't support a claim | KSI θ is 0.58–0.67 in every version, at about ±47% in the main analysis | #87, #90 |
| **Approach-level power** | A direction-specific benefit can't be ruled out | Reductions specific to the enforced approach of up to about 20% fit the data; the intervals are conservative | #99 |
| **School-zone eligibility** (placement) | Limits which sites could hold a camera | The benchmark drops from 26% to 24%. School zones cover 73% of sites and 81% of predicted KSI. 93.2% of current cameras are within 1,320 ft of a school point (99.5% within 2,000 ft) | #97 |
| **Risk measured with cameras in place** (placement) | If cameras cut crashes at their own sites, those sites look less risky, which lowers the camera sites' share | Not separable with public data; it pushes the 5% down | #94 |

## Tier 3: can't test with public data

| Limitation | Why it matters | What we did instead |
|---|---|---|
| **DOT's camera install dates and exact locations** | Every before–after comparison depends on them | Inferred from tickets: activation = first sustained ticketing (`preprocessing/CAMERAS.md`). 446 cameras running before June 2016 are left out (left-censored) |
| **Lens orientation** | "Enforced approach" is the ticketed traffic; whether it's the way the lens faces is unconfirmed | Assumed the camera photographs from behind; DOT to confirm |
| **DOT's list of designated zones under the 750-zone cap** | Defines which eligible sites DOT could actually use | Approximated eligibility with 1,320 ft of any K-12 school (#97) |
| **Traffic volume at every site** | Standard crash models use it as exposure | DOT counts reach only 4.5% of sites (#35). NYC Walks pedestrian volume is used where relevant (#33) |
| **Cyclist exposure** | Cyclists are about 16% of KSI | Not in NYC Walks. Bike counters showed no gain (#51); Citi Bike wasn't tested (uneven coverage) |
| **Per-approach speeds** | Where a camera's direction would show up | DOT holds speed data; the law already directs it to weigh speed data (VTL §1180-b) |
| **Compliance vs. diversion** | Fewer tickets can mean slower driving or drivers avoiding the street | Tickets aren't used as the outcome; crashes are |
| **Crash narratives (MV-104)** | Would allow checking severity coding and location | Not released; requested for QA/QC |

## Not done (decided out of scope, Dec 2)
- **Marginal effect** of a camera added next to a running one: needs the exposed-pool trend fixed, and selection dominates anyway (#87).
- **The law's highway exit-ramp exclusion:** not applied to eligibility (#97).
- **Equity report (#34), MapPLUTO, 311 complaints, pedestrian-KSI robustness, mid-block block-level check (#74):** none changes the identification conclusion.
