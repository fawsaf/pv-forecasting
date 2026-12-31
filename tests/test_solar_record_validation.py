import pandas as pd
from pathlib import Path
import pytest

from forecasting.solar_import import (
    LoadedBatch,
    validate_record_quality,
    validate_cross_batch_duplicates,
)


def test_record_validation_valid_records(tmp_path):
    csv_path = tmp_path / "valid.csv"
    df = pd.DataFrame(
        {
            "MaStR-Nr. der Einheit": ["SEE123", "SEE456"],
            "Inbetriebnahmedatum der Einheit": ["1/26/2026", "12/31/2025"],
            "Nettonennleistung der Einheit": ["15", "9,7"],
            "Bundesland": ["NRW", "NRW"],
            "Postleitzahl": ["58095", "58097"],
            "Energieträger": ["Solar", "Solar"],
        }
    )
    batch = LoadedBatch(source_path=csv_path, dataframe=df)
    result = validate_record_quality(batch)
    assert result["valid"] is True
    assert result["issue_counts"]["missing_identifier"] == 0
    assert result["issue_counts"]["missing_date"] == 0
    assert result["issue_counts"]["invalid_date"] == 0
    assert result["issue_counts"]["missing_capacity"] == 0
    assert result["issue_counts"]["invalid_capacity"] == 0


def test_record_validation_invalid_and_missing(tmp_path):
    csv_path = tmp_path / "invalid.csv"
    df = pd.DataFrame(
        {
            "MaStR-Nr. der Einheit": ["", "SEE2", "SEE3"],
            "Inbetriebnahmedatum der Einheit": ["1/26/2026", "invalid-date", None],
            "Nettonennleistung der Einheit": ["0", "-2.5", "abc"],
            "Bundesland": ["NRW", "NRW", "NRW"],
            "Postleitzahl": ["58095", "58095", "58095"],
            "Energieträger": ["Solar", "Solar", "Solar"],
        }
    )
    batch = LoadedBatch(source_path=csv_path, dataframe=df)
    result = validate_record_quality(batch)
    assert result["valid"] is False
    counts = result["issue_counts"]
    assert counts["missing_identifier"] == 1
    assert counts["invalid_date"] == 1
    assert counts["missing_date"] == 1
    assert counts["invalid_capacity"] == 3
