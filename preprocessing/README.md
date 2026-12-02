# preprocessing/

Every transformation from raw data to model-ready tables (rules in `AGENTS.md`). Analytic choices live in `config.py`. **Camera locations and activation dates: exact logic in [`CAMERAS.md`](CAMERAS.md).**

| File | Purpose |
|---|---|
| `config.py` | All analytic choices (dates, radii, thresholds, releases), each with its reason |
| `crashes.py` | Clean crashes; flag KSI and crash types |
| `sites.py` | Build sites and assign crashes to them |
| `roadway.py` | Road features from LION (year-matched releases) |
| `pedestrians.py` | Foot traffic from NYC Walks |
| `traffic.py` | Counted vehicle traffic (tested, not used: covers 4.5% of sites) |
| `panel.py` | Site × year table for the KSI risk model; camera-to-site assignment |
| `cameras.py` | Camera activation dates from tickets, schedule-aware (#23) |
| `camera_locations.py` | Place cameras on LION from their own location text |
| `camera_directions.py` | Which approach each camera enforces |
| `comparison.py` | Comparison-pool exposure for the EB baseline (#27) |
| `base.py` | Shared step logic (street text parsing) |
