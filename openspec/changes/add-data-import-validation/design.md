# Design

## Context

See `proposal.md` for the motivation and scope of this change.

The project uses Python 3, pandas, and pytest. Four MaStR CSV batches containing approximately 100,000 records are available locally. Raw source files must remain outside Git and must never be modified.

Completed Tasks 1.1–1.3 established `src/forecasting/solar_schema.py`, `src/forecasting/solar_import.py`, `LoadedBatch`, `load_solar_csv_batches`, and public interface stubs. Those completed task checkboxes remain unchanged. The current working tree consolidates remaining work into Tasks 2.1, 3.1, 4.1, 5.1, and 6.1.

The relevant behavioral requirements are defined in `specs/solar-data-import/spec.md`.

## Goals / Non-Goals

**Goals:**

- Provide reproducible CSV loading for one or more explicitly supplied MaStR CSV paths.
- Validate file structure for every loaded batch before any consolidation.
- Produce an unfiltered, auditable raw consolidated dataset when and only when all supplied batches pass structural validation.
- Provide non-mutating per-batch field validation and cross-batch duplicate detection with record-level locators.
- Produce a separate cleaned dataset using one fixed, agreed rule set and additive removal counts.
- Produce clear, JSON-serializable validation reports and store datasets and reports in their agreed separate locations.
- Keep interfaces and module structure small enough for parallel ownership without merge-heavy architecture.
- Verify behavior with straightforward controlled pytest fixtures.

**Non-Goals:**

- Regional aggregation for ENERVIE, NRW, or Germany.
- Monthly time-series generation, date/numeric type conversion for modeling, or forecasting model implementation and evaluation.
- ARIMA, Holt-Winters, backtesting, model comparison tables, forecast plots, or changes to Naive, Moving Average, and metrics implementations.
- Automatic correction or normalization of source cell values in stored datasets (whitespace stripping is used only for checking values, never written back).
- Deleting or filtering records during loading, record-level validation, or raw consolidation.
- Configurable cleaning policies, custom rule engines, CLI frameworks, intermediate output files, or per-batch report files.
- Thousands-separator parsing for capacity values.

## Ownership and Workflow Rules

Role labels used in `tasks.md`:

- **Import Owner**: responsibilities assigned to the CSV/import partner — CSV loading, structural validation, and raw CSV merging. Their later regional aggregation, monthly time-series preparation, ARIMA, backtesting, comparison-table, and plotting responsibilities are outside this change.
- **Validation Owner (Fahim)**: record-level validation, duplicate detection and reporting, fixed-rule invalid-record handling and cleaned dataset generation, validation reporting, and output storage. Fahim's Holt-Winters and existing Naive, Moving Average, and metrics responsibilities are outside this change.
- **Shared**: cross-owner interface freeze, integration orchestration, cross-review, independent verification, scenario-test traceability, documentation review, real-batch run review, and workflow follow-up.

Rules:

1. Tasks 1.1, 1.2, and 1.3 remain checked (`[x]`). Task 1.4 is a new uncompleted prerequisite, not a reopening of those tasks.
2. Each person works on one assigned task at a time, on separate Git branches if working concurrently. No branch is pushed without explicit user authorization.
3. Task 1.4 must be completed and reviewed before parallel owner streams begin so obsolete stub tests cannot block another owner's branch.
4. After Task 1.4 is reviewed and integrated, two sequential owner streams can run in parallel: Import Owner executes Task 2.1 then Task 4.1; Validation Owner executes Task 3.1 then Task 5.1 (so 5.1 can directly reuse helpers already implemented on the 3.1 stream). Shared Task 6.1 integrates only after both streams are reviewed and integrated.
5. Stage owners edit only the functions assigned to their tasks in `src/forecasting/solar_import.py` and add their own stage test files. Cross-interface changes require shared review and an OpenSpec update first.
6. `pytest -q` is run after every implementation task. Because 1.4 removes global `NotImplementedError` assertions and stage tests cover only that stage's functions, each stream remains green even while the other stream's functions are still stubs. Controlled unit and integration tests never require files in `data/raw/`.

## Architecture and Module Boundaries

Keep the implementation deliberately small:

