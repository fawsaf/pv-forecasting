import pandas as pd

from forecasting.solar_import import LoadedBatch, validate_batch_schema
from forecasting.solar_schema import IMPORTANT_OPTIONAL_COLUMNS, REQUIRED_COLUMNS


def make_batch(
    columns: list[str],
    rows: list[dict[str, str]] | None = None,
    source_path: str = "batch.csv",
) -> LoadedBatch:
    data = rows or []
    return LoadedBatch(
        source_path=pd.io.common.os.PathLike.__class__ and __import__("pathlib").Path(source_path),  # type: ignore[attr-defined]
        dataframe=pd.DataFrame(data, columns=columns),
    )


def make_simple_batch(columns: list[str], source_path: str = "batch.csv") -> LoadedBatch:
    from pathlib import Path

    row = {column: f"value-{i}" for i, column in enumerate(columns)}
    return LoadedBatch(source_path=Path(source_path), dataframe=pd.DataFrame([row], columns=columns))


def test_validate_batch_schema_all_required_columns_present():
    # Scenario: All required columns are present
    batch = make_simple_batch(list(REQUIRED_COLUMNS), source_path="valid.csv")
    original_columns = list(batch.dataframe.columns)
    original_rows = batch.dataframe.to_dict(orient="records")

    result = validate_batch_schema(batch)

    assert result == {
        "source_path": "valid.csv",
        "valid": True,
        "record_count": 1,
        "columns": list(REQUIRED_COLUMNS),
        "missing_required_columns": [],
        "additional_columns": [],
    }
    assert list(result.keys()) == [
        "source_path",
        "valid",
        "record_count",
        "columns",
        "missing_required_columns",
        "additional_columns",
    ]
    assert type(result["source_path"]) is str
    assert type(result["valid"]) is bool
    assert type(result["record_count"]) is int
    assert type(result["columns"]) is list
    assert type(result["missing_required_columns"]) is list
    assert type(result["additional_columns"]) is list
    assert list(batch.dataframe.columns) == original_columns
    assert batch.dataframe.to_dict(orient="records") == original_rows


def test_validate_batch_schema_missing_required_columns_reported_in_required_order():
    # Scenario: A required column is missing
    columns = [
        "Postleitzahl",
        "Bundesland",
        "MaStR-Nr. der Einheit",
        "Nettonennleistung der Einheit",
    ]  # missing Inbetriebnahmedatum and Energieträger
    batch = make_simple_batch(columns, source_path="missing.csv")
    original = batch.dataframe.copy(deep=True)

    result = validate_batch_schema(batch)

    assert result["source_path"] == "missing.csv"
    assert result["valid"] is False
    assert result["record_count"] == 1
    assert result["columns"] == columns
    assert result["missing_required_columns"] == [
        "Inbetriebnahmedatum der Einheit",
        "Energieträger",
    ]
    assert result["additional_columns"] == []
    assert batch.dataframe.equals(original)
    assert list(batch.dataframe.columns) == columns


def test_validate_batch_schema_accepts_and_reports_all_additional_columns_in_batch_order():
    # Scenario: Batches contain all required columns (additional columns accepted/reported)
    columns = [
        REQUIRED_COLUMNS[0],
        "Zusätzliche Spalte",
        REQUIRED_COLUMNS[1],
        "Gemeindeschlüssel",
        REQUIRED_COLUMNS[2],
        "Gemeinde",
        "Landkreis",
        REQUIRED_COLUMNS[3],
        "Betriebs-Status",
        REQUIRED_COLUMNS[4],
        "Bruttoleistung der Einheit",
        REQUIRED_COLUMNS[5],
        "Noch Eine Spalte",
    ]
    # Every extra column in original batch order (including important optional columns and others).
    extra_columns = [
        "Zusätzliche Spalte",
        "Gemeindeschlüssel",
        "Gemeinde",
        "Landkreis",
        "Betriebs-Status",
        "Bruttoleistung der Einheit",
        "Noch Eine Spalte",
    ]
    batch = make_simple_batch(columns, source_path="extra.csv")
    original = batch.dataframe.copy(deep=True)

    result = validate_batch_schema(batch)

    assert result["valid"] is True
    assert result["missing_required_columns"] == []
    assert result["additional_columns"] == extra_columns
    # Ensure all important optional columns are reported when present as extras.
    assert set(IMPORTANT_OPTIONAL_COLUMNS).issubset(result["additional_columns"])
    assert batch.dataframe.equals(original)


