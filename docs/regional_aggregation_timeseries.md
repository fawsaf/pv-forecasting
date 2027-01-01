# Regional Aggregation and Monthly Time-Series Preparation

This document describes the supported regional filtering and monthly time-series API in
`src/forecasting/solar_aggregation.py` (OpenSpec change `add-regional-aggregation-timeseries`).
It covers the input contract, the three public functions, output schema, parsing rules,
error behaviour, and current data-scope limitations.

## Input Contract

The expected input is an in-memory **cleaned pandas DataFrame** of MaStR solar PV
records conforming to the output contract of the `add-data-import-validation`
pipeline (see
`openspec/changes/add-data-import-validation/specs/solar-data-import/spec.md`).
The complete import pipeline is a separate dependency: this module does not run it,
generate cleaned input, load CSV files, re-clean records, deduplicate, write files,
or mutate the input DataFrame. Original column values and strings are preserved;
parsing is used only for aggregation calculations.

Columns used by the API (from the MaStR schema in `src/forecasting/solar_schema.py`):

| Column | Used by | Purpose |
| :--- | :--- | :--- |
| `Gemeinde` | `filter_enervie_records`; `build_monthly_installation_timeseries(region="enervie")` | ENERVIE municipality allow-list match |
| `Bundesland` | `filter_nrw_records`; `build_monthly_installation_timeseries(region="nrw")` | NRW state match |
| `Inbetriebnahmedatum der Einheit` | `build_monthly_installation_timeseries` | Commissioning date (month grouping) |
| `Nettonennleistung der Einheit` | `build_monthly_installation_timeseries` | Installed capacity in kW |

Column names can be overridden via the optional keyword parameters described below.

An empty DataFrame is supported only when it still contains the required regional and
time-series columns: `Gemeinde` for `enervie` or `Bundesland` for `nrw` (or the
configured override), plus `Inbetriebnahmedatum der Einheit` and
`Nettonennleistung der Einheit` (or their configured overrides) for monthly
aggregation. Missing required columns raise `ValueError` even when there are no
records.

## Public Functions

The public API is limited to these three DataFrame-returning functions:

### 1. `filter_enervie_records(df, *, municipality_column="Gemeinde") -> pd.DataFrame`

- Selects rows whose `Gemeinde` value is an exact match (after trimming surrounding
  whitespace and ignoring case) against the 13 approved ENERVIE municipalities listed
  below. No fuzzy matching, no alias expansion, and no municipality-code lookup.
- Returns a new DataFrame (a copy) containing only matching rows, in their original
  order with their original index, columns, and unchanged cell values. If no rows
  match, returns an empty DataFrame with the same columns.
- Raises `ValueError` naming the missing column if `municipality_column` is absent.
- Never mutates `df`.

### 2. `filter_nrw_records(df, *, state_column="Bundesland") -> pd.DataFrame`

- Selects rows whose `Bundesland` value equals `Nordrhein-Westfalen` after trimming
  surrounding whitespace for comparison (case-insensitive exact match). Values such
  as `Nordrhein-Westfalen (NRW)` or other Bundesländer are excluded. No fuzzy matching.
- Returns a new DataFrame (a copy) containing only matching rows, in original order
  with original index, columns, and unchanged cell values. If no rows match, returns
  an empty DataFrame with the same columns.
- Raises `ValueError` naming the missing column if `state_column` is absent.
- Never mutates `df`.

### 3. `build_monthly_installation_timeseries(df, *, region, date_column="Inbetriebnahmedatum der Einheit", capacity_column="Nettonennleistung der Einheit") -> pd.DataFrame`

- `region` is required and must be `"enervie"` or `"nrw"`. The function first applies
  the corresponding regional filter (`Gemeinde` for `"enervie"`, `Bundesland` for
  `"nrw"`), then aggregates the matching rows by commissioning month.
- **Time basis:** `Inbetriebnahmedatum der Einheit` (commissioning date) only.
  Registration dates (for example `Registrierungsdatum der Einheit`) are ignored for
  time grouping.