- `src/forecasting/solar_schema.py`: existing required/optional column and observed-format constants only.
- `src/forecasting/solar_import.py`: all public import, validation, raw consolidation, cleaning, report, storage, and workflow functions plus a few private pure helper functions, organized with clear section comments. No new runtime modules, policy classes, custom exception classes, or dependency additions.
- `tests/test_solar_import.py`: public export/signature smoke tests only, updated in Task 1.4. It MUST NOT assert that functions raise `NotImplementedError`.
- Existing `tests/test_solar_import_loading.py` and `tests/test_solar_schema.py`: remain unchanged; completed Tasks 1.1 and 1.3 are already covered.
- New stage test files:
  - `tests/test_solar_structure.py` (Import Owner, Task 2.1)
  - `tests/test_solar_validation.py` (Validation Owner, Task 3.1)
  - `tests/test_solar_consolidation.py` (Import Owner, Task 4.1)
  - `tests/test_solar_reporting.py` (Validation Owner, Task 5.1: cleaning, report, storage, ignore rules)
  - `tests/test_solar_workflow.py` (Shared, Task 6.1: real cross-function integration on controlled fixtures)

Keeping one runtime module avoids premature abstraction and preserves imports from `forecasting.solar_import`. Private helpers (`_is_missing`, date parsing, capacity parsing) are shared inside that module so record validation and cleaning use identical rules.

## Workflow and Handoffs

### Structural success path

1. `load_solar_csv_batches(paths)` loads all explicitly supplied files in input order and returns `list[LoadedBatch]`. Loading or parsing errors propagate immediately with the file path; no file is silently skipped and no partial workflow output is written.
2. `validate_batch_schema` is called once for every loaded batch, without stopping after the first invalid schema.
3. Only if `all(result["valid"] for result in schema_results)`:
   - `consolidate_batches(batches, schema_results)` produces the raw consolidated DataFrame (Import Owner).
   - `[validate_record_quality(b) for b in batches]` produces per-batch field results and `validate_cross_batch_duplicates(batches)` produces cross-batch duplicate results (Validation Owner). These field checks are independent of raw concatenation after the structural gate.
   - `clean_consolidated_data(raw_consolidated)` produces the separate cleaned DataFrame and cleaning summary from the raw consolidated DataFrame (Validation Owner).
   - `build_validation_report(...)` constructs the complete report in memory (Validation Owner).
   - `write_validation_outputs(...)` writes `consolidated_raw.csv` and `cleaned.csv` to `processed_dir` and `validation_report.json` to `report_dir` (Validation Owner). The JSON report is written last, after both CSV datasets have been written.

### Structural failure path

1. Loading and schema validation still run for all supplied loadable batches so every batch has a structural result.
2. If any batch is structurally invalid:
   - do not call `consolidate_batches`, `validate_record_quality`, `validate_cross_batch_duplicates`, or `clean_consolidated_data`;
   - call `build_validation_report` with failure status and `None` for unexecuted results;
   - call `write_validation_outputs` with only the report and no DataFrames, writing only `results/reports/validation_report.json` (or `report_dir / "validation_report.json"` for that run);
   - return the failure report dictionary.

No consolidated or cleaned dataset is produced for a failed run. The workflow does not delete files left from earlier runs; a current failed report is unambiguous because `consolidated_record_count`, `consolidated_output_path`, and `cleaning.output_path` are `null`/`None`.

Pre-consolidation loading errors (missing/inaccessible file, decode error, parser error) raise their documented exceptions and do not write a report file. Mandatory failure-report generation applies to structural validation failures after input batches have been loaded.

## Decisions

### 1. Preserve the Completed Loading Contract

`LoadedBatch` and `load_solar_csv_batches` keep their completed Task 1.2/1.3 definitions:

```python
@dataclass(frozen=True)
class LoadedBatch:
    source_path: Path
    dataframe: pd.DataFrame

def load_solar_csv_batches(
    paths: Sequence[str | Path],
    *,
    encoding: str = OBSERVED_CSV_ENCODING,
    delimiter: str = OBSERVED_CSV_DELIMITER,
) -> list[LoadedBatch]: ...
```

Loading continues to use `dtype=str` and `keep_default_na=False`, preserving raw string values and adding no columns. Missing files raise `FileNotFoundError`, directory paths raise `IsADirectoryError`, permission/OS errors propagate with file context, and decode/parser/empty-file failures raise `ValueError` naming the file.

Observed format constants remain unchanged: UTF-8 with BOM (`utf-8-sig`), semicolon delimiter (`;`), `M/D/YYYY` dates, and German decimal comma examples. These guide parsing without coercing stored raw strings.

