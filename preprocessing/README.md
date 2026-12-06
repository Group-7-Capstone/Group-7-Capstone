# preprocessing/

Every transformation from raw data to model-ready tables (rules in `AGENTS.md`). Analytic choices live in `config.py`. **Camera locations and activation dates: exact logic in [`CAMERAS.md`](CAMERAS.md).** How the pieces fit together: [`METHODS.md`](../METHODS.md).

| File | Purpose |
|---|---|
| `config.py` | All analytic choices (dates, radii, thresholds, releases), each with its reason |
| `base.py` | Shared step logic (street text parsing, cached tables) |
| `crashes.py` | Clean crashes; flag KSI and crash types |
| `sites.py` | Build sites and assign crashes to them |
| `roadway.py` | Road features from LION (year-matched releases) |
| `pedestrians.py` | Foot traffic from NYC Walks |
| `traffic.py` | Counted vehicle traffic (tested, not used: covers 4.5% of sites) |
| `panel.py` | Site × year table for the KSI risk model; camera-to-site assignment |
| `site_years.py` | Site × year table for the camera-effect analyses (every year, no crash-history features) |
| `cameras.py` | Camera activation dates from tickets, schedule-aware |
| `camera_locations.py` | Place cameras on LION from their own location text |
| `camera_directions.py` | Which approach each camera enforces |
| `camera_neighbors.py` | Nearby cameras: distances, and which cameras were first within ¼ mi |
| `comparison.py` | Cohorts and comparison sites for the camera-effect comparison |
| `approaches.py` | Crashes split by approach at single-approach camera sites |
| `vision_zero.py` | Dated Vision Zero safety projects near each site |
| `schools.py` | School-zone eligibility (within 1,320 ft of a K-12 school) |
| `ticket_trends.py` | Weekly tickets per enforced hour, for the first-year drop-off |
| `ticket_events.py` | Weekly tickets around a neighbor's switch-on, for the spillover study |
