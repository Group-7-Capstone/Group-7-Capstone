# Report and poster figures: what earns a place

## What the data can answer, and what it can't

The figures should only support claims the data can carry.

| Question | Can the data answer it? | Why |
|---|---|---|
| Does a camera change crashes **at one site**? | **No** | About 0.07 KSI and about 1 injury crash per camera site per year. A single site's before/after is noise. |
| Do first speed cameras change **injury crashes at intersections**, by foot traffic? | **Yes**, if #80's diagnostics pass | About 770 first-camera sites with thousands of injury crashes; definition stable since 2017. |
| …on **KSI** specifically? | **Not cleanly** | The 2019 coding change shifts KSI between before- and after-periods (#79). Reported as secondary. |
| …at **mid-block** sites? | **No** | NYPD places most crashes at intersections, so mid-block sites take the pooled effect (#74). |
| What does **adding a camera next to one already running** do? | **Pending** | Needs the exposed-pool year factors fixed. |
| Does ranking by **risk × effect** beat ranking by risk alone? | **Yes, as a comparison under stated assumptions** | Uses the type-level effects plus the stress test. |

## Shortlist

Rank 1 is most important. "Poster" means it also fits the poster. Status says whether the figure exists yet.

### Design: make the setup obvious

| # | Figure | Shows | Status |
|---|---|---|---|
| D1 | **Map of one neighborhood:** sites (intersection vs. mid-block), camera points, ¼-mi rings, comparison sites colored unexposed vs. exposed | The whole comparison design in one picture. **Poster.** | To build |
| D2 | **Timeline:** speed-camera activations per year, with schedule changes (2019, 2022) and data events (2019 coding change, Q3 2024 recording change) marked | Why the design must be staggered and which years are tricky. **Poster.** | Partly: `figures/cameras_over_time.png` |
| D3 | **One camera site explained:** before-years, the skipped activation year, after-years; observed vs. "typical site" vs. EB level | How EB and regression to the mean work, with real numbers | Partly: `experiments/outputs/eb_expected/eb_shrinkage.png` |
| D4 | **KSI vs. injury crashes per site-year, 2017–25** (comparison pool) | Why injury crashes are the outcome: the 2019 KSI jump | To build (numbers in `data/DATA_CHANGES.md`) |

### Results

| # | Figure | Shows | Status |
|---|---|---|---|
| R1 | **Camera effect on injury crashes by site type**, with the placebo year next to it | The main answer and its credibility check together. **Poster.** | Pending #80 |
| R2 | **Placement rules compared:** expected KSI prevented (KSI risk × (1 − injury CMF)) for the same number of cameras, under uniform, most-dangerous-first, status quo and risk × effect, plus the stress-test band | The policy answer. **Poster.** | Pending |
| R3 | **Equity:** who gets cameras under each rule | DOT's distribution concern | Pending (#34) |

### Appendix only

| # | Figure | Why it's not in the main text |
|---|---|---|
| A1 | Where NYPD places crashes ("on X at Y" vs. address), with a mid-block example | An important caveat, but it explains a limitation, not a result |
| A2 | SPF checks: held-out calibration and CURE (`experiments/outputs/eb_spf/`) | Method quality; specialists only |
| A3 | Unexposed comparison pool by year and radius (`experiments/outputs/eb_group_sizing/`) | Supports D1 and D2 |
| A4 | The KSI analysis: θ = 1.42 with the matching placebo (#79) | Shows why the outcome changed; secondary |
| A5 | Camera location correction (raw geocode vs. LION) | Data quality |

**Rule for adding a figure:** it has to change what a reader believes about the design or the answer. If a sentence can say it, use the sentence.
