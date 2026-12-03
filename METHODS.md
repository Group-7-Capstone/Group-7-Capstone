# Methods

How the analysis works, step by step, in the order of the pipeline diagram (`final-report/figures/f01_pipeline.png`). Where each step lives in the code is in `final-report/figures/f01b_repo_layout.png`. Every number comes from the notebooks named in each section. Caveats and the checks behind them are in [`final-report/VALIDITY.md`](final-report/VALIDITY.md).

## 1. Data
All inputs are public:
- **NYPD crashes:** NYPD Motor Vehicle Collisions (crashes, vehicles, people), 2017–2025.
- **Camera tickets:** NYC Department of Finance camera tickets (red light and school-zone speed), fiscal years 2017–2027.
- **DOT's speed-camera operating schedule:** which hours and months cameras could ticket.
- **LION:** DCP's street network, one release per year.
- **NYC Walks:** MIT's modeled foot traffic.
- **Vision Zero:** DOT's Vision Zero View project layers.
- **Schools:** K-12 schools from DCP's Facilities Database.

One command downloads everything ([`REPRODUCE.md`](REPRODUCE.md)). Changes in the open data that shaped decisions, such as the 2019 injury-coding change and NYPD's 2024 change in crash locations, are in [`data/DATA_CHANGES.md`](data/DATA_CHANGES.md).

**Outcomes:**
- **Injury crash:** anyone injured or killed.
- **KSI crash (killed or seriously injured):** anyone killed, or an injured person whose injury or emotional status is severe, such as a fracture, concussion or loss of consciousness. Open data has no "serious injury" field, so this is a proxy.

## 2. Sites
The unit of analysis is a **site**: a place on the street map where crashes are counted, year by year. There are 165,674 sites.
- **Intersection sites:** LION nodes where three or more street segments meet. Nodes within 60 ft of each other, such as the two sides of a divided road, are merged.
- **Assigning crashes:** a crash goes to the nearest intersection within 100 ft. Otherwise it goes to the nearest street segment within 100 ft, which becomes a **mid-block site**. About one KSI crash in five is mid-block.
- **Assigning cameras:** a camera belongs to the nearest site within 150 ft.

The **site × year table** has one row per site and year (2017–2025). It holds crash counts by severity and type, road features from the LION release in force that year, and foot traffic.

## 3. Cameras
No public dataset lists camera install dates or locations, so we rebuilt them from tickets. Full detail is in [`preprocessing/CAMERAS.md`](preprocessing/CAMERAS.md).
- **Activation date:** the first week of three in a row with at least five tickets, counting only weeks the schedule allowed cameras to ticket. Before July 2019 that excludes summers, and school holidays are always excluded.
  - **Left-censored cameras:** cameras already ticketing when the data begin (mid-2016) have unknown start dates. They're flagged and left out of every before–after comparison.
  - **Medium confidence:** activations right after a schedule change (July 2019, August 2022) might be existing cameras ticketing more hours, so they get "medium" confidence.
- **Location:** the ticket's location text ("street @ cross street"), geocoded. An alternative places each camera on LION at the intersection its tickets name. Results don't depend on which one is used.
- **Direction:** each ticket records the direction of the ticketed car (e.g. "E/B"). That gives the approach a camera enforces.
- **Neighbors:** a camera is a **first camera** if no other speed camera within ¼ mi was already running when it switched on. Cameras switching on within 90 days of each other count together.

Result: 2,990 speed-camera locations, most switched on in 2019–21.

## 4. Where serious crashes happen: the KSI risk model
A negative binomial count model predicts each site's KSI crashes next year. Inputs:
- **Crash history:** the site's crashes over the past three years, by severity (property damage only, injury, KSI, fatal) and by who was hurt (pedestrians, cyclists). A flag marks sites with no crashes at all.
- **Crash types:** red-light running, rear-end and angle crashes.
- **Site type:** intersection or block, and block length.
- **Road design,** from the LION release in force that year: number of legs, lanes, street and lane width, speed limit, one-way, highway, truck route.

**What predicts KSI:** past crash *volume* and intersections do, but past KSI doesn't. It's too rare and noisy at one site.

