# Provenance

Each analysis was planned in a GitHub issue before it ran: the comparison, the outcome, the windows and the pass/fail rule for the pre-camera check were written down first, then the notebook was run and the result posted back to the issue. This file maps each analysis to those issues for anyone auditing the work. The full decision record, with dates, is in [`archive/design_history/EB_AND_SITING.md`](archive/design_history/EB_AND_SITING.md).

| Analysis | Notebook | Issues |
|---|---|---|
| Data download and caching | `data/download.py`, `REPRODUCE.md` | #90, #93 |
| Camera activation dates | `preprocessing/cameras.py` | #23 |
| Camera locations on LION; directions | `preprocessing/camera_locations.py`, `camera_directions.py` | #45 |
| Camera neighbors (first cameras) | `preprocessing/camera_neighbors.py` | #63 |
| KSI risk model | `midterm-report/ksi_model.ipynb` | #52, #54 |
| Year-matched road features | `preprocessing/roadway.py` | #49 |
| Foot traffic; traffic counts | `experiments/pedestrian_exposure.ipynb`, `traffic_exposure.ipynb` | #33, #35 |
| First design (Empirical Bayes) | `experiments/design_history/` | #72, #75, #77, #79, #80 |
| Comparison with sites that got cameras later | `experiments/did_first_camera.ipynb` | #87 |
| Robustness: other safety projects, LION locations, catchments | `experiments/did_robustness.ipynb` | #90 |
| Gap checks, published estimates, before–after bridge | `experiments/did_robustness.ipynb` | #98 |
| Direction (enforced vs. other approaches) | `experiments/approach_effect.ipynb` | #99 |
| Ticket spillover to nearby cameras | `experiments/neighbor_ticket_event_study.ipynb` | #64, #67 |
| Ticket drop-off | `experiments/ticket_dropoff.ipynb` | #58 |
| Placement and school zones | `experiments/placement.ipynb` | #94, #97 |
| ¼-mile buffer | `preprocessing/config.py` (`comparison_buffer_ft`) | #63, #64, #100 |
| Report figures, caveats and these documents | `final-report/` | #95, #100, #107 |

Issues: <https://github.com/Group-7-Capstone/Group-7-Capstone/issues>.
