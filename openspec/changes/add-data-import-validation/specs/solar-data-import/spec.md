# Spec Delta

## Purpose

Provides a reliable and reproducible process for importing, structurally validating, raw-consolidating, record-validating, cleaning, and reporting on MaStR solar PV CSV datasets. It keeps unfiltered raw consolidation separate from rule-based cleaned output and prepares the cleaned dataset for downstream regional analysis and forecasting.

## ADDED Requirements

### Requirement: Import Multiple CSV Batches

The system SHALL import one or more MaStR solar PV CSV files in explicitly supplied path order while preserving raw string values without type conversion or missing-value coercion.

#### Scenario: Import multiple valid CSV batches
- **WHEN** multiple valid MaStR CSV files are provided as input
- **THEN** the system SHALL read all provided batches in the supplied order and make their records available for validation and merging

#### Scenario: Import a single valid CSV batch
- **WHEN** one valid MaStR CSV file is provided
- **THEN** the system SHALL import its records without requiring additional batches

#### Scenario: Input file does not exist
- **WHEN** an input CSV file cannot be found or accessed
- **THEN** the system SHALL raise a path-specific file error and SHALL NOT silently skip the missing or inaccessible file

#### Scenario: Input CSV cannot be parsed
- **WHEN** an input CSV cannot be decoded or parsed with the configured encoding and delimiter
- **THEN** the system SHALL raise a ValueError naming the affected file and SHALL NOT produce a consolidated or cleaned dataset

### Requirement: Validate Required Columns

The authoritative required columns are `MaStR-Nr. der Einheit`, `Inbetriebnahmedatum der Einheit`, `Nettonennleistung der Einheit`, `Bundesland`, `Postleitzahl`, and `Energieträger`. `validate_batch_schema` SHALL return a result containing `source_path`, `valid`, `record_count`, `columns`, `missing_required_columns`, and `additional_columns`.

#### Scenario: All required columns are present
- **WHEN** an input CSV contains all required fields
- **THEN** the system SHALL return a schema result with boolean valid equal to True and an empty missing_required_columns list for further validation

#### Scenario: A required column is missing
- **WHEN** an input CSV does not contain one or more required fields
- **THEN** the system SHALL return a schema result with boolean valid equal to False, SHALL list the exact missing_required_columns names, and SHALL mark the input batch as structurally invalid

### Requirement: Validate Batch Schema Consistency

The system SHALL accept schemas only when all required columns are present in parseable tabular CSV batches. Extra columns and column-order differences SHALL be accepted. Schema validation SHALL be non-mutating and SHALL return a result for every loaded batch even when some fail.

#### Scenario: Batches contain all required columns
- **WHEN** multiple input batches contain all required columns, even with additional columns or different column order
- **THEN** the system SHALL accept their schemas as compatible for merging
- **AND** `additional_columns` SHALL report every extra column, including all columns beyond `Gemeindeschlüssel`, `Gemeinde`, `Landkreis`, `Betriebs-Status`, and `Bruttoleistung der Einheit`

#### Scenario: A batch is missing required columns
- **WHEN** one input batch is missing required columns among several supplied batches
- **THEN** the system SHALL identify that batch and its missing column names with valid equal to False
- **AND** SHALL still return structural results for every other supplied batch

#### Scenario: Batch column order differs
- **WHEN** input batches contain the required columns in different column orders
- **THEN** the system SHALL accept the batches and allow columns to be aligned by column name rather than position during merging

### Requirement: Validate Installation Identifiers

The system SHALL validate identifiers without mutating inputs. Missing means null, empty, or whitespace-only. Duplicate comparison SHALL use whitespace-stripped non-missing IDs across all supplied batches without changing stored values. `validate_record_quality(batch)` SHALL check missing IDs; `validate_cross_batch_duplicates(batches)` SHALL check all duplicates, including within-file duplicates.