### 2. Structural Validation and All-or-Nothing Raw Consolidation

`validate_batch_schema` signature is unchanged:

```python
def validate_batch_schema(
    batch: LoadedBatch,
    *,
    required_columns: Sequence[str] = tuple(REQUIRED_COLUMNS),
) -> dict[str, Any]: ...
```

It returns exactly these JSON-native keys:

- `source_path`: `str(batch.source_path)`
- `valid`: `bool` — `True` iff `missing_required_columns` is empty
- `record_count`: `len(batch.dataframe)`
- `columns`: list of column names in their loaded order
- `missing_required_columns`: names from `required_columns` absent from `batch.dataframe.columns`, in `required_columns` order
- `additional_columns`: columns in `batch.dataframe.columns` not in `required_columns`, in batch order (including the important optional columns when present)

Structural compatibility therefore has one concrete operational meaning: required columns must be present in a parseable tabular CSV. Extra columns and column order differences never invalidate a batch. Parse failures are input-loading `ValueError`s, avoiding an ambiguous second "incompatible schema" category. Validation does not mutate `batch` or its DataFrame.

`consolidate_batches` signature is unchanged:

```python
def consolidate_batches(
    batches: Sequence[LoadedBatch],
    schema_results: Sequence[Mapping[str, Any]],
) -> pd.DataFrame: ...
```

Rules:

- Before concatenation, require `len(schema_results) == len(batches)` and require `schema_results[i]["source_path"] == str(batches[i].source_path)` for each position. Otherwise raise `ValueError`.
- Require each `valid` value to be `True`; if any is `False` (or not boolean `True`), raise `ValueError` listing the invalid source paths and their `missing_required_columns` before concatenation.
- Raise ordinary `ValueError`; no custom exception class is needed. `consolidate_batches` never writes files and never builds a report itself.
- On success, concatenate with `pd.concat(..., ignore_index=True, sort=False)` semantics:
  - input batch order and within-batch row order are preserved;
  - column order is first batch columns followed by previously unseen additional columns in input encounter order;
  - all source/additional columns are preserved;
  - cells where an additional column was absent from a batch contain standard pandas missing values detectable by `pd.isna`;
  - no rows, duplicate IDs, missing values, or invalid values are removed or altered;
  - input DataFrames are not mutated.

"All-or-nothing" replaces the ambiguous term "fail-fast": schema checks run for all batches, and consolidation either includes all supplied batches or fails completely.

### 3. Non-Mutating Record Validation and Cross-Batch Duplicates

Missing-value definition shared by all field checks and source missing-value counts:

- a value is missing if `pd.isna(value)` is true or `str(value).strip()` is empty;
- for non-missing text values, use `text = str(value).strip()` for validation/parsing only.

`validate_record_quality` signature is unchanged:

```python
def validate_record_quality(batch: LoadedBatch) -> dict[str, Any]
```

It validates only non-duplicate field issues (duplicates belong to `validate_cross_batch_duplicates` so they are never double-counted). It is called on batches with the required record columns present (in the workflow, after the structural gate).

Return value:

- `source_path`: `str(batch.source_path)`
- `record_count`: integer row count
- `valid`: boolean `True` iff all five `issue_counts` values are zero
- `issue_counts`: dictionary with exactly these five integer keys:
  - `missing_identifier`
  - `missing_date`
  - `invalid_date`
  - `missing_capacity`
  - `invalid_capacity`
- `affected_records`: list with one entry per failed field check (a row failing two fields appears twice) containing:
  - `source_path`: `str(batch.source_path)`
  - `row_index`: 0-based positional index (`0` to `len(batch.dataframe) - 1`), not a potentially non-unique DataFrame index label
  - `identifier`: source identifier string (or `None` if missing)
  - `field`: exact source column name (`MaStR-Nr. der Einheit`, `Inbetriebnahmedatum der Einheit`, or `Nettonennleistung der Einheit`)
  - `reason`: one of the five keys above
  - `value`: offending raw value converted to `str`, or `None` when missing

Date rule:

- Require `text` to match `^\d{1,2}/\d{1,2}/\d{4}$` and parse with `datetime.strptime(text, "%m/%d/%Y").date()`, catching `ValueError` (one- or two-digit month/day, four-digit year, `/` separators, calendar-valid date; no trailing characters).
- Missing date → `missing_date`; non-missing unparsable date → `invalid_date`.

