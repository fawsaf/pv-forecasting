# Design (Draft)

## Context

This draft builds on the active `add-data-import-validation` change. That change defines how MaStR CSV batches are loaded, structurally validated, raw-consolidated, quality-checked, cleaned, and reported. Its proposal/design explicitly keep regional aggregation and monthly time-series generation out of scope and state that downstream monthly time-series preparation will consume the cleaned dataset.

Relevant existing interfaces/constants (read-only):

- `src/forecasting/solar_schema.py`
  - `REQUIRED_COLUMNS` includes `MaStR-Nr. der Einheit`, `Inbetriebnahmedatum der Einheit`, `Nettonennleistung der Einheit`, `Bundesland`, `Postleitzahl`, `Energieträger`.
  - `IMPORTANT_OPTIONAL_COLUMNS` includes `Gemeindeschlüssel`, `Gemeinde`, `Landkreis`, `Betriebs-Status`, `Bruttoleistung der Einheit`.
  - observed format constants: UTF-8 BOM CSV (`utf-8-sig`), delimiter `;`, commissioning date `M/D/YYYY`, decimal separator `,`.
- `src/forecasting/solar_import.py` (implemented so far)
  - `LoadedBatch`, `load_solar_csv_batches(...)`, `validate_batch_schema(...)`, `consolidate_batches(...)`.
- `src/forecasting/solar_import.py` (frozen stubs, pending implementation by Fahim)
  - `validate_record_quality(...)`, `validate_cross_batch_duplicates(...)`, `clean_consolidated_data(...)`, `build_validation_report(...)`, `write_validation_outputs(...)`, `run_import_workflow(...)`.

The pending validation/cleaning spec defines strict M/D/YYYY commissioning dates, positive capacity values (integer or decimal comma/point), whitespace-aware missing checks, deduplication by stripped MaStR ID with `keep_first` among remaining valid records, and cleaned output that preserves original columns/strings/order (reset index).

## Goals / Non-Goals

**Goals:**

- Provide deterministic regional filtering for ENERVIE and NRW from cleaned MaStR solar PV records.
- Provide deterministic monthly aggregation for newly commissioned installation count and newly commissioned installed capacity (kW).
- Use commissioning date (`Inbetriebnahmedatum der Einheit`) as the time basis.
- Return DataFrames with a clear, stable schema and explicit output data types; no file-writing/storage side effects.
- Reuse existing schema constants and the same date/capacity validity rules established by the data-import validation specification; avoid duplicate cleaning logic.

**Non-Goals:**

- Germany-wide aggregation implementation (deferred; nationwide data unavailable).
- CSV/file writing, report generation, or storage-path requirements.
- Any changes to import/validation/cleaning behavior or existing module interfaces.
- Forecasting, evaluation, plotting, or backtesting.
- Municipality-code enrichment/invention or fuzzy name matching.

## Decisions

### 1. Input Contract and Data Quality

- Primary input is a cleaned pandas DataFrame produced by the import/validation pipeline (`add-data-import-validation` cleaned-data contract).
- The aggregation module SHALL NOT mutate the input DataFrame.
- Aggregation functions SHALL require columns needed for the specific operation:
  - ENERVIE filter: `Gemeinde`.
  - NRW filter: `Bundesland`.
  - Monthly time series: `Inbetriebnahmedatum der Einheit` and `Nettonennleistung der Einheit`.
- This change does not re-clean data and does not silently discard invalid records.
- Date/capacity parsing for aggregation must use the same validity rules established by the data-import validation specification:
  - commissioning date: strict calendar-valid `M/D/YYYY` after trimming surrounding whitespace for parsing.
  - installed capacity: positive integer or decimal with comma or point (kW), following the same validity rule used by validation/cleaning.
- Implementation decision (approved): use rule-identical local parsing inside `src/forecasting/solar_aggregation.py`. Do not import private helper functions from `solar_import.py` or Fahim branches, and do not introduce shared/public parsing helpers at this stage. Any future shared interface would require separate coordination with the Validation Owner.
- Parsing is used only for aggregation calculations; original source values are preserved. Invalid records are not silently discarded; aggregation raises clear, informative `ValueError`s.
- If the cleaned-data/parsing contract is not yet available in code (Tasks 3.1/5.1 pending), implementation must document the dependency and align to the established spec rules rather than inventing a conflicting interface.

### 2. ENERVIE Municipality Identification

The 13 approved ENERVIE municipalities are: Hagen, Lüdenscheid, Altena, Plettenberg, Halver, Kierspe, Schalksmühle, Herscheid, Meinerzhagen, Hemer, Werdohl, Herdecke, Schwerte.

- Identifier column: `Gemeinde`.
- Matching rule: trim surrounding whitespace and use case-insensitive exact matching against the approved 13-municipality allow-list.
- No fuzzy matching, no alias expansion, no municipality-code lookup, and no invented municipality codes.
- Original `Gemeinde` values are never rewritten.
- If `Gemeinde` is missing, ENERVIE filtering/aggregation raises `ValueError` with a clear message.

