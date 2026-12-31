import json
import pandas as pd
from pathlib import Path
import pytest

from forecasting.solar_import import (
    LoadedBatch,
    validate_batch_schema,
    validate_record_quality,
    validate_cross_batch_duplicates,
    consolidate_batches,
    clean_consolidated_data,
    build_validation_report,
    write_validation_outputs,
)


def test_clean_consolidated_data_fixed_rules(tmp_path):
    # Construct a raw consolidated dataframe with various issues:
    # Row 0: Valid
    # Row 1: Missing ID (Stage 1)
    # Row 2: Missing date (Stage 2)
    # Row 3: Invalid date (Stage 3)
    # Row 4: Missing capacity (Stage 4)
    # Row 5: Invalid/zero capacity (Stage 5)
    # Row 6: Duplicate of Row 0 (Stage 6 - duplicate_identifier)
    df = pd.DataFrame(
        {
            "MaStR-Nr. der Einheit": ["SEE1", "", "SEE3", "SEE4", "SEE5", "SEE6", "SEE1"],
            "Inbetriebnahmedatum der Einheit": ["1/26/2026", "1/26/2026", "", "13/45/2026", "1/26/2026", "1/26/2026", "1/26/2026"],
            "Nettonennleistung der Einheit": ["15", "15", "15", "15", "", "0", "15"],
            "Bundesland": ["NRW"] * 7,
            "Postleitzahl": ["58095"] * 7,
            "Energieträger": ["Solar"] * 7,
        }
    )

    cleaned_df, summary = clean_consolidated_data(df)

    assert summary["input_record_count"] == 7
    assert summary["output_record_count"] == 1  # Only Row 0 survives
    assert summary["removed_record_count"] == 6

    rem = summary["removal_counts"]
    assert rem["missing_identifier"] == 1  # Row 1
    assert rem["missing_date"] == 1       # Row 2
    assert rem["invalid_date"] == 1       # Row 3
    assert rem["missing_capacity"] == 1   # Row 4
    assert rem["invalid_capacity"] == 1   # Row 5 (zero capacity)
    assert rem["duplicate_identifier"] == 1  # Row 6 (duplicate of SEE1)

    assert summary["input_record_count"] == summary["output_record_count"] + summary["removed_record_count"]
    assert sum(rem.values()) == summary["removed_record_count"]
    assert len(cleaned_df) == 1
    assert cleaned_df.iloc[0]["MaStR-Nr. der Einheit"] == "SEE1"


def test_build_validation_report_and_write_outputs(tmp_path):
    path = tmp_path / "batch1.csv"
    df = pd.DataFrame(
        {
            "MaStR-Nr. der Einheit": ["SEE1", "SEE2"],
            "Inbetriebnahmedatum der Einheit": ["1/26/2026", "1/27/2026"],
            "Nettonennleistung der Einheit": ["10", "20"],
            "Bundesland": ["NRW", "NRW"],
            "Postleitzahl": ["58095", "58095"],
            "Energieträger": ["Solar", "Solar"],
        }
    )
    df.to_csv(path, sep=";", index=False)

    batches = [LoadedBatch(source_path=path, dataframe=df)]
    schema_results = [validate_batch_schema(batches[0])]
    record_results = [validate_record_quality(batches[0])]
    dup_result = validate_cross_batch_duplicates(batches)
    consolidated = consolidate_batches(batches, schema_results)
    cleaned, cleaning_summary = clean_consolidated_data(consolidated)

    proc_dir = tmp_path / "processed"
    rep_dir = tmp_path / "reports"
    cons_path = proc_dir / "consolidated_raw.csv"
    clean_path = proc_dir / "cleaned.csv"
    rep_path = rep_dir / "validation_report.json"

    report = build_validation_report(
        batches,
        schema_results,
        record_results,
        consolidation_status="succeeded",
        consolidated_record_count=len(consolidated),
        duplicate_result=dup_result,
        cleaning_summary=cleaning_summary,
        consolidated_output_path=cons_path,
        cleaned_output_path=clean_path,
    )

    # Verify JSON serialization with allow_nan=False
    json_str = json.dumps(report, allow_nan=False)
    assert json_str is not None

    write_validation_outputs(
        report,
        rep_path,
        consolidated=consolidated,
        cleaned=cleaned,
        consolidated_path=cons_path,
        cleaned_path=clean_path,
    )

    assert cons_path.exists()
    assert clean_path.exists()
    assert rep_path.exists()


def test_structural_failure_report(tmp_path):
    path = tmp_path / "invalid_batch.csv"
    df = pd.DataFrame(
        {
            "MaStR-Nr. der Einheit": ["SEE1"],
            "Nettonennleistung der Einheit": ["10"],
        }
    )  # missing required columns like Inbetriebnahmedatum der Einheit
    df.to_csv(path, sep=";", index=False)

    batches = [LoadedBatch(source_path=path, dataframe=df)]
    schema_results = [validate_batch_schema(batches[0])]

    rep_path = tmp_path / "reports" / "validation_report.json"

    report = build_validation_report(
        batches,
        schema_results,
        None,
        consolidation_status="failed_structural_validation",
        failure_reason="Missing required columns",
    )

    write_validation_outputs(report, rep_path)

    assert rep_path.exists()
    loaded_report = json.loads(rep_path.read_text(encoding="utf-8"))
    assert loaded_report["consolidation_status"] == "failed_structural_validation"
    assert loaded_report["consolidated_record_count"] is None