Capacity rule:

- Match `text` against `^\d+(?:[.,]\d+)?$` and convert by replacing `,` with `.` and calling `float`.
- Accept only when syntactically matched, `math.isfinite(value)` is `True`, and `value > 0`.
- Accepted examples: `15`, `9,7`, `1,98`, `9.7`. Rejected examples include `0`, `0,0`, `-1`, `abc`, `NaN`, `inf`, `1.234,56`, `1,234.5`, and `.5`.
- Missing capacity → `missing_capacity`; any non-missing failure (including zero and negative capacity) → `invalid_capacity`.

Add one cross-batch function owned by Fahim:

```python
def validate_cross_batch_duplicates(
    batches: Sequence[LoadedBatch],
) -> dict[str, Any]: ...
```

Rules:

- Normalize candidate keys with `text = str(value).strip()` only for non-missing IDs. Missing IDs are reported by `validate_record_quality`, not treated as one duplicate group.
- Compare IDs case-sensitively after whitespace trimming, without modifying source strings.
- Preserve group order by first occurrence in supplied batch/row order and record order within groups by input position.

Return dictionary:

- `duplicate_identifier_count`: number of distinct non-missing normalized IDs occurring two or more times
- `excess_duplicate_record_count`: sum of `occurrence_count - 1` over those duplicated IDs (number of subsequent occurrences)
- `affected_records`: flat list containing every occurrence of each duplicated ID (so both the first kept candidate and subsequent duplicates can be inspected), each with:
  - `identifier`: normalized identifier string
  - `source_path`: `str(batch.source_path)`
  - `row_index`: 0-based positional row index within its source batch
  - `occurrence_count`: total occurrences of that normalized ID across `batches`

Neither function mutates its inputs or deletes records.

### 4. Fixed-Rule Cleaning, Separate from Raw Consolidation

No `CleaningPolicy` class or policy parameter is needed because the project rules are fixed and agreed.

```python
def clean_consolidated_data(
    consolidated: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]: ...
```

The function requires the three record columns to be present (guaranteed by upstream structural validation) and uses the exact same missing/date/capacity helpers as `validate_record_quality`.

Apply six sequential removal masks in this exact order on a working positional row index. Once removed, a row is not considered again:

1. `missing_identifier`: remove missing IDs.
2. `missing_date`: remove missing dates among remaining rows.
3. `invalid_date`: remove invalid (non-missing) dates among remaining rows.
4. `missing_capacity`: remove missing capacities among remaining rows.
5. `invalid_capacity`: remove invalid (non-missing, including zero or negative) capacities among remaining rows.
6. `duplicate_identifier`: among rows that remain after the field-removal stages, identify non-missing whitespace-stripped IDs already seen and remove every later occurrence after the first surviving occurrence (`keep_first` in consolidated/input order). Missing IDs are never candidates for this stage because they were already removed.

Return `(cleaned_dataframe, cleaning_summary)` where:

- `cleaned_dataframe` is a new DataFrame containing only retained rows, with original columns in original order and `reset_index(drop=True)`; source strings are never replaced by stripped/parsed values. Retained source order is preserved.
- `cleaning_summary` is JSON-native and contains exactly:
  - `duplicate_handling`: `"keep_first"`
  - `input_record_count`: `len(consolidated)`
  - `output_record_count`: `len(cleaned_dataframe)`
  - `removed_record_count`: `input_record_count - output_record_count`
  - `removal_counts`: integer dictionary with exactly the six keys above in stage order

Required invariants:

- `input_record_count == output_record_count + removed_record_count`
- `sum(removal_counts.values()) == removed_record_count`
- `removal_counts["duplicate_identifier"]` is less than or equal to `excess_duplicate_record_count` from cross-batch duplicate validation on the same ordered input batches. It may be smaller because duplicates whose occurrences were removed by field-removal stages (or that never reached the duplicate stage as surviving valid records) are not counted as `duplicate_identifier` removals.
- Every retained row has a non-missing ID, valid date, and finite positive capacity, and no normalized non-missing ID occurs more than once in `cleaned_dataframe`.

Why validation issue counts and removal counts can differ: validation counts every field problem and every raw duplicate occurrence in the original data (non-exclusively), whereas cleaning removes field-invalid rows first and then applies `keep_first` only among remaining valid rows, assigning each removed row to only its first failing stage. Documentation and report interpretation must explain this distinction.

