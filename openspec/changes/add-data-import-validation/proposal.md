# Proposal

## Why

The project currently lacks a structured and reproducible process for importing, organizing, and validating public MaStR solar PV data. A reliable data import and validation capability is needed before the dataset can be used for regional analysis, monthly aggregation, and forecasting.

The initial dataset consists of four CSV batches containing approximately 100,000 records from Nordrhein-Westfalen. The import process must also support additional historical data batches in the future without requiring changes to the overall workflow.

## What Changes

- Introduce a structured import process for one or more explicitly provided MaStR solar PV CSV files.
- Validate required columns and schema compatibility before any batch consolidation.
- Combine all supplied batches into a raw consolidated dataset only when every batch passes structural validation, preserving original source files, all source columns, and all imported records.
- Validate MaStR installation identifiers, commissioning dates, and installed capacities without modifying records during validation or raw merging.
- Detect missing, duplicate, and invalid values with enough information to identify affected batches and records, including duplicates across batches.
- Generate a separate cleaned dataset from the raw consolidated dataset using fixed, agreed rules: first remove records with missing or invalid IDs, commissioning dates, or capacities (zero and negative capacities are invalid), then apply a `keep_first` duplicate policy in input order among the remaining valid records for each non-missing MaStR ID.
- Report duplicate counts and handling rules, additive removal counts per cleaning reason, raw-versus-cleaned record reconciliation, source missing values, and commissioning-date coverage.
- Store raw consolidated and cleaned CSV datasets in `data/processed/` (or an explicitly passed processed directory) and store the JSON validation report in `results/reports/` (or an explicitly passed report directory). Do not generate interim or per-batch output files.
- Always write a JSON validation report when structural validation prevents consolidation, while producing no raw consolidated or cleaned dataset for that run.
- Keep `data/raw/` read-only and exclude raw, intermediate, processed, and generated report outputs from Git.
- Support additional historical CSV batches through the same explicit input-path workflow.

## Capabilities

### New Capabilities

- `solar-data-import`: Provides structured CSV importing, schema validation, all-or-nothing raw batch consolidation, non-mutating record-level validation, fixed-rule cleaned dataset generation, validation reporting, and separated output storage for MaStR solar PV CSV datasets.

### Modified Capabilities

None.

## Impact

- **Code:** Import, validation, cleaning, reporting, and workflow functions in the existing `src/forecasting/solar_import.py`, using schema and format constants from `src/forecasting/solar_schema.py`. No additional runtime modules or dependencies are required.
- **Tests:** Automated tests under `tests/`, using small controlled fixtures for loading, structural validation, record-level and cross-batch duplicate validation, raw consolidation, cleaning, reporting, storage, and end-to-end integration.
- **Specifications:** A new capability specification at `openspec/specs/solar-data-import/spec.md` after archival.
- **Data:** Reads locally stored MaStR CSV files under `data/raw/` without modifying them. Original source files and locally generated datasets must never be committed to Git.
- **Output:** On a structurally successful run, the workflow writes exactly three final files by default: `data/processed/consolidated_raw.csv`, `data/processed/cleaned.csv`, and `results/reports/validation_report.json`. On structural validation failure, it writes only `results/reports/validation_report.json` for that run.
- **Dependencies:** Uses the existing Python standard library, pandas, and pytest environment. No additional dependencies are justified.
- **Existing functionality:** No changes to existing Naive, Moving Average, or metrics implementations or to other forecasting functionality.
- **Scope limitation:** This change covers CSV import, validation, raw consolidation, fixed-rule cleaning, reporting, and storage only. Regional aggregation, monthly time-series generation, ARIMA, backtesting, model comparison, forecast plots, and forecasting model implementation remain outside its scope. Downstream monthly time-series preparation will consume the cleaned dataset.
