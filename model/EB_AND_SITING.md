# Empirical Bayes baseline and camera siting

How the Empirical Bayes (EB) baseline works, why it differs from the KSI risk model, and how its camera-effect estimates feed into siting. Steps A–E refer to the pipeline diagram in `README.md`. Open decisions are tracked in `CURRENT_STATUS.md`.

## Two models, two questions

| | KSI risk model (B) | EB baseline (A) |
|---|---|---|
| **Question** | Which sites will have KSI crashes next? | How many crashes would a camera site have had *without* the camera? |
| **Used for** | Ranking candidate sites by risk | Measuring the camera effect (C) |
| **Fit on** | All sites | Comparison site-years only: no camera, and no speed camera running nearby yet (#27, below) |
| **Crash history** | Main input (3-year lagged counts) | Not a model input. It enters in the EB step instead (below) |
| **Judged by** | Holdout top-k capture and calibration | Whether it gives a fair counterfactual for camera sites |

The risk model uses whatever predicts best. The baseline has to stay unbiased for sites that got a camera, which constrains what it can use.

## How the EB baseline works

**Step 1: the safety performance function (SPF).** A negative binomial model of crash counts on site features only: road design, intersection type, block length and pedestrian volume. It is fit on comparison sites, with year effects. For a camera site it gives μ, the expected crashes per year at a typical site like it. The model's overdispersion α measures how much sites vary beyond what the features explain.

**As built (#75, `experiments/eb_spf.ipynb`):**
- **Four SPFs:** the unexposed and exposed pools, each split into intersection and mid-block sites.
- **Features and data:**
  - Road features are year-matched for 2017–2025 (LION 16d–24d); fields missing from older releases are filled from the site's next release.
  - Foot traffic has a squared term (`preprocessing.eb_panel.SPF_FEATURES`).
  - The data come from `load_eb_panel`.
- **Why this form:** of four candidate forms, scored on held-out comparison sites only, it had the best held-out deviance and the best calibration on the riskiest 1% of sites.
- **Known limits:**
  - **Top-end over-prediction.** It over-predicts the riskiest 1% of sites by 18–25%. Camera sites' μ is small (about 0.04–0.08 KSI a year), so EB puts most of its weight on μ (mean weight about 0.86), and the SPF's calibration where camera sites sit matters. The EB step checks both: see #77.
  - **Exposed-pool trend.** At intersections, the exposed pool's year factors run 5–25% above the never-exposed pool's after 2020, probably because newly exposed sites join it each year. Resolve this before estimating the marginal effect.

**Step 2: combine μ with the site's own record.** For a camera site with x crashes over its before-period of *n* years:

```
w           = 1 / (1 + α · μ · n)
EB expected = w · μ · n + (1 − w) · x
```

A site with a long or busy record (large μ·n) leans on its own count. A quiet site leans on μ. The estimate is then carried into the after-period with yearly adjustment factors (comparison-site trends), so citywide changes such as falling crash recording don't count as camera effects.

**As built for first-camera sites (#77, `model.empirical_bayes`, `experiments/eb_expected.ipynb`):**
- **Sites:** 773 (281 high-foot-traffic intersections, 332 low, 160 mid-block).
- **Regression to the mean:** before activation they recorded 181 KSI where a typical site would record 104. EB puts the without-camera level at 121, a third below the before-record.
- **Weight on μ:** about 0.86 on average, because camera sites' μ is small (about 0.04–0.08 KSI a year) and before-periods are short (3.3 years). So EB leans mostly on the SPF.
- **Expected after-period KSI without cameras:** 146.9 ± 7.8.
- **Calibration checks on held-out comparison intersections:**
  - Scaling down the SPF's top 1% changes expected counts by −2.0%.
  - Recalibrating by fifths of the camera-site μ range changes them by +1.3%: errors of 1.32× and 0.77× in two fifths largely cancel.
  - Both are smaller than the expected counts' uncertainty, so the SPF is used as fitted, and the effect step reports both.

**Step 3: the camera effect.** For each camera site, compare after-period crashes with the EB expected count. The ratio observed ÷ expected is the crash modification factor (CMF): below 1 means fewer crashes than expected. The variance of each EB estimate comes from α, which is what gives effect estimates their intervals.

**Results so far: EB can't identify the effect here.** Both analyses were run against plans fixed in advance.
- **KSI (#79):**
  - Result: θ = 1.42 (1.18–1.66), but a placebo year *before* activation shows the same 1.39× excess.
  - Most likely cause: the 2019 coding change.
- **Injury crashes (#80):**
  - Result: θ = 1.17 (1.10–1.24).
  - The pre-set check of EB on comparison sites **fails**: EB under-predicts later injury crashes by about 10% even where there's no camera.
  - The cause is **composition bias** in the year factors. The unexposed pool loses its riskier sites as cameras arrive, so its trend shows a decline that no fixed site had.
  - With the never-exposed pool's fixed-composition trend, θ = 1.04 (0.98–1.10).
- **Reading:** no detectable injury reduction at first speed cameras so far. Not used for siting.
- **Staggered comparison with not-yet-treated camera sites (#87, `model/did.py`, `experiments/did_first_camera.ipynb`).** Injury θ = 0.89 (0.78–1.02), but the pre-set placebo gate **fails**: θ = 0.78 (0.67–0.93).
  - Injury crashes spiked about three years before activation (1.26× in g − 3) and held level after it (0.94–0.98× against g − 2).
  - KSI: θ = 0.67 (0.43–0.98), about ±47%, which misses the ±25% siting bar.
- **Conclusion across #79, #80 and #87:** the effect of a first speed camera can't be identified with public data. **Raw before–after numbers at camera sites overstate camera effects**: most of a naive −24% also happened at sites with no camera (#98 bridge), and DOT places cameras after crash spikes that fade on their own. No estimated θ is used for siting. Last robustness checks: #90.

**What the result rules out, and how it compares with DOT's own number (#98).**
- **The bound.** The cleanest estimate, injury θ = 0.94 (0.76–1.15) on sites with no other Vision Zero project nearby (#90), **rules out injury reductions larger than about 24% and increases larger than about 15%** at a first speed camera's site. That is the headline form of "no detectable effect".
- **DOT's estimate** (*New York City Automated Speed Enforcement Program: 2024 Report*, p. 20; the source of the midterm report's "14%"):
  - **What it measured:** cameras installed in 2022, injuries and fatalities from 6am to 10pm, 2021 vs. 2023.
  - **Camera corridors:** within ¼ mi of the camera, down 3%.
  - **Control corridors:** the same corridor more than ¼ mi from any camera, up 11%.
  - **The 14%:** DOT reports it as "14% fewer injuries and fatalities than control locations". It is the gap between the two changes; as a ratio it is 0.87, about 13% fewer.
- **How it compares.**
  - DOT's design corrects for the citywide trend, like our bridge's steps 2–3 (0.92 and 0.89). It doesn't correct for regression to the mean or co-treatment, uses one year on each side, and gives no interval.
  - Its 0.87 sits inside our interval, so **our data neither confirm nor rule out DOT's estimate.** Effects that size are below what public crash data can detect at a camera's own site.
  - DOT's control corridors use the same ¼ mi as our comparison buffer (#64, #100).
- **Wording for the final report:** the midterm called this "a longitudinal study of fixed speed camera locations in NYC [that] found a 14% reduction in crash volume". It is DOT's 2024 program report, it measures injuries and fatalities rather than crash volume, and it compares 2021 with 2023.
- **Other midterm sources:** the UIC Chicago study and the article at doi:10.1016/j.trip.2025.101373 couldn't be read from public links (blocked or paywalled), so neither is used for a number here.

## Who is compared with whom

About 1,500 speed cameras switched on in 2019–21, so few sites stay far from a camera for the whole period. The comparison group is therefore **staggered** (`preprocessing.comparison.exposure_status`). Each non-camera site-year is:
- **`unexposed`** until a speed camera within the buffer switches on.
- **`exposed`** from that camera's activation year on, for good. Starting in the activation year covers the anticipation seen in #64 (tickets at nearby cameras start falling 6–8 weeks before a new camera's first ticket).

At ¼ mi, unexposed sites fall from about 128k in 2017 to 37k in 2025.

**Buffer: ¼ mi, provisional.** It matches the #63 neighbor radius, which gives no written reason for it. The interim evidence is #64's ticket rings: about −5% out to 1,000 ft, −1.8% (n.s.) at 1,000–1,320 ft and about 0 beyond ¼ mi. That is tickets, not crashes, so #28's crash rings set the final value. Sensitivity runs at 500 ft and ½ mi; the ½ mi pool falls to about 6k sites after 2020, so it is weak for later cohorts.

**Two estimands, by neighbor status at activation (#63):**

| Treated cameras | Compared with | Estimate | Sites (2018–24) | After-period KSI |
|---|---|---|---|---|
| `isolated`, `cluster` | unexposed site-years | **First-camera effect** | 773 | 209 |
| `neighbor_already_active` | exposed site-years | **Marginal effect** of adding a camera where one already runs | 1,289 | 294 |

Siting uses the marginal effect for candidates already within ¼ mi of a camera (most of them) and the first-camera effect for the rest.

**Treated sites** (`preprocessing.comparison.treated_sites`):
- Speed-camera sites; left-censored cameras are dropped.
- A site with several cameras takes its earliest activation.
- Cohorts 2018–24: 2017 has no before-year and 2025 no after-year.
- The activation year counts as neither before nor after.
- The after-period ends when the camera stops ticketing, so a camera that moved stops counting at its old site.

## Why crash history isn't in the SPF

Crash history does enter the EB method, but only in step 2, through x. Putting it in the SPF as well would break the method in three ways:

1. **Counting it twice.** The site's own before-period crashes would drive both μ and x, so a noisy count would get too much weight.
2. **Regression to the mean.** Cameras tend to go where crashes recently spiked. A model that treats a recent spike as lasting risk would carry it into the expected count. The after-period would then look safer than expected even if the camera did nothing. The site-features-only μ is the anchor that a spike shrinks toward, and that shrinkage is the correction EB exists to make.
3. **Contamination.** The expected count is projected through the after-period. With lagged crashes as inputs, after-period predictions would be built from crashes the camera already affected, so the counterfactual would contain part of the effect it measures.

A consequence: exposure has to come from site features. In the risk model, crash history already reflects how many people pass a site. The SPF has no such stand-in. That's why NYC Walks pedestrian volume matters much more for the baseline than for the risk model (`experiments/pedestrian_exposure.ipynb`). In the site-features-only model it raises top-1,000 KSI capture from 6.0% to 7.6%, about 1.5× KSI per doubling of foot traffic. With crash history it adds about +0.2 points, within noise.

## From camera effects to siting

**1. Estimate effects by site type, not by site.** A single site's ratio is very noisy, since most sites see only a few KSI crashes a year. Pool the ratios within site types chosen in advance, giving a CMF and interval for each type. We use **pooled EB by type**: standard, transparent, with few ways to overfit.

**Site types, fixed Nov 30, 2026 before any effect was estimated** (sizing in `experiments/eb_group_sizing.ipynb`, #72):

| Type | Effect used | Camera sites (first / marginal) | After-period KSI (first / marginal) |
|---|---|---|---|
| Intersection, high foot traffic | Its own type effect | 281 / 504 | 154 / 223 |
| Intersection, low foot traffic | Its own type effect | 331 / 500 | 53 / 67 |
| Mid-block | **Pooled effect** (all camera sites) | 157 / 283 | 2 / 4 |

- **Foot-traffic cut:** the median among camera sites, 519 people over three weekday peak hours (NYC Walks). An even split of camera sites makes the comparison between types as precise as possible, and the cut uses no crash outcomes. The same `ped_volume` defines the type in the risk model, the SPF and siting.
- **Why foot traffic over road width:** both gave usable intersection cells (best case about ±14–31%). Foot traffic links most directly to pedestrian KSI and to how DOT already sites cameras.

**Why mid-block sites take the pooled effect.** NYPD records about half of crashes (58% of KSI) as "on X at Y" and places them at the intersection, wherever along the block they happened. Only address-recorded crashes carry a real mid-block location. Mid-block sites therefore record few crashes (0.28 a year vs. 2.0 at intersections, camera or not), and a mid-block camera's KSI crashes mostly land at the intersections at either end of its block.
- Those end intersections are within ¼ mi of the camera, so they are already excluded from the comparison pool.
- The cost is on the risk side: mid-block risk is undercounted too, so the ranking will rarely pick mid-block sites. A top-ranked intersection should be read as "this intersection and its approach blocks".
- #74 checks this with block units (a block plus its two end intersections) before a ranking goes to DOT.

**NYPD recording change, Q3 2024.** "Street only" records fell from about 21% to 10% of crashes, and "on X at Y" rose from about 49% to 60% (KSI: 71% in 2025). The mid-block share of crashes barely moved (25% to 27%), but check that the 2024–25 cohorts and after-years don't stand apart.

**2. Benefit = risk × (1 − CMF).** For each candidate site without a camera:

```
benefit = expected KSI per year without a camera (B) × (1 − CMF of the site's type) (C)
```

This is expected KSI prevented per year, and the ranking follows it. A busy mid-block arterial with a strong camera effect can outrank a riskier intersection where cameras do little. Risk must mean "without a camera", so sites that already have a camera are excluded or flagged in B.

**Which CMF (decided Dec 1, #80).** The camera effect is estimated on **injury crashes**. KSI is unusable for before–after comparisons spanning 2019: its coding change raised KSI 18% that year while injury crashes fell 5%, and the KSI effect came out at θ = 1.42 with the same excess in a placebo year before activation (#79).
- **Rule:** benefit = KSI risk × (1 − injury CMF).
- **Assumption:** cameras cut KSI at least as much as injury crashes.
  - Why it holds: KSI crashes are a subset of injury crashes, and speed affects severity more than frequency.
  - So the injury CMF most likely understates the KSI benefit.
- **Checks:** KSI vs. injury θ by site type, and the stress test below.

**3. Compare placement rules (E).** Give each rule the same number of cameras and count expected KSI prevented under each:
- uniform placement
- most-dangerous-first (risk only)
- status quo (current camera sites)
- risk × effect

The **stress test** shrinks the differences between type CMFs step by step toward the pooled effect. If risk × effect still wins at half the heterogeneity, the result holds up. If its lead disappears, effect differences shouldn't drive siting yet. The equity report (#34) shows who gets cameras under each rule.

## Cautions

- **Only use effects where cameras exist.** If no cameras sit on a site type (say, quiet local streets), there's no effect to estimate there. Use the pooled effect for it, or leave it out. Check that camera and candidate sites overlap on the type-defining features.
- **Cameras weren't placed at random.** DOT chose sites under school-zone rules, so a type's effect describes cameras sited the way DOT sites them. That supports "more like these", less so very different sites.
- **Spillover and spacing.** Speed cameras slow whole corridors (#27, #28), so a second camera on the same corridor prevents less than the first. Use a minimum spacing, or a benefit that shrinks near existing cameras, so the ranking doesn't stack cameras on one arterial.
- **Same features in every step.** Site-type features must be defined the same way in the risk model, the SPF and the effect grouping. For example, if foot traffic defines a type, all three use the same NYC Walks volume.
- **Eligibility comes last.** Sites aren't filtered by school zone. The output is a ranked list that DOT screens for zone eligibility and the 750-zone cap.

## Still open
- The final buffer radius (#28).
- Block-level check of mid-block effect and risk (#74).
- Which layer holds the benefit calculation and the placement comparison (D, E).
- **Later robustness checks:** injury crashes, and pedestrian KSI with foot traffic as its natural exposure. KSI mixes pedestrians, cyclists and vehicle occupants, and foot traffic is exposure only for pedestrians. The earlier convergence failure on these outcomes may be fixed by `start_alpha` (#76).

## References
- NYC DOT (2024). *New York City Automated Speed Enforcement Program: 2024 Report.* https://www.nyc.gov/html/dot/downloads/pdf/speed-camera-report.pdf. The injury comparison for 2022 cameras (p. 20).
- Hauer, E. (1997). *Observational Before–After Studies in Road Safety.* Pergamon. The EB before–after method.
- Nguyen (2026). "Learning to allocate automated speed enforcement." *Case Studies on Transport Policy.* Source of the risk × effect placement comparison and stress test.
- Sevtsuk, A. et al. "Spatial Distribution of Foot-traffic in New York City and Applications for Urban Planning." *Nature Cities.* doi:10.1038/s44284-025-00383-y. The NYC Walks pedestrian volumes.