### 5. Deterministic CSV Output Formats and Minimal File Set

Default paths (overridable only as whole output directories in `run_import_workflow`, or explicit paths in lower-level storage calls for tests):

- Raw consolidated dataset: `data/processed/consolidated_raw.csv`
- Cleaned dataset: `data/processed/cleaned.csv`
- Validation report: `results/reports/validation_report.json`

CSV writer settings for both DataFrames:

- `sep=";"`
- `encoding="utf-8-sig"`
- `index=False`

Because raw values remain strings, German decimal strings such as `"9,7"` round-trip unchanged under semicolon delimiter. Padding missing values from absent optional columns write as empty fields and are read back as `""` by `load_solar_csv_batches`.

No `data/interim/` files, per-batch CSVs, separate issue CSVs, cleaning sidecar files, or temporary permanent artifacts are created. Parent directories are created with `mkdir(parents=True, exist_ok=True)`. Existing output files with the same three names may be overwritten by a later successful run; unrelated existing files are never deleted.

### 6. Simple Report Contract

`build_validation_report` keeps its first three positional parameters and existing keyword-only parameters, adding only optional keyword-only inputs needed for cross-batch duplicates, cleaning, failure detail, and output paths:

```python
def build_validation_report(
    batches: Sequence[LoadedBatch],
    schema_results: Sequence[Mapping[str, Any]],
    record_results: Sequence[Mapping[str, Any]] | None,
    *,
    consolidation_status: str,
    consolidated_record_count: int | None = None,
    duplicate_result: Mapping[str, Any] | None = None,
    cleaning_summary: Mapping[str, Any] | None = None,
    failure_reason: str | None = None,
    consolidated_output_path: str | Path | None = None,
    cleaned_output_path: str | Path | None = None,
) -> dict[str, Any]: ...
```

Consistency validation (raise `ValueError` on contradictory inputs rather than emitting a misleading report):

- Always require `len(schema_results) == len(batches)` with matching `source_path` strings and `consolidation_status` in `{"succeeded", "failed_structural_validation"}`.
- On `"succeeded"`: require `record_results` with length/source paths matching `batches`, non-`None` `duplicate_result` and `cleaning_summary`, `consolidated_record_count == sum(len(b.dataframe) for b in batches)`, non-`None` `consolidated_output_path` and `cleaned_output_path`, and `failure_reason is None`. Also verify cleaning input count equals consolidated count and cleaning reconciliation identities hold.
- On `"failed_structural_validation"`: require `record_results is None`, `duplicate_result is None`, `cleaning_summary is None`, `consolidated_record_count is None`, both dataset output paths `None`, and a non-empty `failure_reason` string.

Top-level report structure (exactly these ten keys):

1. `required_columns`: `list(REQUIRED_COLUMNS)`
2. `batches`: list in input order, one entry per supplied batch:
   - `file_name`: `batch.source_path.name`
   - `source_path`: `str(batch.source_path)`
   - `record_count`: `len(batch.dataframe)`
   - `columns`: `list(batch.dataframe.columns)`
   - `missing_required_columns`: from schema result
   - `additional_columns`: from schema result
   - `schema_valid`: from schema result `valid`
   - `record_quality`:
     - always includes `missing_value_counts`: dictionary over that source batch's own `columns`, counting missing values per the shared missing definition (so absent-column alignment padding is never counted as source missing data)
     - when `consolidation_status == "succeeded"`: `status: "completed"`, `valid` from `record_results[i]["valid"]`, `issue_counts` from that result, and `affected_records` from that result (each issue already includes `source_path`)
     - when failed: `status: "not_run"`, `valid: None`, `issue_counts: None`, `affected_records: None` (`missing_value_counts` is still the directly observable raw source count)
3. `total_imported_record_count`: `sum(len(b.dataframe) for b in batches)` (present and meaningful on both success and failure)
4. `consolidation_status`: `"succeeded"` or `"failed_structural_validation"`
5. `consolidated_record_count`: integer equal to `total_imported_record_count` on success; `None` on failure
6. `consolidated_output_path`: `str(Path(consolidated_output_path))` on success; `None` on failure
7. `failure_reason`: `None` on success; non-empty explanatory string on failure (lists invalid file names/paths and missing columns)
8. `duplicate_validation`:
   - on success: `status: "completed"`, `duplicate_identifier_count`, `excess_duplicate_record_count`, `affected_records` from `duplicate_result`
   - on failure: `status: "not_run"`, all three domain values `None`
