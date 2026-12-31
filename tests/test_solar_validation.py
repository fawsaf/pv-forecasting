import pandas as pd
from pathlib import Path
import pytest

from forecasting.solar_import import (
    LoadedBatch,
    validate_record_quality,
    validate_cross_batch_duplicates,
)


def test_validate_record_quality_valid_records(tmp_path):
    csv_path = tmp_path / "valid.csv"
    df = pd.DataFrame(
        {
            "MaStR-Nr. der Einheit": ["SEE123", "SEE456", "SEE789"],
            "Inbetriebnahmedatum der Einheit": ["1/26/2026", "12/31/2025", "6/15/2024"],
            "Nettonennleistung der Einheit": ["15", "9,7", "1.98"],
            "Bundesland": ["Nordrhein-Westfalen", "Nordrhein-Westfalen", "Bayern"],
            "Postleitzahl": ["58095", "58097", "80331"],
            "Energieträger": ["Solar", "Solar", "Solar"],
        }
    )
    batch = LoadedBatch(source_path=csv_path, dataframe=df)
    result = validate_record_quality(batch)

    assert result["source_path"] == str(csv_path)
    assert result["record_count"] == 3
    assert result["valid"] is True
    assert result["issue_counts"] == {
        "missing_identifier": 0,
        "missing_date": 0,
        "invalid_date": 0,
        "missing_capacity": 0,
        "invalid_capacity": 0,
    }
    assert result["affected_records"] == []


def test_validate_record_quality_missing_and_invalid_fields(tmp_path):
    csv_path = tmp_path / "invalid.csv"
    df = pd.DataFrame(
        {
            "MaStR-Nr. der Einheit": ["SEE1", "  ", "", None],
            "Inbetriebnahmedatum der Einheit": ["1/26/2026", "2026-01-26", "13/01/2026", "   "],
            "Nettonennleistung der Einheit": ["10", "0", "-5", "abc"],
            "Bundesland": ["NRW", "NRW", "NRW", "NRW"],
            "Postleitzahl": ["58095", "58095", "58095", "58095"],
            "Energieträger": ["Solar", "Solar", "Solar", "Solar"],
        }
    )
    batch = LoadedBatch(source_path=csv_path, dataframe=df)
    result = validate_record_quality(batch)

    assert result["valid"] is False
    counts = result["issue_counts"]
    assert counts["missing_identifier"] == 3  # rows 1, 2, 3
    assert counts["missing_date"] == 1  # row 3
    assert counts["invalid_date"] == 2  # rows 1 (2026-01-26), 2 (13/01/2026)
    assert counts["missing_capacity"] == 0
    assert counts["invalid_capacity"] == 3  # rows 1 (0), 2 (-5), 3 (abc)

    # Check non-mutation
    assert len(df) == 4


def test_validate_cross_batch_duplicates(tmp_path):
    path1 = tmp_path / "batch1.csv"
    path2 = tmp_path / "batch2.csv"

    df1 = pd.DataFrame(
        {
            "MaStR-Nr. der Einheit": [" SEE1 ", "SEE2", "SEE1", "  "],
            "Inbetriebnahmedatum der Einheit": ["1/1/2026", "1/2/2026", "1/3/2026", "1/4/2026"],
            "Nettonennleistung der Einheit": ["10", "20", "30", "40"],
            "Bundesland": ["NRW", "NRW", "NRW", "NRW"],
            "Postleitzahl": ["58095", "58095", "58095", "58095"],
            "Energieträger": ["Solar", "Solar", "Solar", "Solar"],
        }
    )
    df2 = pd.DataFrame(
        {
            "MaStR-Nr. der Einheit": ["SEE2", "SEE3", "SEE1"],
            "Inbetriebnahmedatum der Einheit": ["1/5/2026", "1/6/2026", "1/7/2026"],
            "Nettonennleistung der Einheit": ["50", "60", "70"],
            "Bundesland": ["NRW", "NRW", "NRW"],
            "Postleitzahl": ["58095", "58095", "58095"],
            "Energieträger": ["Solar", "Solar", "Solar"],
        }
    )

    b1 = LoadedBatch(source_path=path1, dataframe=df1)
    b2 = LoadedBatch(source_path=path2, dataframe=df2)

    dup_result = validate_cross_batch_duplicates([b1, b2])

    # "SEE1" occurs 3 times (row 0 in b1, row 2 in b1, row 2 in b2)
    # "SEE2" occurs 2 times (row 1 in b1, row 0 in b2)
    # "SEE3" occurs 1 time (row 1 in b2) - not duplicated
    # Missing ID "  " is ignored by duplicate check.
    assert dup_result["duplicate_identifier_count"] == 2
    assert dup_result["excess_duplicate_record_count"] == (3 - 1) + (2 - 1)  # 2 + 1 = 3
    
    affected = dup_result["affected_records"]
    assert len(affected) == 5  # 3 for SEE1 + 2 for SEE2

    # Check SEE1 occurrences
    see1_recs = [r for r in affected if r["identifier"] == "SEE1"]
    assert len(see1_recs) == 3
    assert see1_recs[0] == {"identifier": "SEE1", "source_path": str(path1), "row_index": 0, "occurrence_count": 3}
    assert see1_recs[1] == {"identifier": "SEE1", "source_path": str(path1), "row_index": 2, "occurrence_count": 3}
    assert see1_recs[2] == {"identifier": "SEE1", "source_path": str(path2), "row_index": 2, "occurrence_count": 3}

    # Check SEE2 occurrences
    see2_recs = [r for r in affected if r["identifier"] == "SEE2"]
    assert len(see2_recs) == 2
    assert see2_recs[0] == {"identifier": "SEE2", "source_path": str(path1), "row_index": 1, "occurrence_count": 2}
    assert see2_recs[1] == {"identifier": "SEE2", "source_path": str(path2), "row_index": 0, "occurrence_count": 2}
