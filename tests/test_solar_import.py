import inspect
from pathlib import Path

import pandas as pd

from forecasting.solar_import import (
    LoadedBatch,
    build_validation_report,
    clean_consolidated_data,
    consolidate_batches,
    load_solar_csv_batches,
    run_import_workflow,
    validate_batch_schema,
    validate_cross_batch_duplicates,
    validate_record_quality,
    write_validation_outputs,
)
from forecasting.solar_schema import (
    OBSERVED_CSV_DELIMITER,
    OBSERVED_CSV_ENCODING,
    REQUIRED_COLUMNS,
)


def test_solar_import_module_exposes_public_api():
    assert LoadedBatch is not None
    assert callable(load_solar_csv_batches)
    assert callable(validate_batch_schema)
    assert callable(validate_record_quality)
    assert callable(validate_cross_batch_duplicates)
    assert callable(consolidate_batches)
    assert callable(clean_consolidated_data)
    assert callable(build_validation_report)
    assert callable(write_validation_outputs)
    assert callable(run_import_workflow)


def test_loaded_batch_is_dataclass_with_expected_fields():
    batch = LoadedBatch(source_path=Path("dummy.csv"), dataframe=pd.DataFrame())

    assert batch.source_path == Path("dummy.csv")
    assert isinstance(batch.dataframe, pd.DataFrame)
    assert list(inspect.signature(LoadedBatch).parameters) == ["source_path", "dataframe"]


def test_public_interface_signatures():
    assert list(inspect.signature(load_solar_csv_batches).parameters) == [
        "paths",
        "encoding",
        "delimiter",
    ]
    assert list(inspect.signature(validate_batch_schema).parameters) == [
        "batch",
        "required_columns",
    ]
    assert list(inspect.signature(validate_record_quality).parameters) == ["batch"]
    assert list(inspect.signature(validate_cross_batch_duplicates).parameters) == [
        "batches",
    ]
    assert list(inspect.signature(consolidate_batches).parameters) == [
        "batches",
        "schema_results",
    ]
    assert list(inspect.signature(clean_consolidated_data).parameters) == [
        "consolidated",
    ]
    assert list(inspect.signature(build_validation_report).parameters) == [
        "batches",
        "schema_results",
        "record_results",
        "consolidation_status",
        "consolidated_record_count",
        "duplicate_result",
        "cleaning_summary",
        "failure_reason",
        "consolidated_output_path",
        "cleaned_output_path",
    ]
    assert list(inspect.signature(write_validation_outputs).parameters) == [
        "report",
        "report_path",
        "consolidated",
        "cleaned",
        "consolidated_path",
        "cleaned_path",
    ]
    assert list(inspect.signature(run_import_workflow).parameters) == [
        "paths",
        "processed_dir",
        "report_dir",
    ]


def test_schema_default_alignment():
    load_params = inspect.signature(load_solar_csv_batches).parameters
    schema_params = inspect.signature(validate_batch_schema).parameters
    report_params = inspect.signature(build_validation_report).parameters
    write_params = inspect.signature(write_validation_outputs).parameters
    workflow_params = inspect.signature(run_import_workflow).parameters

    assert load_params["encoding"].default == OBSERVED_CSV_ENCODING
    assert load_params["delimiter"].default == OBSERVED_CSV_DELIMITER
    assert schema_params["required_columns"].default == tuple(REQUIRED_COLUMNS)
    assert report_params["record_results"].default is inspect.Parameter.empty
    assert report_params["consolidation_status"].default is inspect.Parameter.empty
    assert report_params["consolidated_record_count"].default is None
    assert report_params["duplicate_result"].default is None
    assert report_params["cleaning_summary"].default is None
    assert report_params["failure_reason"].default is None
    assert report_params["consolidated_output_path"].default is None
    assert report_params["cleaned_output_path"].default is None
    assert write_params["consolidated"].default is None
    assert write_params["cleaned"].default is None
    assert write_params["consolidated_path"].default is None
    assert write_params["cleaned_path"].default is None
    assert workflow_params["processed_dir"].default == Path("data/processed")
    assert workflow_params["report_dir"].default == Path("results/reports")