#### Scenario: All installation identifiers are present and unique
- **WHEN** all supplied records have non-missing IDs and no stripped non-missing ID occurs more than once across the supplied batches
- **THEN** missing-identifier issue counts and cross-batch duplicate counts SHALL both be zero

#### Scenario: Installation identifier is missing
- **WHEN** one or more records have a null, empty, or whitespace-only MaStR ID
- **THEN** the system SHALL count them under `issue_counts["missing_identifier"]`
- **AND** each affected issue SHALL identify `source_path`, 0-based positional `row_index`, `identifier`, `field`, `reason`, and `value` without changing the input DataFrame

#### Scenario: Duplicate installation identifiers exist
- **WHEN** a non-missing stripped MaStR ID occurs two or more times within one batch or across different batches
- **THEN** cross-batch duplicate validation SHALL report `duplicate_identifier_count` (distinct duplicated IDs) and `excess_duplicate_record_count` (occurrences beyond the first)
- **AND** `affected_records` SHALL contain every occurrence of each duplicated ID with `source_path`, `row_index`, `identifier`, and `occurrence_count`, without deleting any records

### Requirement: Validate Commissioning Dates

The system SHALL validate `Inbetriebnahmedatum der Einheit` non-mutatingly using strict calendar-valid `M/D/YYYY` parsing after trimming whitespace only for parsing. Input CSVs use semicolons and UTF-8 with BOM. Each affected issue SHALL identify `source_path`, `row_index`, `identifier`, `field`, `reason`, and `value`.

#### Scenario: Valid commissioning dates
- **WHEN** all non-missing commissioning date values are calendar-valid M/D/YYYY dates such as `1/26/2026`
- **THEN** the system SHALL report zero `missing_date` and zero `invalid_date` issues

#### Scenario: Missing commissioning date
- **WHEN** one or more records have a null, empty, or whitespace-only commissioning date
- **THEN** the system SHALL count them under `missing_date` and report their locators without modifying the input records

#### Scenario: Invalid commissioning date
- **WHEN** non-missing values have a non-M/D/YYYY format or an impossible calendar date
- **THEN** the system SHALL count them under `invalid_date` and report their values and locators without removing or modifying them during validation or raw consolidation

### Requirement: Validate Installed Capacity

The system SHALL validate `Nettonennleistung der Einheit` non-mutatingly. Valid values SHALL be positive integers or numbers with one decimal comma or point (`15`, `9,7`, `1,98`, `9.7`) after trimming for parsing. Zero, negative, non-numeric, malformed, and thousands-separated values SHALL be invalid. Each affected issue SHALL identify `source_path`, `row_index`, `identifier`, `field`, `reason`, and `value`.

#### Scenario: Valid installed capacity
- **WHEN** installed capacity values are positive integers, decimal comma values, or decimal point values
- **THEN** the system SHALL report zero `missing_capacity` and zero `invalid_capacity` issues

#### Scenario: Missing installed capacity
- **WHEN** one or more records have a null, empty, or whitespace-only capacity value
- **THEN** the system SHALL count them under `missing_capacity` and report their locators without modifying input records

#### Scenario: Invalid installed capacity
- **WHEN** non-missing capacity values are non-numeric, malformed, use grouping separators such as `1.234,56`, or are less than or equal to zero
- **THEN** the system SHALL count all of them under `invalid_capacity` and report their values and locators without removing or modifying them during validation or raw consolidation

### Requirement: Merge Validated CSV Batches

`consolidate_batches(batches, schema_results)` SHALL perform in-memory raw consolidation only when every supplied batch is structurally valid. It SHALL return a new DataFrame preserving all rows and source/additional columns without deduplicating, filtering, parsing values, mutating inputs, or writing files.

#### Scenario: Successful batch merging
- **WHEN** all supplied input batches pass structural validation and schema_results match those batches
- **THEN** consolidate_batches SHALL return one new raw consolidated DataFrame containing all records and all source/additional columns

