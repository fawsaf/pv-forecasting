# Design

## Context

See `proposal.md` for the motivation and scope of this change.

The project currently uses Python 3, pandas, and pytest. Four MaStR CSV batches containing approximately 100,000 records are available locally. Raw source files must remain outside Git and must never be modified.

The existing project has basic forecasting functionality. This change introduces a separate data import and validation workflow that prepares the source data for subsequent analysis.

The relevant behavioral requirements are defined in `specs/solar-data-import/spec.md`.

## Goals / Non-Goals

**Goals:**

- Establish a reproducible workflow for importing multiple MaStR CSV batches.
- Separate file-level structural validation from record-level data-quality validation.
- Preserve original records and source files.
- Produce a consolidated dataset and a validation report.
- Make the workflow extensible to additional historical CSV batches.
- Provide automated tests for normal cases, invalid inputs, and data integrity.

**Non-Goals:**

- Regional aggregation for ENERVIE, NRW, or Germany.
- Monthly time-series generation.
- Forecasting model implementation or evaluation.
- Automatic correction of questionable source records.
- Removal of duplicate or invalid records without an explicitly approved data-cleaning policy.

## Decisions

### 1. Separate Import, Validation, and Output Responsibilities

The workflow will be organized into distinct logical stages:

1. Input discovery and CSV loading.
2. File-level schema validation.
3. Record-level data-quality validation.
4. Batch consolidation.
5. Validation report generation.
6. Output storage.

Each stage will have a clearly defined responsibility.

**Rationale:**

Separating these stages makes the workflow easier to test, debug, and extend. It also prevents file-structure errors from being confused with individual record-quality problems.

**Alternative considered:**

Implementing the complete workflow as one large processing operation was considered but rejected because it would make error handling and independent testing more difficult.

### 2. Use pandas for CSV Processing

The existing pandas dependency will be used for reading, inspecting, validating, and combining CSV datasets.

CSV parsing must account for the actual MaStR export format, including its delimiter, encoding, and numeric representation.

Observed format facts from the initial four NRW batches (read-only inspection): UTF-8 with BOM (`utf-8-sig`), semicolon delimiter (`;`), commissioning date in `M/D/YYYY` (e.g., `1/26/2026`), and net capacity as German decimal comma values (e.g., `9,7`, `1,98`). These are observed format constants to guide implementation; they do not by themselves implement import logic. The initial 100,000 inspected records are not assumed to represent the complete NRW dataset.

The implementation must preserve relevant source columns and avoid unintended type conversions.

**Rationale:**

pandas is already part of the project environment and is suitable for processing structured datasets of this size.

**Alternative considered:**

Using a separate CSV-processing library was considered unnecessary unless testing reveals a specific limitation in pandas.

### 3. Use a Configurable Input Batch Workflow

The import workflow will accept one or more explicitly provided CSV input files.

It must not depend on hardcoded filenames or a fixed number of batches.

Additional historical CSV files should be usable through the same workflow.

The input process must report missing or inaccessible files rather than silently ignoring them.

**Rationale:**

The initial four batches are only the starting dataset. Future historical exports may contain additional batches and different record counts.

**Alternative considered:**

Hardcoding the four existing filenames was rejected because it would make future dataset expansion unnecessarily difficult.

### 4. Validate File Structure Before Merging

Each input file will be checked against the required column definitions.

The validation will distinguish between:

- Missing required columns.
- Additional columns.
- Different column ordering.
- Incompatible column structures.

All required columns must be present.

The authoritative required columns (approved for Task 1.1) are:
- `MaStR-Nr. der Einheit`
- `Inbetriebnahmedatum der Einheit`
- `Nettonennleistung der Einheit`
- `Bundesland`
- `Postleitzahl`
- `Energieträger`

Additional columns will be accepted and preserved. Differences in column ordering alone must not make an otherwise compatible batch invalid.

Important optional columns that must be preserved when present include `Gemeindeschlüssel`, `Gemeinde`, `Landkreis`, `Betriebs-Status`, and `Bruttoleistung der Einheit`; all other additional columns must also be preserved.

A batch missing required columns must be reported as structurally invalid and excluded from the consolidated output.

**Rationale:**

MaStR exports may evolve over time. Accepting additional columns makes the workflow more adaptable while retaining the required fields for downstream analysis.

**Alternative considered:**

Requiring an exact match of every column was rejected because it could unnecessarily reject future exports containing additional fields.

### 5. Separate Structural Validation from Record-Level Validation

Structural validation determines whether a CSV batch can be processed and combined.

Record-level validation examines individual observations, including:

- Missing installation identifiers.
- Duplicate installation identifiers.
- Missing commissioning dates.
- Invalid commissioning dates.
- Missing installed capacity values.
- Invalid installed capacity values.

Record-level issues must be reported with sufficient information to identify affected records.

Records with data-quality issues must not be silently deleted.

Duplicate identifiers must be reported, including their affected records.

**Rationale:**

A structurally valid CSV may still contain incomplete or inconsistent observations. Treating these two types of problems separately preserves information and improves transparency.

**Alternative considered:**

Automatically removing invalid or duplicate records during import was rejected because it could introduce undocumented data loss and affect later analysis.

### 6. Preserve All Records During Consolidation

Compatible input batches will be combined into a consolidated dataset.

The merge operation must preserve all records from the structurally accepted input batches, including records with record-level validation issues.

Duplicate identifiers must remain identifiable in the consolidated dataset and must be documented in the validation report.

The consolidated record count must be reconciled against the sum of the records in the accepted input batches.