9. `date_coverage`:
   - computed over valid commissioning dates in the loaded/raw input before cleaning; `scope: "raw_input_commissioning_dates"`
   - on success: `status: "completed"`, `scope`, `min_date` and `max_date` formatted `"YYYY-MM-DD"` (or `None` if no valid dates exist), `valid_date_count`, and `missing_or_invalid_date_count` (`total_imported_record_count - valid_date_count`)
   - on failure: `status: "not_run"`, `scope`, and `min_date`, `max_date`, `valid_date_count`, `missing_or_invalid_date_count` all `None`
10. `cleaning`:
    - on success: `status: "completed"`, all `cleaning_summary` keys, and `output_path` set to `str(Path(cleaned_output_path))`
    - on failure: `status: "not_run"`, `duplicate_handling: "keep_first"`, `input_record_count: None`, `output_record_count: None`, `removed_record_count: None`, `removal_counts: None`, and `output_path: None`

Do not mutate the caller's `record_results` or their nested dictionaries while building the report.

All values must be native JSON types (`Path` → `str`, NumPy integer/boolean → `int`/`bool`, missing dates → `None`). Tests MUST verify `json.dumps(report, allow_nan=False)` succeeds for both success and failure reports and that reading the written JSON file reproduces the returned report.

### 7. Output Storage Function

Add one Fahim-owned storage function:

```python
def write_validation_outputs(
    report: Mapping[str, Any],
    report_path: str | Path,
    *,
    consolidated: pd.DataFrame | None = None,
    cleaned: pd.DataFrame | None = None,
    consolidated_path: str | Path | None = None,
    cleaned_path: str | Path | None = None,
) -> None: ...
```

Behavior:

- For `report["consolidation_status"] == "succeeded"`: require both DataFrames and both dataset paths to be non-`None` and matching `report["consolidated_output_path"]` and `report["cleaning"]["output_path"]` after `str(Path(...))` conversion; otherwise raise `ValueError` before writing. Write the two CSVs with the specified CSV settings and write the JSON report last with `encoding="utf-8"`, `indent=2`, `allow_nan=False`.
- For `report["consolidation_status"] == "failed_structural_validation"`: require `consolidated is None`, `cleaned is None`, `consolidated_path is None`, and `cleaned_path is None`; otherwise raise `ValueError`. Write only `report_path` with JSON settings above.
- Never write to `data/raw/`; callers choose `processed_dir` and `report_dir` outside `data/raw/`. Storage tests use `tmp_path` exclusively.

### 8. Git Ignore Rules

Fahim updates `.gitignore` in Task 5.1 so these directories are all ignored while keeping `data/raw/` ignored:

```gitignore
data/raw/
data/interim/
data/processed/
results/reports/
```

No generated datasets or generated validation reports are committed. Tests check representative relative paths with read-only `git check-ignore` against the repository root and do not create files in the real data/results directories.

### 9. Minimal Shared Orchestration API

Add one thin shared function in `solar_import.py` (stub created in Task 1.4, implemented in Task 6.1):

```python
def run_import_workflow(
    paths: Sequence[str | Path],
    *,
    processed_dir: str | Path = Path("data/processed"),
    report_dir: str | Path = Path("results/reports"),
) -> dict[str, Any]: ...
```

No CLI framework and no `CleaningPolicy` argument are needed. Documented execution uses this Python function directly. Default CSV parsing uses `load_solar_csv_batches` defaults. The function composes only the public stage functions above in the order defined in Workflow and Handoffs, returning the report dictionary it wrote to JSON.

Callers control duplicate priority through the explicit `paths` order: earlier path in `paths` comes earlier in raw consolidation and therefore wins `keep_first`. This behavior must be stated in `README.md`.

### 10. Task 1.4 Interface Test Reset and Ownership-Safe Parallel Work

Current `tests/test_solar_import.py` checks exact parameter lists and asserts all stubs raise `NotImplementedError`. If left unchanged, implementing Task 2.1 alone would fail `pytest -q`.

In Task 1.4:

