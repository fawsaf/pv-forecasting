# Tasks (Draft)

## Ownership

- **Import Owner (this stream):** ENERVIE/NRW regional aggregation and monthly time-series preparation implementation and tests.
- **Validation Owner (Fahim, dependency):** `add-data-import-validation` Task 3.1 (record-level validation + established date/capacity validity rules) and Task 5.1 (cleaned dataset generation/report/storage). This change consumes that cleaned-data contract.
- **Shared:** interface/spec review, cross-review, and final verification.

Rules:
- No code changes without an approved OpenSpec change.
- Work on one task at a time.
- Do not modify unrelated existing functionality.
- Run `pytest -q` after every implementation task.
- Never modify or commit `data/raw/`; never commit generated datasets.

## 1. Interface and Contract Alignment

- [x] 1.1 Confirm cleaned-input contract and parsing-rule coordination (Owner: Import Owner, review: Shared/Validation Owner/Fahim). Review the cleaned dataset contract and the date/capacity validity rules established by `openspec/changes/add-data-import-validation/specs/solar-data-import/spec.md`; align this change to those same rules; do not depend on private helper functions from another module without an agreed interface; if shared/public parsing helper reuse is needed, document and agree the interface with the Validation Owner before implementation; keep the public API limited to the three proposed DataFrame-returning functions for `enervie`/`nrw` only (`filter_enervie_records`, `filter_nrw_records`, `build_monthly_installation_timeseries`); add/adjust interface-level tests for signatures/docstrings; run `pytest -q`.

## 2. ENERVIE and NRW Regional Filtering

- [x] 2.1 Implement ENERVIE filtering (Owner: Import Owner). Add deterministic filtering for the 13 approved municipalities (`Hagen`, `Lüdenscheid`, `Altena`, `Plettenberg`, `Halver`, `Kierspe`, `Schalksmühle`, `Herscheid`, `Meinerzhagen`, `Hemer`, `Werdohl`, `Herdecke`, `Schwerte`) using `Gemeinde` with trimmed, case-insensitive exact matching; do not use fuzzy matching or invent municipality codes; raise clear `ValueError` when `Gemeinde` is missing; verify with focused pytest fixtures for matches, whitespace/case handling, non-ENERVIE exclusions, missing-column error, and no input mutation; run `pytest -q`.
- [x] 2.2 Implement NRW filtering (Owner: Import Owner). Add deterministic NRW filtering using `Bundesland` matching `Nordrhein-Westfalen` with surrounding-whitespace tolerance for comparison; raise clear `ValueError` when `Bundesland` is missing; verify with focused pytest fixtures for NRW selection, non-NRW exclusion, whitespace handling, and no input mutation; run `pytest -q`.

## 3. Monthly Time-Series Preparation

- [x] 3.1 Implement monthly aggregation for supported regions (Owner: Import Owner). Use `Inbetriebnahmedatum der Einheit` as commissioning-date basis (same validity rule as data-import validation spec), group by month start (datetime = first day of month), compute `newly_commissioned_installations` (integer count) and `newly_commissioned_capacity_kw` (numeric float sum of parsed `Nettonennleistung der Einheit`), sort chronologically/deterministically, and fill missing months with zeros between min/max observed month for each region; return an empty DataFrame with the correct schema and dtypes for an empty supported-region result; verify with focused pytest fixtures including hand-calculated counts/sums, commissioning-date grouping, decimal-comma capacities, zero-month filling, empty result, deterministic output, and dtype assertions; run `pytest -q`.
- [x] 3.2 Implement invalid-input handling (Owner: Import Owner). Keep the public API limited to the three proposed functions and DataFrame-only (no CSV/file writing, no composition helper, no Germany function/special-case handling); raise `ValueError` for missing required columns or invalid date/capacity values with row/column context and do not silently discard invalid records; verify with focused pytest fixtures for missing-column errors, invalid-date/capacity errors, and no input mutation; run `pytest -q`.

## 4. Documentation and Verification

- [x] 4.1 Document usage and scope limits (Owner: Shared/Import Owner). Update README/docs with the three-function DataFrame API, required cleaned input, ENERVIE 13-municipality `Gemeinde` rule, NRW `Bundesland` rule, `enervie`/`nrw` labels, commissioning-date basis, kW capacity basis, explicit output dtypes, zero-month filling, empty-result behavior, Germany deferral, Validation Owner coordination note for parsing-rule reuse, and “available records only / not complete NRW coverage” caveat; include a small pytest-backed documentation/example check where practical; run `pytest -q`.
- [x] 4.2 End-to-end fixture verification (Owner: Shared). Add an integration-style pytest test that starts from a cleaned-like fixture (aligned to the `add-data-import-validation` cleaned-data contract), produces `enervie` and `nrw` monthly time series via the three public functions, and asserts hand-calculated counts/capacity/month filling, dtypes, and deterministic output; confirm no changes to existing forecasting/import tests and run full `pytest -q`.

## Dependencies / Sequencing

- Task 1.1 depends on reviewed/approved OpenSpec requirements and on the cleaned-data/validity-rule contract from `add-data-import-validation` (Fahim Tasks 3.1 and 5.1). Coordinate with Validation Owner before depending on any non-private shared parsing interface.
- Tasks 2.1 and 2.2 can be implemented after Task 1.1 contract confirmation; they may run in sequence on one branch (same module area).
- Task 3.1 depends on Task 1.1 and can reuse filtering outputs.
- Task 3.2 depends on Tasks 2.1, 2.2, and 3.1.
- Task 4.1 depends on finalized public interface from Tasks 2.x/3.x.
- Task 4.2 depends on Tasks 2.x/3.x and should be run before requesting review/archive approval.

## External/Blocked Dependencies

- Fahim `add-data-import-validation` Task 3.1: established date/capacity validity rules (and any agreed shared/public parsing interface, if created).
- Fahim `add-data-import-validation` Task 5.1: cleaned dataset generation/storage/reporting; provides the intended cleaned input contract.
- Nationwide Germany dataset (not available): blocks Germany-wide aggregation; Germany remains deferred and out of this change.
