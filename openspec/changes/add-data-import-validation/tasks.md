# Tasks

## 1. Data Import Foundation

- [x] 1.1 Inspect the actual MaStR CSV headers, delimiter, encoding, date representation, and capacity representation; define and document the exact required columns based on downstream project requirements, and verify the schema definition with pytest.
- [ ] 1.2 Create the solar data import module and establish its input/output interfaces; verify module imports and basic structure with pytest.
- [ ] 1.3 Implement configurable loading of one or more CSV files, including missing and inaccessible file handling; verify single-file, multiple-file, and missing-file scenarios with pytest.

## 2. Structural Validation

- [ ] 2.1 Implement required-column validation and report missing column names; verify valid and invalid schemas with pytest.
- [ ] 2.2 Implement schema compatibility checks that accept additional columns and different column ordering while preserving additional columns; verify these cases with pytest.
- [ ] 2.3 Add tests and documentation for structural validation, including incompatible schemas and file-level validation errors; verify all structural validation tests with pytest.

## 3. Record-Level Data Validation

- [ ] 3.1 Implement MaStR installation identifier validation, including missing and duplicate identifiers across batches; verify affected-record reporting with pytest.
- [ ] 3.2 Implement commissioning-date validation using the date formats identified from the actual MaStR export; verify valid, missing, and invalid dates with pytest.
- [ ] 3.3 Implement installed-capacity validation using the numeric representation identified from the actual MaStR export; verify valid, missing, and invalid capacity values with pytest.
- [ ] 3.4 Ensure record-level validation issues are reported without silently deleting or modifying affected records; verify record preservation with pytest.
- [ ] 3.5 Add documentation for record-level validation rules and test coverage; verify all data validation tests with pytest.

## 4. Batch Consolidation

- [ ] 4.1 Implement consolidation of all structurally valid batches, preserving source columns and all records with record-level data quality issues; verify consolidated contents and record counts with pytest.
- [ ] 4.2 Implement fail-fast consolidation behavior when any supplied batch fails structural validation; verify that no partial consolidated dataset is produced with pytest.
- [ ] 4.3 Verify that duplicate identifiers remain present and identifiable after consolidation; verify cross-batch duplicate handling with pytest.
- [ ] 4.4 Add documentation for consolidation behavior and failure handling; verify consolidation tests with pytest.

## 5. JSON Validation Reporting and Output Storage

- [ ] 5.1 Implement JSON validation reports containing input filenames, per-file record counts, schema information, missing values, duplicate identifiers, invalid dates, invalid capacities, and consolidation status; verify report contents with pytest.
- [ ] 5.2 Ensure JSON reports are generated even when structural validation prevents consolidation and include results for all supplied batches; verify failure-report generation with pytest.
- [ ] 5.3 Store consolidated datasets and JSON reports in data/processed/ while keeping original files in data/raw/ unchanged; verify output locations and source-file preservation with pytest.
- [ ] 5.4 Ensure raw, intermediate, and processed data remain excluded from Git as intended; verify the relevant ignore rules and output handling with pytest.

## 6. End-to-End Verification

- [ ] 6.1 Add an end-to-end test using multiple controlled CSV fixtures to verify the complete import, validation, consolidation, and reporting workflow; verify the complete workflow with pytest.
- [ ] 6.2 Run the import workflow against the available MaStR CSV batches and inspect the generated validation report and consolidated record counts; verify the automated workflow tests with pytest.
- [ ] 6.3 Document the import workflow, input requirements, execution instructions, output locations, and validation-report interpretation in the project documentation; verify documented commands and examples with pytest.
- [ ] 6.4 Run the complete project test suite and confirm that existing forecasting functionality remains unaffected; verify with pytest -q.

## Workflow follow-up

- Archive the OpenSpec change after implementation, review, and verification are complete.
- Verify that the archived specifications match the implemented behavior.
