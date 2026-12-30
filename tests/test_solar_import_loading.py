import csv
import io
from pathlib import Path

import pandas as pd
import pytest

from forecasting.solar_import import LoadedBatch, load_solar_csv_batches
from forecasting.solar_schema import (
    IMPORTANT_OPTIONAL_COLUMNS,
    OBSERVED_CSV_DELIMITER,
    REQUIRED_COLUMNS,
)

EXTRA_COLUMN = "Zusätzliche Spalte"
ALL_COLUMNS = REQUIRED_COLUMNS + IMPORTANT_OPTIONAL_COLUMNS + [EXTRA_COLUMN]


def write_csv(
    tmp_path: Path,
    name: str,
    rows: list[dict[str, str]],
    *,
    columns: list[str] | None = None,
    encoding: str = "utf-8",
    delimiter: str = OBSERVED_CSV_DELIMITER,
    bom: bool = True,
) -> Path:
    column_names = list(columns if columns is not None else ALL_COLUMNS)
    buffer = io.StringIO()
    writer = csv.writer(
        buffer, delimiter=delimiter, quoting=csv.QUOTE_ALL, lineterminator="\n"
    )
    writer.writerow(column_names)
    for row in rows:
        writer.writerow([row.get(column, "") for column in column_names])
    prefix = b"\xef\xbb\xbf" if bom else b""
    path = tmp_path / name
    path.write_bytes(prefix + buffer.getvalue().encode(encoding))
    return path


def make_row(identifier: str, capacity: str = "9,7", **overrides: str) -> dict[str, str]:
    row = {
        "MaStR-Nr. der Einheit": identifier,
        "Inbetriebnahmedatum der Einheit": "1/26/2026",
        "Nettonennleistung der Einheit": capacity,
        "Bundesland": "Nordrhein-Westfalen",
        "Postleitzahl": "059368",
        "Energieträger": "Solare Strahlungsenergie",
        "Gemeindeschlüssel": "05978040",
        "Gemeinde": "Werne",
        "Landkreis": "Unna",
        "Betriebs-Status": "In Betrieb",
        "Bruttoleistung der Einheit": "17,78",
        EXTRA_COLUMN: f"extra-{identifier}",
    }
    row.update(overrides)
    return row


def test_load_single_csv_batch(tmp_path):
    # Scenario: Import a single valid CSV batch
    expected_row = make_row("SEE906785126655", **{EXTRA_COLUMN: ""})
    path = write_csv(tmp_path, "batch_1.csv", [expected_row])

    batches = load_solar_csv_batches([path])

    assert len(batches) == 1
    batch = batches[0]
    assert isinstance(batch, LoadedBatch)
    assert batch.source_path == path
    assert list(batch.dataframe.columns) == ALL_COLUMNS
    assert batch.dataframe.to_dict(orient="records") == [expected_row]
    assert all(pd.api.types.is_string_dtype(dtype) for dtype in batch.dataframe.dtypes)


def test_load_multiple_csv_batches(tmp_path):
    # Scenario: Import multiple valid CSV batches
    rows_1 = [make_row("SEE1"), make_row("SEE2", capacity="1,98")]
    rows_2 = [make_row("SEE3", capacity="0,8")]
    rows_3 = [make_row("SEE4"), make_row("SEE5"), make_row("SEE6", capacity="15")]
    reordered_columns = list(reversed(ALL_COLUMNS))

    path_1 = write_csv(tmp_path, "batch_1.csv", rows_1)
    path_2 = write_csv(tmp_path, "batch_2.csv", rows_2, columns=reordered_columns)
    path_3 = write_csv(tmp_path, "batch_3.csv", rows_3, columns=ALL_COLUMNS[:8])

    batches = load_solar_csv_batches([path_1, path_2, path_3])

    assert [batch.source_path for batch in batches] == [path_1, path_2, path_3]
    assert [len(batch.dataframe) for batch in batches] == [2, 1, 3]
    assert batches[0].dataframe.to_dict(orient="records") == rows_1
    assert list(batches[1].dataframe.columns) == reordered_columns
    assert batches[1].dataframe.to_dict(orient="records") == rows_2
    assert list(batches[2].dataframe.columns) == ALL_COLUMNS[:8]
    assert batches[2].dataframe.to_dict(orient="records") == [
        {key: row[key] for key in ALL_COLUMNS[:8]} for row in rows_3
    ]