Rationale: `Gemeinde` directly matches the approved municipality names. `Gemeindeschlüssel` may be useful later but no verified codes are provided in this change; codes must not be invented.

### 3. NRW Identification

- Identifier column: `Bundesland`.
- Matching rule: compare the value after trimming surrounding whitespace to `Nordrhein-Westfalen`.
- No fuzzy matching.
- If `Bundesland` is missing, NRW filtering/aggregation raises `ValueError` with a clear message.

### 4. Regional Aggregation Rules

- **ENERVIE (`enervie`)**: rows whose `Gemeinde` matches one of the 13 approved ENERVIE municipalities by the rule above.
- **NRW (`nrw`)**: rows whose `Bundesland` matches `Nordrhein-Westfalen` by the rule above.
- **Germany**: deferred until nationwide data is available. No Germany aggregation function or special-case Germany handling is included in this change.
- Filtering is deterministic and preserves the order of matching records.
- No row is counted in ENERVIE unless its municipality identifier is explicitly in the approved allow-list.

### 5. Monthly Time-Series Preparation

- Time basis is commissioning date: `Inbetriebnahmedatum der Einheit` only. Registration dates are not used.
- Date grouping key is `month_start`: the first day of the commissioning month (calendar month), represented as a datetime/timestamp normalized to the first day of the month (e.g. `2026-01-01` for January 2026).
- Metrics per region/month:
  - `newly_commissioned_installations`: integer count of records in that month.
  - `newly_commissioned_capacity_kw`: numeric float sum of `Nettonennleistung der Einheit` values in kW for that month.
- Output columns (deterministic order):
  - `region` (string; `enervie` or `nrw`)
  - `month_start` (datetime representing the first day of the month)
  - `newly_commissioned_installations` (integer)
  - `newly_commissioned_capacity_kw` (numeric float)
- Sorting: by `region` ascending, then `month_start` ascending (chronological within region).

### 6. Missing-Month and Empty-Result Handling

- For each supported region with at least one valid aggregated row, include a complete continuous monthly range from that region's minimum `month_start` to maximum `month_start` (inclusive).
- Months with no records in that range are filled with `newly_commissioned_installations = 0` and `newly_commissioned_capacity_kw = 0.0`.
- For a supported region filter that yields zero rows, return an empty DataFrame with the exact output columns and correct dtypes (no error).

### 7. Error Behaviour

- Missing required input columns for the called operation: raise `ValueError` naming missing columns.
- Invalid/unparseable commissioning date or capacity during aggregation: raise `ValueError` identifying the affected column and row context. Do not silently drop or coerce invalid records.
- Empty input DataFrame with required columns present: return an empty/zero-row result as defined above (not an error).
- No fuzzy matching, no silent row drops, no mutation of inputs.

### 8. Proposed Public API (Small, Draft)

Proposed new module: `src/forecasting/solar_aggregation.py` (no existing modules modified). Exact names may be refined during review before implementation; behavior and contracts above are the source of truth.

Public API is limited to these three functions:

- `filter_enervie_records(df, *, municipality_column: str = "Gemeinde") -> pd.DataFrame`
- `filter_nrw_records(df, *, state_column: str = "Bundesland") -> pd.DataFrame`
- `build_monthly_installation_timeseries(df, *, region: str, date_column: str = "Inbetriebnahmedatum der Einheit", capacity_column: str = "Nettonennleistung der Einheit") -> pd.DataFrame`

Notes:

- The API returns DataFrames only.
- No file-writing function is included.
- No composition helper is included.
- No Germany function/special-case is included.
- `ENERVIE_MUNICIPALITIES` may exist as an internal module constant for the approved allow-list; it is not required as public API.

## Risks / Trade-offs

- **Municipality-name variation risk:** `Gemeinde` can vary in case/spacing. Mitigation: explicit 13-name allow-list, trimmed case-insensitive exact matching, no fuzzy match.
- **Rule duplication / coupling risk:** importing private helpers from `solar_import.py` would create fragile coupling. Mitigation: use the same validity rules as the spec and only reuse parsing logic through an agreed shared/public interface coordinated with the Validation Owner.
- **Coverage risk:** current NRW extract (~100k records) is not proven complete NRW coverage; outputs must be treated as available-data aggregates.
- **Deferred Germany scope:** interface should not block later addition of Germany when nationwide data exists.

## Migration Plan

1. Review/approve this draft OpenSpec change.
2. Confirm cleaned-data contract and any needed parsing-rule reuse/coordination with the Validation Owner (Fahim, Tasks 3.1/5.1) before implementation.
3. Add module/functions and focused tests; run `pytest -q` after each implementation task.
4. Do not archive the OpenSpec change without explicit user approval.

## Open Questions

- When nationwide data arrives later, should Germany mean “all cleaned records” or an explicit geographic filter? (Deferred; not part of this change.)