**How well it ranks:** we trained on 2022 and tested on each site's 2023–25 total. The model's top 1,000 sites hold 15.2% of KSI crashes, 25 times what 1,000 random sites hold, against 14.5% for ranking by past crash volume alone. Rankings are reliable. Predicted counts drift as recorded crashes fall, so for placement the model is refit on 2022–25 and scored for 2026.

Source: [`midterm-report/ksi_model.ipynb`](midterm-report/ksi_model.ipynb).

## 5. Did cameras reduce crashes? Comparing with sites that got cameras later
**Why a simple before–after misleads:** DOT places cameras where crashes recently spiked, and spikes fade on their own (regression to the mean). Crashes were also falling citywide. A naive before–after at first-camera sites shows **−24%** injury crashes, but most of that drop also happened at sites with no camera.

**The design.** The fairest comparison is with sites DOT also chose for cameras, but later. They were picked for the same reasons, and we observe them before their own cameras arrive. For each **cohort** (first cameras switched on in year *g*, 2019–2022):
1. **Before** = up to three years ending two years before activation (*g* − 4 to *g* − 2). **After** = the two years after it (*g* + 1, *g* + 2). The year before and the year of activation are dropped, since installation, warning signs and partial years blur them. A camera must still be ticketing through both after-years.
2. **Comparison sites** are camera sites that switch on in *g* + 4 or later. They have no camera through the whole window.
3. **Expected after** = the first-camera sites' own before-period crashes × the change at comparison sites over the same years.
4. **After ÷ expected** pools the cohorts: total observed crashes divided by total expected. 1.0 means no change; 0.94 means 6% fewer crashes than expected.
5. **95% intervals** come from resampling whole sites 1,000 times.

**The pre-camera check.** We run the same calculation as if each camera had arrived two years early, comparing *g* − 2 with the years before it, when no camera existed. A sound design should find no "effect" there; its interval should include 1.0.

**Results** (653 first-camera sites, 606 comparison sites; [`experiments/did_first_camera.ipynb`](experiments/did_first_camera.ipynb)):
- **Injury crashes:** 0.89 (0.78–1.02). The pre-camera check **fails** (0.78): crashes at camera sites were already falling from a spike about three years before activation, so this estimate partly credits the camera with that fade.
- **Excluding sites with another Vision Zero project within 150 ft during the window** (44% of first-camera sites): the check passes, and injury crashes come out at **0.94 (0.76–1.15)**. This is the cleanest estimate: no detectable change, with reductions larger than about 24% ruled out.
- **KSI crashes:** 0.67 (0.43–0.98). That points to a modest decrease, consistent with published studies, but the interval is too wide to rely on.

**Published estimates** for comparison:
- NYC DOT (2024): injuries and fatalities, 0.87.
- Chicago (Sutton & Tilahun 2022, Empirical Bayes): injury and fatal crashes −12%; fatal and severe −15%.
- Gao et al. (2025), NYC: all crashes, 0.867.
- The Cochrane review (Wilson et al. 2010), as summarized in Gao et al.: 11–44% fewer fatal and serious crashes and 8–50% fewer injury crashes near cameras, mostly from before–after studies.

Our injury interval contains the 12–14% estimates. Public crash data can't confirm or rule them out.

**Robustness** ([`experiments/did_robustness.ipynb`](experiments/did_robustness.ipynb)): placing cameras on LION, counting all crashes within 300 ft of each camera, splitting first cameras into isolated and clustered, and using only comparison sites far from any running camera all leave the conclusion unchanged. The bridge from the naive −24% to −6%, one correction at a time, is figure f06.

## 6. Does the camera's direction matter?
At 436 first-camera sites whose cameras enforce one direction, we split each site's injury crashes by the direction vehicles were traveling (NYPD records it for 98% of these crashes). A crash counts on the **enforced approach** if any vehicle traveled the enforced direction.

We then compare the enforced approach with the opposite direction on the same street (primary) and with the cross streets (secondary): the enforced approach's after ÷ before, divided by the other approach's. Comparing within a site cancels everything that affects the whole site: spikes, other projects, citywide trends.

