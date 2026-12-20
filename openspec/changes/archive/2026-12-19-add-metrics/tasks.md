# Tasks

## 1. Implement Performance Metrics and Train-Test Split

- [x] 1.1 Create `src/forecasting/metrics.py` implementing `mae(y_true, y_pred)`, `rmse(y_true, y_pred)`, and `train_test_split(series, test_size)` with robust validation raising `ValueError` and verify by running `pytest`.
- [x] 1.2 Create `tests/test_metrics.py` testing `mae`, `rmse`, and `train_test_split` with valid inputs and edge cases (empty series, length mismatch, invalid test_size) and verify all tests pass with `pytest`.
