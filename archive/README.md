# archive/

Early R&D notebooks from each team member, kept for provenance. **Nothing in the pipeline imports them.** Where a notebook was replaced by layer code, the replacement is named.

| File | What it did | Now |
|---|---|---|
| `eric/all_tickets.ipynb` | Geocoded every camera location text in the ticket data (ArcGIS) | **Still the source of** `data/camera_data/yearly_camera_coordinates.csv`, `yearly_speed_cameras.csv`, `yearly_red_light_cameras.csv`, which `preprocessing/cameras.py` reads |
| `eric/camera_activation_inference.ipynb` | First activation-date rule (sustained weekly tickets) | Replaced by `preprocessing/cameras.py` (#23) |
| `eric/camera_permanent_and_current_status.ipynb` | Cameras active in 2026 across several years | Source of `data/camera_data/current_active_permanent_cameras_2026.csv` |
| `eric/covid_regime_and_structural_breaks.ipynb` | Weekly ticket regimes around COVID and schedule changes | Exploratory |
| `eric/seasonal_and_weather_shocks.ipynb` | Daily tickets vs. weather | Exploratory |
| `eric/roadway_geometry_and_network_complexity.ipynb`, `roadway_validation.ipynb` | Early road-geometry features | Replaced by `preprocessing/roadway.py` |
| `eric/nypd_collisions_download.ipynb`, `ticket_2024.ipynb` | Early downloads and 2024 geocoding | Replaced by `data/download.py` |
| `fei/ksi_temporal_features.ipynb`, `ksi_v2_temporal_features.ipynb`, `temporal_features.py` | Night, weekend and recent-change features | In `preprocessing/panel.py` (`TEMPORAL_FEATURES`) |
| `fei/crash_camera_spatial_matching_code.ipynb` | Early crash-to-camera matching | Replaced by `preprocessing/sites.py` and `panel.assign_cameras` |
| `fei/merge tables.ipynb` | Early joins of the crash, vehicle and person tables | Replaced by `preprocessing/crashes.py` |
| `claire/crashes_eda.ipynb`, `tickets_eda.ipynb` | First looks at the raw tables | Exploratory |
| `claire/geocoding.ipynb` | Borough names for NYC Geoclient | Exploratory |
| `claire/download_crashes.ipynb`, `download_*_tickets.ipynb` | Ran the crash and ticket pulls one dataset per cell; the speed-only and red-light-only versions made tables nothing reads | Replaced by `uv run python -m data.download` (#90) |
| `jacob-model/` | Skeleton for the STGCN graph model (`jacob-branch`) | Separate approach, not part of the main pipeline |