def test_load_missing_file_raises_file_not_found_error(tmp_path):
    # Scenario: Input file does not exist
    valid_path = write_csv(tmp_path, "valid.csv", [make_row("SEE1")])
    missing_path = tmp_path / "does_not_exist.csv"

    with pytest.raises(FileNotFoundError) as single_exc:
        load_solar_csv_batches([missing_path])
    assert str(missing_path) in str(single_exc.value)

    with pytest.raises(FileNotFoundError) as mixed_exc:
        load_solar_csv_batches([valid_path, missing_path])
    assert str(missing_path) in str(mixed_exc.value)


def test_load_directory_raises_is_a_directory_error(tmp_path):
    path = write_csv(tmp_path, "valid.csv", [make_row("SEE1")])
    directory = tmp_path / "subdir"
    directory.mkdir()

    with pytest.raises(IsADirectoryError) as exc_info:
        load_solar_csv_batches([path, directory])
    assert str(directory) in str(exc_info.value)


def test_load_inaccessible_file_raises_permission_error(tmp_path, monkeypatch):
    path = write_csv(tmp_path, "inaccessible.csv", [make_row("SEE1")])
    original_error = PermissionError("Permission denied")

    def fail_read(*args, **kwargs):
        raise original_error

    monkeypatch.setattr("forecasting.solar_import.pd.read_csv", fail_read)

    with pytest.raises(PermissionError) as exc_info:
        load_solar_csv_batches([path])
    assert str(path) in str(exc_info.value)
    assert exc_info.value.__cause__ is original_error


def test_load_decoding_failure_reports_path_and_cause(tmp_path):
    path = tmp_path / "invalid_encoding.csv"
    path.write_bytes(b'\xef\xbb\xbf"MaStR-Nr. der Einheit";"Bundesland"\n"\xff";"NRW"\n')

    with pytest.raises(ValueError) as exc_info:
        load_solar_csv_batches([path])
    assert str(path) in str(exc_info.value)
    assert isinstance(exc_info.value.__cause__, UnicodeDecodeError)


def test_load_parsing_failure_reports_path_and_cause(tmp_path):
    path = tmp_path / "malformed.csv"
    path.write_bytes(b'"MaStR-Nr. der Einheit";"Bundesland"\n"unterminated;NRW\n')

    with pytest.raises(ValueError) as exc_info:
        load_solar_csv_batches([path])
    assert str(path) in str(exc_info.value)
    assert isinstance(exc_info.value.__cause__, pd.errors.ParserError)


def test_load_custom_encoding_and_delimiter(tmp_path):
    expected_row = make_row("SEE7", capacity="12,5")
    path = write_csv(
        tmp_path,
        "custom.csv",
        [expected_row],
        encoding="utf-8",
        delimiter=",",
        bom=False,
    )

    batches = load_solar_csv_batches([path], encoding="utf-8", delimiter=",")

    assert len(batches) == 1
    assert batches[0].dataframe.to_dict(orient="records") == [expected_row]


def test_load_accepts_mixed_str_and_path_inputs(tmp_path):
    path_1 = write_csv(tmp_path, "batch_1.csv", [make_row("SEE1")])
    path_2 = write_csv(tmp_path, "batch_2.csv", [make_row("SEE2")])

    batches = load_solar_csv_batches([str(path_1), path_2])

    assert [batch.source_path for batch in batches] == [path_1, path_2]
    assert all(isinstance(batch.source_path, Path) for batch in batches)
    assert [batch.dataframe["MaStR-Nr. der Einheit"].tolist() for batch in batches] == [
        ["SEE1"],
        ["SEE2"],
    ]


def test_load_rejects_bare_str_or_path_with_type_error(tmp_path):
    path = write_csv(tmp_path, "batch.csv", [make_row("SEE1")])

    with pytest.raises(TypeError):
        load_solar_csv_batches(path)
    with pytest.raises(TypeError):
        load_solar_csv_batches(str(path))


def test_load_rejects_empty_paths_with_value_error():
    with pytest.raises(ValueError):
        load_solar_csv_batches([])
    with pytest.raises(ValueError):
        load_solar_csv_batches(())


def test_loading_preserves_source_files(tmp_path):
    # Scenario: Source files remain unchanged
    path_1 = write_csv(tmp_path, "batch_1.csv", [make_row("SEE1")])
    path_2 = write_csv(tmp_path, "batch_2.csv", [make_row("SEE2")])
    before = {
        path: (path.read_bytes(), path.stat().st_mtime_ns) for path in (path_1, path_2)
    }

    load_solar_csv_batches([path_1, path_2])

    for path, expected in before.items():
        assert (path.read_bytes(), path.stat().st_mtime_ns) == expected