- Add stubs for `validate_cross_batch_duplicates`, `clean_consolidated_data`, `write_validation_outputs`, and `run_import_workflow` with the exact signatures above (each stub raises `NotImplementedError` until its assigned task).
- Extend `build_validation_report` signature stub exactly as specified above; keep the other existing signatures and `LoadedBatch` unchanged.
- Update `tests/test_solar_import.py` to test callable exports and expected final parameter names/defaults for this frozen API, and remove `test_interface_stubs_raise_not_implemented_error`.
- Do not add behavioral tests for unimplemented functions in Task 1.4. Behavioral tests are added only by the stage task implementing that function.
- Leave `LoadedBatch` tests and Task 1.3 loading tests unchanged and passing. Leave Tasks 1.1–1.3 `[x]` lines unchanged.

This makes Task 2.1 independently completable with a passing `pytest -q` before Task 3.1, 4.1, 5.1, or 6.1 is implemented.

### 11. Automated Testing and Scenario Traceability

All automated tests use small local fixtures created with `tmp_path` (or controlled DataFrames) and hand-known expected values. Tests must never require `data/raw/` files or write to real `data/processed/` or `results/reports/` directories.

Requirement ownership and primary test files:

| Specification requirement | Responsible task(s) | Test file(s) |
| :--- | :--- | :--- |
| Import Multiple CSV Batches | 1.3 (completed loading) + 6.1 end-to-end loading-error check | Existing `tests/test_solar_import_loading.py` + `tests/test_solar_workflow.py` |
| Validate Required Columns | 2.1 (Import Owner) | `tests/test_solar_structure.py` |
| Validate Batch Schema Consistency | 2.1 (Import Owner) | `tests/test_solar_structure.py` |
| Validate Installation Identifiers | 3.1 (Validation Owner / Fahim) | `tests/test_solar_validation.py` |
| Validate Commissioning Dates | 3.1 (Validation Owner / Fahim) | `tests/test_solar_validation.py` |
| Validate Installed Capacity | 3.1 (Validation Owner / Fahim) | `tests/test_solar_validation.py` |
| Merge Validated CSV Batches | 4.1 (Import Owner) | `tests/test_solar_consolidation.py` |
| Generate Cleaned Solar Dataset | 5.1 (Validation Owner / Fahim) | `tests/test_solar_reporting.py` |
| Generate Data Validation Reports | 5.1 (Validation Owner / Fahim) + 6.1 integration | `tests/test_solar_reporting.py` + `tests/test_solar_workflow.py` |
| Preserve Original Source Data | 5.1 (Validation Owner / Fahim) + 6.1 integration | `tests/test_solar_reporting.py` + `tests/test_solar_workflow.py` |

Cross-cutting expectations:

- Existing loading tests cover multiple valid, single valid, missing/inaccessible, and parser/decoding failure cases without modifying Task 1.3 checkboxes or test logic. Task 6.1 additionally tests workflow loading-error propagation with no dataset outputs.
- Validation tests cover cross-batch duplicates, whitespace-only values, zero/negative capacities, integer/decimal comma/decimal point valid values, mixed/thousands separators, and non-mutation.
- Raw merge tests cover repeated IDs retained, source values unmodified, deterministic column union, `pd.isna` alignment padding, and all-or-nothing `ValueError` cases.
- Reporting tests cover overlapping field issues (sequential reason assignment), exact count reconciliation, input-order `keep_first` after field-invalid rows are removed, duplicate-removal count consistent with raw excess duplicates after accounting for field-invalid duplicate occurrences, source missing counts versus alignment padding, report path consistency checks, `json.dumps(..., allow_nan=False)`, failure report writing with zero dataset writes, round-trip CSV reads, source byte/mtime preservation, and `git check-ignore`.
- End-to-end tests call real public functions (not mocks of stage logic) on controlled CSVs to verify full success, structural failure with only failure JSON written, loading-error propagation without outputs, and documented `run_import_workflow` usage on `tmp_path`.

During Task 6.1, add a reviewed scenario-to-test table (in this section or the README development section) listing every scenario title and its concrete pytest node ID(s). Prefer reviewing real behavioral test mappings over adding a brittle pytest test that only searches for scenario strings. Run full `pytest -q` after every task.

### 12. Real-Batch Verification Under Approved Task 6.1

Only after OpenSpec changes are approved and implementation tasks are complete, Shared Task 6.1 explicitly authorizes read-only execution against the available local MaStR batches in `data/raw/`:

