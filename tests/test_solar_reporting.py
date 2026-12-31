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


def test_reporting_and_storage_success(tmp_path):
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
