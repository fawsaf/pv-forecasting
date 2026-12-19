# Design

## Context

See proposal.md - Why. Follows the existing functional forecasting design pattern established in `src/forecasting/naive.py` using pandas Series.

## Goals / Non-Goals

**Goals:**
- Implement `moving_average(s, window, h)` in `src/forecasting/ma.py`.
- Ensure robust validation for `window` and `h` parameters.
- Provide comprehensive tests in `tests/test_ma.py`.

**Non-Goals:**
- Weighted moving averages or exponential smoothing (out of scope for simple moving average baseline).

## Decisions

- **Decision**: Function signature `moving_average(s: pd.Series, window: int, h: int) -> pd.Series`.
  - *Rationale*: Matches pandas time series convention and consistent with `naive(s, h)`.
  - *Alternatives considered*: Taking window as optional parameter defaulting to full length (that would be historical mean, whereas moving average specifically uses a sliding window of recent observations).

## Risks / Trade-offs

- [Constant forecast over horizon]: SMA forecast repeats the average value across all `h` steps. → Mitigation: Documented behavior as a baseline smoothing model.