- **Grouping key:** `month_start`, the first day of the commissioning calendar month
  (e.g. `2026-01-01` for January 2026), as a `datetime64[ns]` timestamp.
- **Monthly metrics:**
  - `newly_commissioned_installations`: integer count of records commissioned in that
    month (number of installations in the available cleaned records).
  - `newly_commissioned_capacity_kw`: numeric float sum of
    `Nettonennleistung der Einheit` for those records, in **kW**.
- **Output columns (exact order) and dtypes:**

| Column | Dtype | Meaning |
| :--- | :--- | :--- |
| `region` | `str` | `"enervie"` or `"nrw"` |
| `month_start` | `datetime64[ns]` | First day of the commissioning month |
| `newly_commissioned_installations` | `int64` | Monthly installation count |
| `newly_commissioned_capacity_kw` | `float64` | Monthly installed capacity in kW |

- Rows are sorted by `region` ascending, then `month_start` ascending (chronological
  within the single returned region), with a reset `0, 1, ...` index.
- Returns an empty DataFrame with the exact four columns and dtypes above when the
  input is empty (with the required columns present) or the region filter matches no
  rows (no error); an empty input missing any required column still raises
  `ValueError`.
- Raises `ValueError` for an unsupported `region` (e.g. `"germany"`), missing required
  columns, or invalid date/capacity values. Never mutates `df` and writes no files.

## ENERVIE Municipalities

The approved ENERVIE allow-list for this change contains 13 municipalities:

`Hagen`, `Lüdenscheid`, `Altena`, `Plettenberg`, `Halver`, `Kierspe`,
`Schalksmühle`, `Herscheid`, `Meinerzhagen`, `Hemer`, `Werdohl`, `Herdecke`,
`Schwerte`.

Matching uses `Gemeinde` with surrounding-whitespace trimming and case-insensitive
exact matching, for example `"  hagen  "` and `"LÜDENSCHEID"` match; `"Hagen am
Teutoburger Wald"` does not. Original `Gemeinde` values are never rewritten.

**These 13 municipalities are an explicit allow-list for this analysis, not a
complete representation of all ENERVIE customers or the entire ENERVIE supply area.**

## NRW Filtering Rule

NRW records are selected by `Bundesland` values that equal `Nordrhein-Westfalen`
after trimming surrounding whitespace (case-insensitive exact comparison). No fuzzy
matching or abbreviation expansion is performed.

## Missing-Month Zero Filling and Region-Specific Date Ranges

For each region with at least one matching record, the output includes every calendar
month from that region's **minimum** observed `month_start` to its **maximum**
observed `month_start`, inclusive. Months with no commissioned installations in that
range are filled with `newly_commissioned_installations = 0` and
`newly_commissioned_capacity_kw = 0.0`.

Date ranges are **region-specific**: `enervie` and `nrw` are filled independently over
their own observed min/max months, because their filtered records can start or end in
different months. No months outside a region's own observed range are added, and no
cross-region alignment or Germany-wide time axis is performed.

## Accepted Date and Capacity Formats

The aggregation applies rule-identical local parsing aligned with the
`add-data-import-validation` specification (same date/capacity validity rules as
record-level validation and cleaning):

- **Commissioning date:** strict calendar-valid `M/D/YYYY` after trimming surrounding
  whitespace for parsing (e.g. `1/26/2026`, ` 1/15/2024 `). ISO dates such as
  `2026-01-26`, `D/M/YYYY` such as `26/1/2026`, two-digit years such as `1/1/26`,
  impossible calendar dates such as `2/30/2024`, and missing/null/whitespace-only
  values are invalid.
- **Installed capacity (kW):** a positive integer or a decimal with a single comma or
  point after trimming (e.g. `15`, `9,7`, `1,98`, `9.7`, ` 10 `), interpreted in kW.
  Zero, negative, thousands-separated values (e.g. `1.234,56`, `1,234.5`),
  non-numeric strings, `NaN`/`inf`, and missing/null/whitespace-only values are invalid.