def test_validate_batch_schema_returns_result_for_each_batch_when_one_is_invalid():
    # Scenario: A batch is missing required columns (among several supplied batches)
    from pathlib import Path

    valid_columns = list(REQUIRED_COLUMNS) + ["Gemeinde"]
    invalid_columns = ["MaStR-Nr. der Einheit", "Bundesland", "Gemeinde"]  # missing 4 required
    valid_after_columns = ["Gemeinde"] + list(reversed(REQUIRED_COLUMNS))

    batches = [
        LoadedBatch(
            source_path=Path("batch_1.csv"),
            dataframe=pd.DataFrame([{"c": "1"}], columns=["c"]).drop(columns=["c"]).assign(
                **{col: [f"v1-{i}"] for i, col in enumerate(valid_columns)}
            )[valid_columns],
        ),
        LoadedBatch(
            source_path=Path("batch_2.csv"),
            dataframe=pd.DataFrame(
                [{col: f"v2-{i}" for i, col in enumerate(invalid_columns)}],
                columns=invalid_columns,
            ),
        ),
        LoadedBatch(
            source_path=Path("batch_3.csv"),
            dataframe=pd.DataFrame(
                [{col: f"v3-{i}" for i, col in enumerate(valid_after_columns)}],
                columns=valid_after_columns,
            ),
        ),
    ]
    originals = [batch.dataframe.copy(deep=True) for batch in batches]

    results = [validate_batch_schema(batch) for batch in batches]

    assert [result["source_path"] for result in results] == [
        "batch_1.csv",
        "batch_2.csv",
        "batch_3.csv",
    ]
    assert [result["valid"] for result in results] == [True, False, True]

    assert results[0]["missing_required_columns"] == []
    assert results[0]["additional_columns"] == ["Gemeinde"]

    assert results[1]["missing_required_columns"] == [
        "Inbetriebnahmedatum der Einheit",
        "Nettonennleistung der Einheit",
        "Postleitzahl",
        "Energieträger",
    ]
    assert results[1]["additional_columns"] == ["Gemeinde"]

    assert results[2]["missing_required_columns"] == []
    assert results[2]["additional_columns"] == ["Gemeinde"]

    for batch, original in zip(batches, originals):
        assert batch.dataframe.equals(original)


def test_validate_batch_schema_accepts_different_column_order():
    # Scenario: Batch column order differs
    reordered = list(reversed(REQUIRED_COLUMNS))
    batch = make_simple_batch(reordered, source_path="reordered.csv")
    original = batch.dataframe.copy(deep=True)

    result = validate_batch_schema(batch)

    assert result["valid"] is True
    assert result["missing_required_columns"] == []
    assert result["additional_columns"] == []
    assert result["columns"] == reordered
    assert batch.dataframe.equals(original)


def test_validate_batch_schema_uses_custom_required_columns_parameter():
    from pathlib import Path

    columns = ["A", "C", "D"]
    batch = LoadedBatch(
        source_path=Path("custom.csv"),
        dataframe=pd.DataFrame([{"A": "1", "C": "2", "D": "3"}], columns=columns),
    )
    original = batch.dataframe.copy(deep=True)

    result = validate_batch_schema(batch, required_columns=("A", "B", "C"))

    assert result["valid"] is False
    assert result["missing_required_columns"] == ["B"]
    assert result["additional_columns"] == ["D"]
    assert result["columns"] == columns
    assert batch.dataframe.equals(original)