#### Scenario: Record count consistency
- **WHEN** multiple batches are consolidated successfully
- **THEN** the raw consolidated row count SHALL equal the sum of row counts of all supplied input batches

#### Scenario: Invalid batch prevents merging
- **WHEN** any entry in schema_results has boolean valid not equal to True
- **THEN** consolidate_batches SHALL raise ValueError before concatenation and SHALL NOT return a partial consolidated DataFrame

#### Scenario: Record-level data quality issues
- **WHEN** structurally valid batches contain missing values, invalid dates, invalid or non-positive capacities, or repeated identifiers
- **THEN** raw consolidation SHALL retain those rows and values unchanged and input DataFrames SHALL remain unmodified

#### Scenario: Additional columns and order align deterministically
- **WHEN** structurally valid batches have different column orders or different additional columns
- **THEN** raw consolidation SHALL align by column name and order columns as the first batch's columns followed by previously unseen additional columns in input encounter order
- **AND** SHALL fill only absent-column cells with standard pandas missing values detectable by `pd.isna` and reset the output row index

#### Scenario: Schema results do not match supplied batches
- **WHEN** schema_results has a different length from batches or its source_path entries do not match the supplied batches in order
- **THEN** consolidate_batches SHALL raise ValueError before concatenating and SHALL NOT return a DataFrame

### Requirement: Generate Cleaned Solar Dataset

`clean_consolidated_data(consolidated)` SHALL return `(cleaned_dataframe, cleaning_summary)` without mutating input and SHALL remove rows sequentially in this fixed order, counting each removed row once at its first matching stage: `missing_identifier`, `missing_date`, `invalid_date`, `missing_capacity`, `invalid_capacity` (including zero and negative), then `duplicate_identifier` (keep first stripped non-missing ID in input order among rows that remain after the field-removal stages).

#### Scenario: Missing or invalid field records are removed
- **WHEN** rows have missing or invalid IDs, dates, or capacities (including zero or negative capacities)
- **THEN** those rows SHALL be removed and counted at their first matching field-removal stage in the six-stage order before duplicate handling
- **AND** only rows with a non-missing ID, valid date, and positive valid capacity SHALL be considered for duplicate handling

#### Scenario: Duplicate handling uses keep_first
- **WHEN** cleaning runs on raw consolidated data containing repeated non-missing stripped MaStR IDs after field-removal stages complete
- **THEN** the duplicate stage SHALL keep the first surviving occurrence in input order for each stripped non-missing ID and SHALL remove and count later surviving occurrences under `removal_counts["duplicate_identifier"]`
- **AND** the report/summary SHALL record `duplicate_handling` equal to `"keep_first"`
- **AND** if an earlier occurrence was removed by a field-removal stage, a later valid occurrence with the same stripped non-missing ID SHALL remain eligible to be kept

#### Scenario: Cleaning counts reconcile
- **WHEN** cleaning completes on any valid-schema raw consolidated DataFrame
- **THEN** `cleaning_summary` SHALL contain `duplicate_handling` `"keep_first"`, `input_record_count`, `output_record_count`, `removed_record_count`, and `removal_counts` with all six reason keys
- **AND** `input_record_count` SHALL equal `output_record_count + removed_record_count` and `sum(removal_counts.values())` SHALL equal `removed_record_count`
- **AND** every row remaining in the cleaned DataFrame SHALL have a unique non-missing stripped ID, a valid date, and a positive valid capacity

#### Scenario: Cleaning does not modify raw data
- **WHEN** cleaning is executed
- **THEN** the input raw consolidated DataFrame and loaded batch DataFrames SHALL remain unchanged
- **AND** the returned cleaned DataFrame SHALL be a distinct DataFrame with original columns, unchanged retained string values, preserved retained row order, and reset index

### Requirement: Generate Data Validation Reports

