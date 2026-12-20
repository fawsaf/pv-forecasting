# Design

## Context

See proposal.md and specs/forecasting/spec.md. The project uses Python 3, pandas, and pytest for time-series solar PV forecasting. We need robust metrics (`mae`, `rmse`) and a chronological splitting function operating on pandas Series.

## Goals / Non-Goals

**Goals:**
- Provide clean, efficient pandas-based implementations of MAE, RMSE, and chronological train-test split.
- Ensure strict input validation and descriptive error raising (`ValueError`).
- Maintain full test coverage via `tests/test_metrics.py`.

**Non-Goals:**
- Complex cross-validation schemes (time-series rolling cross-validation is out of scope for now).
- External ML metrics library dependencies (implement directly with pandas/numpy operations for simplicity and transparency).

## Decisions

- **Direct Pandas Implementation**: Compute MAE as `(y_true - y_pred).abs().mean()` and RMSE as `((y_true - y_pred) ** 2).mean() ** 0.5`. This avoids adding heavy ML dependency bloat while leveraging pandas vectorized operations.
- **Chronological Split**: `train_test_split(series, test_size)` splits at `len(series) - test_size`, returning `(train, test)` pandas Series slices preserving index and order.

## Risks / Trade-offs

- [Floating point precision] → Standard float differences in RMSE/MAE; mitigated by standard floating point assertions in pytest.
