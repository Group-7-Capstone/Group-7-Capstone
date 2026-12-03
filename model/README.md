# model/

Fitting only: no splits, metrics or data loading.

| File | Purpose |
|---|---|
| `base.py` | The `CountModel` interface (`fit`, `predict`) every model follows |
| `count_models.py` | `NegativeBinomialModel` (NB2 with year effects) and `HistoryRanker` (rank by past KSI) |
| `did.py` | The camera-effect estimate: comparison with sites that got cameras later, pooled over cohorts, with site-bootstrap intervals ([`METHODS.md`](../METHODS.md) section 5) |
| `empirical_bayes.py` | Empirical Bayes expected counts, used only by the first design ([`METHODS.md`](../METHODS.md) section 10) |
