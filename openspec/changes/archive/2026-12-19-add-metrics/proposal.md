# Proposal: Add Performance Metrics and Chronological Train-Test Split

## Why

To rigorously evaluate and validate solar PV forecasting models, we need standard quantitative evaluation metrics (Mean Absolute Error - MAE, and Root Mean Squared Error - RMSE) as well as a robust chronological train-test splitting function that respects time-series ordering without data leakage.

## What Changes

- Implement `src/forecasting/metrics.py` containing:
  - `mae(y_true, y_pred)`: Calculates Mean Absolute Error between true and predicted pandas Series.
  - `rmse(y_true, y_pred)`: Calculates Root Mean Squared Error between true and predicted pandas Series.
  - `train_test_split(series, test_size)`: Performs chronological train-test split on a pandas Series.
- Input validation: Raise `ValueError` if `y_true` and `y_pred` have different lengths or are empty, or if `test_size <= 0` or `test_size >= len(series)`.
- Add comprehensive unit tests in `tests/test_metrics.py`.

## Capabilities

### New Capabilities
- None (extends existing forecasting capability).

### Modified Capabilities
- `forecasting`: Add requirements for evaluation metrics (`mae`, `rmse`) and chronological train-test splitting for time-series data.

## Impact

- New Python module `src/forecasting/metrics.py`.
- New test suite `tests/test_metrics.py`.
- No breaking changes to existing models (`naive`, `moving_average`).
