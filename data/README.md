# data/

Raw data only: download it, cache it locally, read it back. No transformations (see `AGENTS.md`). **Changes in the open data that shaped our decisions: [`DATA_CHANGES.md`](DATA_CHANGES.md).**

| File | Purpose |
|---|---|
| `download.py` | Pull NYC Open Data (SODA), LION releases and NYC Walks into the local cache |
| `reader.py` | Return cached raw tables and the team camera files as DataFrames; the only way other layers read data |
| `base.py` | Local storage paths and database connection |
| `migrate.py` | One-off move from an old DuckDB file to Parquet |
| `crash_data/crashes.ipynb` | Runs the crash, vehicle and person downloads (2017 onward) |
| `ticket_data/*.ipynb` | Run the camera-ticket downloads by fiscal year (speed, red light, both) |

## camera_data/ (committed: team-built, can't be re-downloaded)

| File | Rows | Made by |
|---|---|---|
| `speed_camera_schedule.csv` | DOT's speed-camera operating schedule by period | DOT |
| `yearly_camera_coordinates.csv` (+ `.xlsx`) | One geocode per camera location text and year | `archive/eric/all_tickets.ipynb` (ArcGIS) |
| `yearly_speed_cameras.csv`, `yearly_red_light_cameras.csv` | The same, split by camera type | `archive/eric/all_tickets.ipynb` |
| `camera_activation_dates.csv` | One row per camera location: inferred activation date, method, confidence, `left_censored` | `preprocessing/cameras.py` |
| `camera_directions.csv` | One row per enforced approach: direction, bearing, LION location | `preprocessing/camera_directions.py` |
| `current_active_permanent_cameras_2026.csv` (+ `_directions`) | Cameras active in 2026 across several years | `archive/eric/camera_permanent_and_current_status.ipynb` |
| `nyc_camera_coordinates.csv` | An earlier geocode of camera locations | Archive notebooks; not used by the pipeline |
