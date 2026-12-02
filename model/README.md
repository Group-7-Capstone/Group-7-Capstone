# model/

Fitting only: no splits, metrics or data loading.

| File | Purpose |
|---|---|
| `base.py` | The `CountModel` interface (`fit`, `predict`) every model follows |
| `count_models.py` | `NegativeBinomialModel` (NB2 with year effects) and `HistoryRanker` (rank by past KSI) |
| `EB_AND_SITING.md` | Methodology and decision record for the Empirical Bayes baseline, camera effect and siting |