- Select the explicit list of input CSV paths in a documented order (that order defines `keep_first` among records that remain valid after field-removal cleaning).
- Call `run_import_workflow` with default `data/processed` and `results/reports` directories (both Git-ignored).
- Confirm raw files' bytes/mtimes are unchanged, raw consolidated row count equals the sum of input row counts, cleaned counts reconcile, duplicate-removal count is consistent with cross-batch excess duplicate count after field-invalid duplicate occurrences are accounted for, and output CSVs load back with expected counts.
- Record summary counts, cleaning rules, and notable findings in review/project notes without committing raw files, datasets, or validation reports.
- This real-data check is a manual execution step documented in Task 6.1, not a required pytest test that fails on machines without the local MaStR files.

## Risks / Trade-offs

- **Overlapping historical batches may repeat IDs intentionally or represent snapshots** → Raw consolidation preserves all rows for audit; cleaning's explicit `keep_first` rule (applied after field-invalid rows are removed) and documented input path order make retention deterministic and visible.
- **A first duplicate occurrence is invalid but a later one is valid** → This is handled by the agreed order (field-invalid removals first, then `keep_first` among remaining valid records). The invalid first occurrence is removed as a field issue, and the later valid occurrence remains eligible and is kept unless a still-earlier valid occurrence exists. This is documented and tested explicitly; raw consolidated data retains every record for review.
- **Validation issue counts do not sum to cleaning removals** → Expected because validation issues overlap and are measured before deduplication/cleaning. Cleaning's six exclusive `removal_counts` reconcile exactly to unique removed rows; `duplicate_identifier` removals may be smaller than raw excess duplicate occurrences when some duplicate occurrences were already removed as field-invalid.
- **Additional columns differ between batches** → Union alignment pads absent optional cells with pandas missing values; raw source missing-value counts are computed per original batch to avoid counting alignment padding as source missing data.
- **Locale-specific capacity strings may be ambiguous** → Only digits with an optional single comma or decimal point are accepted; thousands separators, zero, and negative values are explicitly invalid.
- **Large validation reports with many affected records** → Issues are compact locator dictionaries; no duplicate sidecar issue files are generated, keeping outputs to one report and two CSV datasets on success.
- **Stale files from earlier runs exist after a failed run** → Failed runs write no datasets and report `null` dataset counts/paths; documentation states existing prior outputs are not deleted and must not be confused with the current run.
- **Both partners editing one Python module causes merge conflicts** → Freeze interfaces in Task 1.4, assign disjoint functions and separate test files per stage, integrate frequently, and cross-review.
- **Generated files enter Git accidentally** → Add and test ignore rules for `data/raw/`, `data/interim/`, `data/processed/`, and `results/reports/` in Task 5.1.

## Migration Plan

1. Review and approve the revised OpenSpec proposal, design, spec delta, and task ownership before implementation.
2. Complete Shared Task 1.4 interface/stub/test adjustments while keeping Tasks 1.1–1.3 checked; run `pytest -q`.
3. After 1.4 is integrated, run two sequential cross-reviewed owner streams in parallel: Import Owner implements 2.1 then 4.1, and Validation Owner implements 3.1 then 5.1. Each task updates only its assigned functions/test files (plus `.gitignore` in 5.1) and passes `pytest -q`; integrate both streams after review.
4. Complete Shared Task 6.1 orchestration, controlled end-to-end tests, scenario-to-test matrix, documentation, cross-review, and full `pytest -q`.
5. Run approved Task 6.1 real-batch verification read-only on source files, inspect reports and counts, and keep generated files Git-ignored and uncommitted.
6. Archive only after explicit user approval and after archived specifications are verified against implemented behavior.

**Rollback strategy:**

Original source CSVs are never modified. Runtime changes are confined to `solar_import.py` and new stage tests/documentation. Generated files in `data/processed/` and `results/reports/` can be regenerated from raw source files and an approved run configuration (explicit input path order).

## Implementation Notes

- Do not modify `data/raw/` or read `.env` contents. Raw data reads are limited to what is explicitly required by approved OpenSpec tasks (Tasks 1.1 already completed and Task 6.1 real-batch verification).
- Never commit raw CSVs, generated CSVs, or generated JSON reports.
- Keep helper functions private and pure where practical; avoid class hierarchies, registries, policy configuration objects, and multi-module frameworks.
- Never push to a remote repository without explicit user authorization.
