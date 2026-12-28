# Spec Delta

## Purpose

Provides a reliable and reproducible process for importing, organizing, and validating MaStR solar PV CSV datasets. It ensures that source data can be combined and checked before being used in downstream regional analysis and forecasting.

## ADDED Requirements

### Requirement: Import Multiple CSV Batches

The system SHALL support importing one or more MaStR solar PV CSV files as input batches.

#### Scenario: Import multiple valid CSV batches
- **WHEN** multiple valid MaStR CSV files are provided as input
- **THEN** the system SHALL read all provided batches and make their records available for validation and merging

#### Scenario: Import a single valid CSV batch
- **WHEN** one valid MaStR CSV file is provided
- **THEN** the system SHALL import its records without requiring additional batches

#### Scenario: Input file does not exist
- **WHEN** an input CSV file cannot be found or accessed
- **THEN** the system SHALL report the file error and SHALL NOT silently skip the missing file

### Requirement: Validate Required Columns

The system SHALL verify that each input CSV contains all required fields needed for installation identification and subsequent analysis.

The authoritative required columns are:
- `MaStR-Nr. der Einheit`
- `Inbetriebnahmedatum der Einheit`
- `Nettonennleistung der Einheit`
- `Bundesland`
- `Postleitzahl`
- `Energieträger`

#### Scenario: All required columns are present
- **WHEN** an input CSV contains all required fields
- **THEN** the system SHALL accept its schema for further validation

#### Scenario: A required column is missing
- **WHEN** an input CSV does not contain one or more required fields
- **THEN** the system SHALL report the missing column names and mark the input batch as invalid

### Requirement: Validate Batch Schema Consistency

The system SHALL ensure that all input batches contain the required columns and have compatible structures before merging.

#### Scenario: Batches contain all required columns
- **WHEN** multiple input batches contain all required columns, even if they contain additional columns or use a different column order
- **THEN** the system SHALL accept the batches for merging and SHALL preserve additional columns

The following columns are important optional columns that must be preserved when present, but they do not exhaust the preservation requirement: `Gemeindeschlüssel`, `Gemeinde`, `Landkreis`, `Betriebs-Status`, `Bruttoleistung der Einheit`. All other additional columns must also be preserved.

#### Scenario: A batch is missing required columns
- **WHEN** an input batch is missing one or more required columns
- **THEN** the system SHALL report the missing column names and mark the batch as structurally invalid

#### Scenario: Batch column order differs
- **WHEN** input batches contain the same required columns in different column orders
- **THEN** the system SHALL accept the batches and align columns correctly during merging

#### Scenario: Incompatible batch structure
- **WHEN** an input batch cannot be interpreted using the required column definitions
- **THEN** the system SHALL report the structural incompatibility and SHALL NOT silently merge the affected batch

### Requirement: Validate Installation Identifiers

The system SHALL validate MaStR installation identifiers to ensure that each imported record can be uniquely identified.

#### Scenario: All installation identifiers are present and unique
- **WHEN** all imported records contain unique, non-empty MaStR installation identifiers
- **THEN** the system SHALL report the identifier validation as successful

#### Scenario: Installation identifier is missing
- **WHEN** one or more records have an empty or missing MaStR installation identifier
- **THEN** the system SHALL report the affected records as invalid

#### Scenario: Duplicate installation identifiers exist
- **WHEN** two or more imported records contain the same MaStR installation identifier
- **THEN** the system SHALL report the duplicate identifiers and their affected records without silently deleting them

### Requirement: Validate Commissioning Dates

The system SHALL validate commissioning dates to ensure that imported records contain interpretable date values.

For the observed MaStR CSV export format, commissioning dates in `Inbetriebnahmedatum der Einheit` use the `M/D/YYYY` format (for example, `1/26/2026`) and use semicolon-delimited, UTF-8 with BOM CSV files.

#### Scenario: Valid commissioning dates
- **WHEN** all commissioning date values can be interpreted as valid dates
- **THEN** the system SHALL report the commissioning date validation as successful

#### Scenario: Missing commissioning date
- **WHEN** one or more records have a missing commissioning date
- **THEN** the system SHALL report the affected records

#### Scenario: Invalid commissioning date
- **WHEN** one or more commissioning date values cannot be interpreted as valid dates
- **THEN** the system SHALL report the invalid values without silently removing the affected records

### Requirement: Validate Installed Capacity

The system SHALL validate installed capacity values to ensure that they are present and can be interpreted as numeric measurements.

For the observed MaStR CSV export format, installed net capacity in `Nettonennleistung der Einheit` uses a German decimal comma (for example, `9,7` or `1,98`).

#### Scenario: Valid installed capacity
- **WHEN** installed capacity values contain valid numeric measurements
- **THEN** the system SHALL report the capacity validation as successful

#### Scenario: Missing installed capacity
- **WHEN** one or more records have missing installed capacity values
- **THEN** the system SHALL report the affected records

#### Scenario: Invalid installed capacity
- **WHEN** one or more capacity values cannot be interpreted as numeric measurements
- **THEN** the system SHALL report the invalid values without silently removing the affected records

### Requirement: Merge Validated CSV Batches

The system SHALL combine all structurally valid input batches into one consolidated dataset while preserving all imported records.

#### Scenario: Successful batch merging
- **WHEN** all supplied input batches pass the required structural checks
- **THEN** the system SHALL produce one consolidated dataset containing all records from the input batches

#### Scenario: Record count consistency
- **WHEN** multiple batches are merged successfully
- **THEN** the total number of records in the consolidated dataset SHALL equal the sum of the records in the input batches

#### Scenario: Invalid batch prevents merging
- **WHEN** any supplied input batch fails a required structural validation
- **THEN** the system SHALL fail the entire consolidation operation, SHALL NOT produce a partial consolidated dataset, and SHALL report the failure

#### Scenario: Record-level data quality issues
- **WHEN** structurally valid batches contain records with missing or invalid field values or duplicate identifiers
- **THEN** the system SHALL preserve those records in the consolidated dataset and SHALL report the data quality issues

### Requirement: Generate Data Validation Reports

The system SHALL generate a JSON validation report describing the import process and the quality of the supplied dataset.

#### Scenario: Successful validation report
- **WHEN** the import and validation process is completed successfully
- **THEN** the JSON report SHALL include input file names, record counts, column information, missing values, duplicate identifier checks, invalid date checks, invalid capacity checks, and consolidation status

#### Scenario: Validation errors are detected
- **WHEN** one or more validation checks identify structural or record-level data quality issues
- **THEN** the JSON report SHALL identify the affected checks and provide sufficient information to investigate the affected batches or records

#### Scenario: Structural validation prevents consolidation
- **WHEN** one or more supplied batches fail structural validation
- **THEN** the system SHALL still generate a JSON report documenting the validation results for all supplied batches and explaining why consolidation was not completed

### Requirement: Preserve Original Source Data

The system SHALL preserve original MaStR CSV files without modifying or overwriting them during import, validation, or merging.

#### Scenario: Source files remain unchanged
- **WHEN** the import and validation process is executed
- **THEN** the original source CSV files SHALL remain unchanged

#### Scenario: Processed outputs are stored separately
- **WHEN** consolidated datasets or validation reports are generated
- **THEN** they SHALL be stored separately from the original raw input files
