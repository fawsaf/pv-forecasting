# AI Control Log

Solo project target: at least 8 documented human-AI control entries.

---

## Entry 1: `add-moving-average`
- **Change:** `add-moving-average`
- **Author:** Fahim Al Awsaf
- **AI Output:** Generated OpenSpec proposal and implemented `moving_average` in `src/forecasting/ma.py` with unit tests in `tests/test_ma.py` via OpenCode.
- **Risk:** Incorrect window slicing (averaging the first `window` points instead of the last), off-by-one forecast horizon, or missing `ValueError` validation for invalid `window`/`horizon`.
- **Check:** Validated spec with `openspec validate add-moving-average`, read `src/forecasting/ma.py` and `tests/test_ma.py`, and ran `pytest`.
- **Finding:** Moving average calculation and input validation match the specification; all unit tests passed. Noted that the returned Series uses a fresh integer index (`0, 1, ...`) rather than dates.
- **Decision:** Accepted.
- **Evidence:** Commits `8d8d029` (propose), `eae9209` (implement), `bb69327` (archive); `pytest` passing on `tests/test_ma.py`.

---

## Entry 2: `add-metrics`
- **Change:** `add-metrics`
- **Author:** Fahim Al Awsaf
- **AI Output:** Generated OpenSpec proposal and implemented `mae`, `rmse`, and chronological `train_test_split` in `src/forecasting/metrics.py` with unit tests in `tests/test_metrics.py` via OpenCode.
- **Risk:** Pandas aligns `y_true - y_pred` by index label rather than position, which can silently return `NaN` when comparing a `train_test_split` test slice against a model forecast with a reset index; potential data leakage in `train_test_split`.
- **Check:** Ran `pytest` (all 9 tests passed), manually read `src/forecasting/metrics.py` and `tests/test_metrics.py`, and tested integrating `train_test_split`, `moving_average`, and `mae` together.
- **Finding:** Although all AI-generated unit tests passed (because they only used matching `0, 1, 2` indices), `mae(test, moving_average(train, 2, 2))` silently returned `NaN` due to mismatched pandas indices.
- **Decision:** Rejected raw AI output; committed raw output first for traceability, then instructed OpenCode to fix `mae` and `rmse` using `.to_numpy()` positional comparison and add mismatched-index regression tests. Re-verified with `pytest` and the integration check.
- **Evidence:** Commits `32ea2ce` (propose), `38a9ade` (raw AI output), `5b31301` (index alignment fix), `dd74fc6` (archive); `pytest` passing on `tests/test_metrics.py`.
