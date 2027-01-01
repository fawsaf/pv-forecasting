# Proposal (Draft)

## Why

The project needs a deterministic, testable way to turn cleaned MaStR solar PV records into regional monthly expansion metrics for the ENERVIE supply-area analysis and the NRW development baseline. The existing `add-data-import-validation` change covers import/validation/raw consolidation/cleaning only and explicitly leaves regional aggregation and monthly time-series generation out of scope.

This change prepares model-ready monthly inputs for downstream forecasting while keeping the current development scope limited to NRW-available data.

## What Changes

- Add a regional aggregation and monthly time-series capability for cleaned MaStR solar PV records.
- Define ENERVIE aggregation using the `Gemeinde` column and an approved 13-municipality allow-list: Hagen, Lüdenscheid, Altena, Plettenberg, Halver, Kierspe, Schalksmühle, Herscheid, Meinerzhagen, Hemer, Werdohl, Herdecke, and Schwerte.
- Define NRW aggregation using available records where `Bundesland` matches `Nordrhein-Westfalen` (surrounding whitespace allowed).
- Define monthly time-series preparation using `Inbetriebnahmedatum der Einheit` (commissioning date, not registration date) as the time basis.
- Define monthly metrics:
  - `newly_commissioned_installations`: number of newly commissioned solar PV installations (record count)
  - `newly_commissioned_capacity_kw`: newly commissioned installed capacity in kW (sum of `Nettonennleistung der Einheit`)
- Define deterministic DataFrame output schema, explicit output data types, month grouping, missing-month zero filling, empty-result behavior, and error behavior.
- Add focused pytest tests for the actual filtering, grouping, and data-quality requirements.

## Capabilities

### New Capabilities

- `regional-aggregation-timeseries`: Filter cleaned solar PV records to supported regions (`enervie`, `nrw`) and aggregate them into deterministic monthly commissioning time series.

### Modified Capabilities

None.

## Impact

- **Code (planned, not implemented in this draft):** small aggregation/time-series functions in `src/forecasting/` (proposed module: `src/forecasting/solar_aggregation.py`) using existing schema constants from `src/forecasting/solar_schema.py`.
- **Input dependency:** cleaned dataset produced by the import/validation pipeline (`add-data-import-validation`). This change consumes that cleaned-data contract; it does not re-implement import, structural validation, deduplication, or cleaning.
- **Data quality/parsing dependency:** use the same date and capacity validity rules established by the `add-data-import-validation` specification. Do not depend on private helper functions from another module without an agreed interface. If rule reuse requires a shared/public helper interface, document and coordinate that with the Validation Owner before implementation.
- **Data scope:** NRW dataset only for current development and validation. The current ~100,000 records must not be assumed to represent complete NRW coverage.
- **Germany-wide context:** Germany remains part of the overall research context, but Germany-wide aggregation is deferred until nationwide data is available. No Germany aggregation function or special-case Germany handling is included in this change.
- **Dependencies:** existing Python/pandas/pytest stack only; no new runtime dependencies.
- **Existing functionality:** no changes to Naive, Moving Average, metrics, or existing import/validation modules/interfaces.

## Non-Goals

- Germany-wide aggregation/output (deferred until nationwide data is available).
- CSV/file-writing or storage requirements for aggregation outputs.
- Re-running or redesigning import/validation/cleaning rules.
- Forecast model implementation (ARIMA, Holt-Winters), backtesting, model comparison, or plotting.
- Fuzzy municipality matching, municipality-code lookup, or invention of municipality codes.
- Geospatial joins, external reference datasets, or new storage systems.