`build_validation_report` SHALL return a JSON-serializable report. `consolidation_status` is `"succeeded"` when structural consolidation succeeds (regardless of record issues) or `"failed_structural_validation"` otherwise. Unexecuted stages use status `"not_run"` and `None` computed domain counts, never `0`. Reports are serialized with `allow_nan=False`.

#### Scenario: Successful validation report
- **WHEN** all supplied batches pass structural validation and raw consolidation, record/duplicate validation, and cleaning complete
- **THEN** the report SHALL include each input filename/path, row count, columns, additional and missing-required columns, and source `missing_value_counts` plus per-batch `issue_counts` and `affected_records`
- **AND** SHALL include cross-batch `duplicate_identifier_count`, `excess_duplicate_record_count`, and affected records, plus `date_coverage` over raw input commissioning dates (`min_date`/`max_date` as `YYYY-MM-DD` or null, `valid_date_count`, and `missing_or_invalid_date_count`)
- **AND** SHALL report `consolidation_status` `"succeeded"`, `consolidated_record_count` equal to `total_imported_record_count`, `consolidated_output_path`, `failure_reason` null, and `cleaning` containing `duplicate_handling` `"keep_first"`, all cleaning counts/`removal_counts`, and cleaned `output_path`
- **AND** SHALL contain exactly the top-level keys `required_columns`, `batches`, `total_imported_record_count`, `consolidation_status`, `consolidated_record_count`, `consolidated_output_path`, `failure_reason`, `duplicate_validation`, `date_coverage`, and `cleaning`

#### Scenario: Validation errors are detected
- **WHEN** structurally valid batches contain missing/invalid values or duplicate identifiers
- **THEN** the report SHALL identify affected checks and records with `source_path` and `row_index`
- **AND** SHALL distinguish pre-cleaning `issue_counts` from sequential cleaning `removal_counts`, retain `consolidation_status` `"succeeded"`, and serialize with `json.dumps(report, allow_nan=False)`

#### Scenario: Structural validation prevents consolidation
- **WHEN** one or more supplied batches fail structural validation
- **THEN** the system SHALL write `validation_report.json` in `results/reports/` (or the configured report directory) containing every batch's structural result and source missing-value counts, `total_imported_record_count` equal to the sum of loaded row counts, `consolidation_status` `"failed_structural_validation"`, non-empty `failure_reason`, null `consolidated_record_count` and dataset output paths, and `"not_run"` record-quality (`issue_counts`/`affected_records`/`valid` null), duplicate, date-coverage, and cleaning computed counts set to null
- **AND** SHALL serialize the report with `allow_nan=False` and SHALL NOT write a consolidated or cleaned dataset for that run

### Requirement: Preserve Original Source Data

The system SHALL never modify original files in `data/raw/` and SHALL create no interim or per-batch files. On structural success, storage SHALL write `consolidated_raw.csv` and `cleaned.csv` in the configured processed directory (default `data/processed/`) and `validation_report.json` in the configured report directory (default `results/reports/`). CSVs SHALL use `;`, `utf-8-sig`, and no index.

#### Scenario: Source files remain unchanged
- **WHEN** the import, validation, consolidation, cleaning, and storage process is executed
- **THEN** every original source CSV's content and modification time SHALL remain unchanged and no file SHALL be written into `data/raw/`

#### Scenario: Processed outputs and reports are stored separately
- **WHEN** a structurally successful workflow run is given empty custom processed and report directories
- **THEN** `consolidated_raw.csv` and `cleaned.csv` SHALL be written only in the processed directory and `validation_report.json` only in the report directory, with exactly those three files created in total
- **AND** both CSV files SHALL load through `load_solar_csv_batches` with their expected columns and row counts and match the counts/paths in the written report

#### Scenario: Generated data and report directories are excluded from Git
- **WHEN** repository ignore rules are checked for representative paths under `data/raw/`, `data/interim/`, `data/processed/`, and `results/reports/`
- **THEN** every representative path SHALL be ignored by Git