The pre-camera checks pass. The enforced approach changed **1.09 (0.80–1.40)** relative to the opposite direction and **0.99 (0.72–1.31)** relative to cross streets, so there's no extra benefit on the enforced approach. Source: [`experiments/approach_effect.ipynb`](experiments/approach_effect.ipynb).

## 7. Do cameras change behavior? Tickets
**Drop-off at the camera** ([`experiments/ticket_dropoff.ipynb`](experiments/ticket_dropoff.ipynb)):
1. Each camera's weekly tickets are divided by the hours the schedule allowed that week.
2. That rate is divided by the average for the same calendar week across established cameras (running at least a year, excluding the camera itself). This removes summers, holidays, COVID and schedule changes.
3. Comparing weeks 40–52 with weeks 1–13: at the median of 2,167 cameras, tickets fall **34%**, and 81% of cameras decline.

**Spillover to nearby cameras** ([`experiments/neighbor_ticket_event_study.ipynb`](experiments/neighbor_ticket_event_study.ipynb)): when a new camera switches on within ¼ mi of one that's been running at least a year, we compare the running camera's weekly tickets with control cameras ½–1 mi away, 26 weeks before and after. Across 644 events:
- tickets at the running camera fall **4.2%** (−7.6% to −0.7%), with no change at placebo dates a year earlier;
- the drop is about 5% within 1,000 ft and fades by ¼ mi (−0.4% beyond, which bounds any spillover there at about 3%).

These are tickets, not crashes. Fewer tickets can also mean drivers avoiding the street.

## 8. Where cameras are, compared with where risk is
The risk model scores every site for 2026 (section 4). Current speed cameras (still ticketing in 2026, placed on LION) sit at 1,911 sites holding **5.1%** of predicted KSI. The same number of highest-risk sites would hold 26.4%.

Speed cameras are legally limited to school speed zones: within 1,320 ft of a school building, entrance or exit (VTL §1180-b). Using the 3,108 K-12 schools in DCP's Facilities Database:
- 73% of sites, holding 81% of predicted KSI, are eligible;
- the best eligible sites would hold **24.0%**;
- 155 of the 1,000 highest-risk sites are eligible and have no camera within ¼ mi.

Source: [`experiments/placement.ipynb`](experiments/placement.ipynb).

## 9. The ¼-mile buffer
One distance (1,320 ft, straight line) does four jobs:
1. **First cameras:** a camera with another running within ¼ mi is not a first camera.
2. **A robustness check** in section 5: keep only comparison sites with no running camera within ¼ mi. That gives 0.79, so the main estimate may slightly understate any effect.
3. **Placement:** a site is "uncovered" if no current camera is within ¼ mi.
4. **The earlier design** (section 10): sites became "exposed" once a camera within ¼ mi switched on.

**Why ¼ mi:** the ticket spillover study shows the effect on nearby cameras fades by then.

## 10. The design we tried first, and why we changed it
The first approach was **Empirical Bayes (EB)**, the standard road-safety before–after method. It estimates a camera site's expected crashes by blending a model of similar sites with the site's own history, which corrects for crash spikes.
- **The level correction worked:** camera sites had 181 KSI before activation, against 104 at typical similar sites, and EB put the without-camera level at 121.
- **The year-to-year trend failed both times:**
  - With KSI, the 2019 coding change produced the same excess before activation as after.
  - With injury crashes, the comparison pool kept losing its riskiest sites as cameras arrived, which biased the trend.

That led to the comparison with sites that got cameras later (section 5). The EB notebooks are kept in `experiments/design_history/`.

## Glossary
- **After ÷ expected:** crashes observed after cameras divided by crashes expected without them. 0.9 means 10% fewer than expected.
- **Cohort:** all first cameras that switched on in the same year.
- **First camera:** a speed camera with no other camera running within ¼ mi when it switched on.
- **Pre-camera check:** the same comparison run on years before any camera; it should show no change.
- **Other safety projects:** DOT street improvement projects, leading pedestrian intervals, speed humps, turn calming, and enhanced or raised crossings, from Vision Zero View.
- **95% interval:** the range of values consistent with the data. An interval that includes 1.0 means no detectable change.
