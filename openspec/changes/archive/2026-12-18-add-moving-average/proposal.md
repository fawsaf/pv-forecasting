# Proposal

## Why

We need a simple moving average (SMA) forecasting method to provide a baseline smoothing model for solar PV expansion forecasting, complementing the existing naive model.

## What Changes

- Implement a simple moving average forecast function in `src/forecasting/ma.py` (`moving_average`).
- Validate inputs and raise `ValueError` for invalid window or horizon conditions.
- Add comprehensive pytest unit tests in `tests/test_ma.py`.

## Capabilities

### New Capabilities
- `forecasting`: Simple moving average forecasting method alongside naive forecasting.

### Modified Capabilities
- None.

## Impact

- Adds a new module `src/forecasting/ma.py` and test file `tests/test_ma.py`.
- No breaking changes.