### Invalid-Input Behaviour

- Missing required column(s): `ValueError` naming the missing column(s), including
  when the DataFrame is empty (an empty input must still contain the required
  regional and time-series columns).
- Invalid or missing commissioning date / capacity on a filtered record: `ValueError`
  identifying the affected column and the input row label (e.g.
  `"Inbetriebnahmedatum der Einheit" at row 0`). Invalid records are **not** silently
  dropped or coerced; processing stops with the error.
- Unsupported `region`: `ValueError` naming the supported regions `'enervie'` and
  `'nrw'`.
- All errors leave the input DataFrame unchanged.

### Validation Owner Coordination Note

`src/forecasting/solar_aggregation.py` uses rule-identical local parsing helpers and
consumes the cleaned-data contract from `add-data-import-validation`. It does **not**
import private helpers from `solar_import.py` and does **not** introduce a
shared/public parsing helper in this change. Any future shared parsing interface must
be explicitly proposed and agreed with the Validation Owner (Fahim, Tasks 3.1/5.1 of
`add-data-import-validation`) before implementation.

## Usage Example

```python
import pandas as pd

from forecasting.solar_aggregation import (
    build_monthly_installation_timeseries,
    filter_enervie_records,
    filter_nrw_records,
)

cleaned = pd.DataFrame(
    {
        "Inbetriebnahmedatum der Einheit": [
            "1/15/2024", "1/26/2024", "3/10/2024", "5/10/2024", "1/5/2026"
        ],
        "Nettonennleistung der Einheit": ["10", "5,5", "7.2", "20", "50"],
        "Bundesland": ["Nordrhein-Westfalen"] * 4 + ["Bayern"],
        "Gemeinde": ["Hagen", "Herdecke", "Hagen", "Köln", "München"],
        "Registrierungsdatum der Einheit": [
            "12/1/2023", "1/1/2024", "1/2/2024", "4/1/2024", "1/1/2026"
        ],
    }
)

enervie_rows = filter_enervie_records(cleaned)       # 3 rows (Hagen, Herdecke, Hagen)
nrw_rows = filter_nrw_records(cleaned)               # 4 rows (incl. Köln, NRW)
enervie_monthly = build_monthly_installation_timeseries(cleaned, region="enervie")
nrw_monthly = build_monthly_installation_timeseries(cleaned, region="nrw")
```

`enervie_monthly` covers January–March 2024: January (2 installations, `15.5` kW),
February (`0`, `0.0` — zero-filled), March (1 installation, `7.2` kW).
`nrw_monthly` covers January–May 2024 with the same first three months plus April
(`0`, `0.0` — zero-filled) and May (1 installation, `20.0` kW), illustrating
region-specific date ranges. The `1/5/2026` Bayern/München record is excluded from
both regions, and the registration dates have no effect on `month_start`. The exact
expected DataFrames are asserted in `tests/test_regional_aggregation_docs.py`.

## Scope Limitations

- **Germany-wide aggregation is not implemented yet.** It is deferred until
  nationwide MaStR data is available. Only `enervie` and `nrw` are supported; calling
  `build_monthly_installation_timeseries(..., region="germany")` raises `ValueError`.
  No Germany-specific aggregation function or special-case handling exists.
- **The current ~100,000-record dataset (four local MaStR CSV batches) is a
  development subset**, not a representative sample and not a complete NRW dataset.
  All ENERVIE and NRW outputs are aggregates of the available cleaned records only;
  they must not be interpreted as complete NRW installation totals or as a
  representative sample from which nationwide figures can be inferred.
- **The 13 municipalities do not represent all ENERVIE customers.** They are the
  approved allow-list for this development stage; results are not complete ENERVIE
  supply-area totals.
- This module prepares model-ready monthly inputs only. Forecasting, model fitting,
  backtesting, plotting, CSV output, fuzzy matching, and municipality-code invention
  are out of scope.