Structurally invalid batches must not be silently included or excluded.

If any input batch fails structural validation, the entire consolidation operation SHALL fail. The workflow SHALL NOT produce a partial consolidated dataset from the remaining valid batches. The validation report must still document the validation results for all supplied batches.

**Rationale:**

Preserving records provides an auditable foundation for later cleaning and analysis. Data-quality decisions should be made explicitly rather than hidden inside the import process.

Failing the entire consolidation operation when a structurally invalid batch is detected prevents an incomplete dataset from being mistakenly treated as the complete requested dataset.

**Alternative considered:**

Dropping duplicates and invalid observations during merging was rejected because it would make the original dataset harder to reproduce and investigate.

Processing only the structurally valid batches was also considered but rejected because it could produce an incomplete dataset without making that limitation sufficiently clear.

### 7. Generate a Structured Validation Report

The workflow will generate a report describing the import and validation results.

The report should contain:

- Input filenames.
- Record counts per input file.
- Total imported record count.
- Required and additional column information.
- Missing required columns.
- Missing-value counts.
- Missing installation identifiers.
- Duplicate installation identifiers.
- Invalid commissioning dates.
- Missing and invalid installed capacity values.
- Batch-level validation results.
- Consolidation status.
- Relevant date coverage information.

The report must distinguish between structural failures and record-level data-quality issues.

The validation report will be generated in JSON format to support reproducible processing and automated inspection.

The report must still be generated when structural validation fails, documenting the results for all supplied input batches and explaining why consolidation was not completed.

**Rationale:**

A structured report makes the import process transparent and provides evidence for subsequent data-cleaning and analysis decisions.

JSON provides a structured format that can be read and processed programmatically using Python.

**Alternative considered:**

Relying only on terminal messages was rejected because those messages are difficult to retain, compare, and use as project documentation.

### 8. Separate Raw, Intermediate, and Processed Data

The data workflow will maintain separate storage locations:

- `data/raw/`: Original MaStR CSV exports.
- `data/interim/`: Intermediate import and validation outputs, where required.
- `data/processed/`: Consolidated datasets and final validation reports.

Raw source files must remain unchanged.

Generated outputs must remain separate from the original source files.

The existing Git ignore configuration must continue to prevent raw and locally generated datasets from being committed.

**Rationale:**

This separation improves reproducibility, protects source data, and makes it easier to distinguish original inputs from generated data.

**Alternative considered:**

Storing all files in one directory was rejected because it increases the risk of accidental overwriting and confusion between raw and processed data.

### 9. Use Automated Tests with Controlled Test Data

The implementation will be verified using pytest.

Tests will use small, locally generated CSV fixtures rather than depending on the full MaStR dataset.

The test suite should cover:

- Single-file and multi-file imports.
- Missing and inaccessible input files.
- Missing required columns.
- Additional columns.
- Different column ordering.
- Incompatible schemas.
- Missing and duplicate identifiers.
- Missing and invalid commissioning dates.
- Missing and invalid capacity values.
- Successful batch consolidation.
- Record-count consistency.
- Validation report contents.
- Preservation of source files.
- Failure of the entire consolidation operation when any supplied batch fails structural validation.
- Generation of a validation report when consolidation fails.

Expected results should be independently known and explicitly asserted.

**Rationale:**

Small test fixtures provide predictable results and make it possible to verify edge cases without repeatedly processing large source files.

**Alternative considered:**

Testing only against the full real dataset was rejected because it would make tests slower, less deterministic, and harder to reproduce.

## Risks / Trade-offs

- **Large CSV files may require significant memory** → Process files carefully, avoid unnecessary copies, and assess memory usage during implementation.

- **MaStR export formats may change** → Validate required columns and preserve additional columns rather than assuming a permanently fixed schema.

- **Locale-specific numeric formats may cause incorrect capacity parsing** → Verify the actual CSV representation and test decimal and thousands separators explicitly.

- **Invalid records may affect downstream analysis** → Preserve and report them during import; define explicit cleaning rules before aggregation or forecasting.

- **Duplicate identifiers may exist across different batches** → Perform duplicate checks across the consolidated dataset, not only within individual files.

- **Generated files may accidentally enter Git** → Maintain and verify the existing `.gitignore` rules for local data directories.

- **Validation reports may become difficult to interpret for large datasets** → Include summary counts and sufficient record identifiers to investigate individual issues.

- **One structurally invalid batch prevents consolidation of all supplied batches** → Report the validation results for every batch so the user can correct the problem and rerun the complete workflow.

## Migration Plan

1. Preserve the existing MaStR CSV files in `data/raw/`.
2. Implement the import and validation workflow in a separate module without changing existing forecasting functionality.
3. Add automated tests using controlled CSV fixtures.
4. Run the tests and verify the validation report.
5. Execute the workflow against the four existing CSV batches.
6. Compare input and consolidated record counts and investigate reported data-quality issues.
7. Store generated outputs separately from raw source files.
8. Review the results before using the consolidated dataset in subsequent analysis.

**Rollback strategy:**

The workflow does not modify original source files or existing forecasting implementations. If an implementation causes problems, the generated outputs can be discarded and regenerated after reverting the relevant code changes. The original MaStR CSV files remain available.

## Implementation Notes

- The implementation must inspect the actual MaStR CSV format before selecting CSV parsing, date parsing, and numeric conversion settings.
- Intermediate files should be temporary where possible. The consolidated dataset and JSON validation report will be stored in `data/processed/`.
- Raw source files must never be modified.
- Generated datasets and reports must remain excluded from Git unless explicitly approved otherwise.