# Proposal

## Why

The project currently lacks a structured and reproducible process for importing, organizing, and validating public MaStR solar PV data. A reliable data import and validation capability is needed before the dataset can be used for regional analysis, monthly aggregation, and forecasting.

The initial dataset consists of four CSV batches containing approximately 100,000 records from Nordrhein-Westfalen. The import process must also support additional historical data batches in the future without requiring changes to the overall workflow.

## What Changes

- Introduce a structured import process for one or more MaStR solar PV CSV files.
- Validate the required columns and ensure consistent schemas across input batches.
- Combine multiple CSV batches into a single dataset while preserving the original source files.
- Validate MaStR installation identifiers and detect missing or duplicate IDs.
- Validate commissioning dates and installed capacity values.
- Identify missing, invalid, or inconsistent data without silently removing records.
- Generate a validation report containing record counts, schema information, duplicate checks, missing values, invalid values, and relevant data coverage information.
- Store intermediate and processed datasets separately from the original raw CSV files.
- Support additional historical CSV batches through the same import workflow.

## Capabilities

### New Capabilities

- `solar-data-import`: Provides structured importing, schema validation, batch merging, data integrity checks, and validation reporting for MaStR solar PV CSV datasets.

### Modified Capabilities

None.

## Impact

- **Code:** New data import and validation functionality under `src/`.
- **Tests:** Automated tests under `tests/` covering CSV import, schema consistency, identifier validation, date validation, capacity validation, and batch merging.
- **Specifications:** A new capability specification at `openspec/specs/solar-data-import/spec.md`.
- **Data:** Uses locally stored MaStR CSV files under `data/raw/`. Original source files must remain unchanged and must never be committed to Git.
- **Output:** Merged datasets and validation reports will be stored under appropriate `data/interim/` and `data/processed/` directories.
- **Dependencies:** Uses the existing Python, pandas, and pytest environment unless additional dependencies are justified.
- **Existing functionality:** No changes to the existing forecasting implementations.
- **Scope limitation:** This change covers data import and validation only. Regional aggregation, monthly time-series generation, and forecasting are outside its scope.
