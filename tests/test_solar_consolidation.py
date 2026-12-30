from pathlib import Path

import pandas as pd
import pytest

from forecasting.solar_import import LoadedBatch, consolidate_batches, validate_batch_schema
from forecasting.solar_schema import REQUIRED_COLUMNS

ID = "MaStR-Nr. der Einheit"
DATE = "Inbetriebnahmedatum der Einheit"
CAPACITY = "Nettonennleistung der Einheit"
STATE = "Bundesland"
ZIP = "Postleitzahl"
ENERGY = "Energieträger"
GEMEINDESCHLUESSEL = "Gemeindeschlüssel"
GEMEINDE = "Gemeinde"
LANDKREIS = "Landkreis"
BETRIEBS_STATUS = "Betriebs-Status"
BRUTTO = "Bruttoleistung der Einheit"
EXTRA = "Zusätzliche Spalte"
EXTRA_2 = "Noch Eine Spalte"

FULL_COLUMNS = list(REQUIRED_COLUMNS) + [
    GEMEINDESCHLUESSEL,
    GEMEINDE,
    LANDKREIS,
    BETRIEBS_STATUS,
    BRUTTO,
    EXTRA,
    EXTRA_2,
]


def make_row(identifier: str, **overrides: str) -> dict[str, str]:
    row = {
        ID: identifier,
        DATE: "1/26/2026",
        CAPACITY: "9,7",
        STATE: "Nordrhein-Westfalen",
        ZIP: "059368",
        ENERGY: "Solare Strahlungsenergie",
        GEMEINDESCHLUESSEL: "05978040",
        GEMEINDE: "Werne",
        LANDKREIS: "Unna",
        BETRIEBS_STATUS: "In Betrieb",
        BRUTTO: "17,78",
        EXTRA: f"extra-{identifier}",
        EXTRA_2: f"other-{identifier}",
    }
    row.update(overrides)
    return row


def make_batch(
    source_name: str,
    columns: list[str],
    rows: list[dict[str, str]],
) -> LoadedBatch:
    return LoadedBatch(
        source_path=Path(source_name),
        dataframe=pd.DataFrame(
            [{column: row[column] for column in columns} for row in rows],
            columns=columns,
            dtype=object,
        ),
    )


def valid_schemas(batches: list[LoadedBatch]) -> list[dict]:
    return [validate_batch_schema(batch) for batch in batches]


def test_successful_batch_merging_and_record_count_consistency():
    # Scenarios: Successful batch merging; Record count consistency
    batch_1 = make_batch("batch_1.csv", list(REQUIRED_COLUMNS), [make_row("SEE1"), make_row("SEE2")])
    batch_2 = make_batch(
        "batch_2.csv",
        [GEMEINDE] + list(reversed(REQUIRED_COLUMNS)),
        [make_row("SEE3", **{CAPACITY: "1,98"})],
    )
    batch_3 = make_batch(
        "batch_3.csv",
        [EXTRA] + list(REQUIRED_COLUMNS),
        [make_row("SEE4"), make_row("SEE5"), make_row("SEE6", **{CAPACITY: "15"})],
    )
    batches = [batch_1, batch_2, batch_3]
    schemas = valid_schemas(batches)
    assert all(schema["valid"] is True for schema in schemas)

    result = consolidate_batches(batches, schemas)

    assert type(result) is pd.DataFrame
    assert all(result is not batch.dataframe for batch in batches)
    assert len(result) == 2 + 1 + 3 == sum(len(batch.dataframe) for batch in batches)
    assert list(result.index) == list(range(6))
    assert result[ID].tolist() == ["SEE1", "SEE2", "SEE3", "SEE4", "SEE5", "SEE6"]
    assert result[CAPACITY].tolist() == ["9,7", "9,7", "1,98", "9,7", "9,7", "15"]
    assert result[DATE].tolist() == ["1/26/2026"] * 6
    assert set(REQUIRED_COLUMNS).issubset(result.columns)
    assert GEMEINDE in result.columns
    assert EXTRA in result.columns


def test_additional_columns_and_order_align_deterministically():
    # Scenario: Additional columns and order align deterministically
    first_columns = [ENERGY, ID, GEMEINDE, DATE, CAPACITY, STATE, ZIP]
    second_columns = [LANDKREIS, EXTRA] + list(REQUIRED_COLUMNS)
    third_columns = [EXTRA_2, BETRIEBS_STATUS, BRUTTO] + list(REQUIRED_COLUMNS)

    batch_1 = make_batch("batch_1.csv", first_columns, [make_row("SEE1")])
    batch_2 = make_batch("batch_2.csv", second_columns, [make_row("SEE2")])
    batch_3 = make_batch("batch_3.csv", third_columns, [make_row("SEE3")])
    batches = [batch_1, batch_2, batch_3]

    result = consolidate_batches(batches, valid_schemas(batches))

    expected_columns = first_columns + [LANDKREIS, EXTRA, EXTRA_2, BETRIEBS_STATUS, BRUTTO]
    assert list(result.columns) == expected_columns
    assert [column for column in result.columns if column in REQUIRED_COLUMNS] == [
        ENERGY,
        ID,
        DATE,
        CAPACITY,
        STATE,
        ZIP,
    ]
    assert list(result.index) == [0, 1, 2]


def test_absent_column_cells_are_padded_with_pandas_missing_values():
    # Scenario: Additional columns and order align deterministically (padding)
    columns_1 = list(REQUIRED_COLUMNS) + [GEMEINDE]
    columns_2 = list(REQUIRED_COLUMNS) + [EXTRA]
    batch_1 = make_batch(
        "batch_1.csv",
        columns_1,
        [make_row("SEE1", **{GEMEINDE: "Werne"}), make_row("SEE2", **{GEMEINDE: ""})],
    )
    batch_2 = make_batch(
        "batch_2.csv",
        columns_2,
        [make_row("SEE3", **{EXTRA: "extra-SEE3"})],
    )
    batches = [batch_1, batch_2]

    result = consolidate_batches(batches, valid_schemas(batches))

    assert list(result.columns) == columns_1 + [EXTRA]
    assert list(result.index) == [0, 1, 2]
    # Only the cells for columns absent from a batch are pd.isna.
    expected_present = [
        {column: True for column in columns_1},
        {column: True for column in columns_1},
        {column: True for column in columns_2},
    ]
    for row_position, present_columns in enumerate(expected_present):
        for column in result.columns:
            cell = result.iloc[row_position][column]
            assert bool(pd.isna(cell)) is (column not in present_columns)
    # Blank source strings stay strings and are not coerced to missing values.
    assert result.iloc[1][GEMEINDE] == ""
    assert type(result.iloc[1][GEMEINDE]) is str
    assert result.iloc[2][EXTRA] == "extra-SEE3"
    assert result.iloc[0][GEMEINDE] == "Werne"


def test_invalid_batch_prevents_merging():
    # Scenario: Invalid batch prevents merging
    batch_1 = make_batch("batch_1.csv", list(REQUIRED_COLUMNS), [make_row("SEE1")])
    missing_columns = [DATE, ENERGY]
    invalid_columns = [column for column in REQUIRED_COLUMNS if column not in missing_columns]
    batch_2 = make_batch("batch_2.csv", invalid_columns, [make_row("SEE2")])
    batch_3 = make_batch("batch_3.csv", list(REQUIRED_COLUMNS), [make_row("SEE3")])
    batches = [batch_1, batch_2, batch_3]
    schemas = valid_schemas(batches)
    assert schemas[1]["missing_required_columns"] == missing_columns

    with pytest.raises(ValueError) as exc_info:
        consolidate_batches(batches, schemas)

    message = str(exc_info.value)
    assert "batch_2.csv" in message
    assert DATE in message
    assert ENERGY in message
    assert "batch_1.csv" not in message
    assert "batch_3.csv" not in message


def test_multiple_invalid_batches_are_all_listed_in_error():
    # Scenario: Invalid batch prevents merging (all-or-nothing)
    batch_1 = make_batch("bad_1.csv", [ID, STATE], [make_row("SEE1")])
    batch_2 = make_batch("bad_2.csv", [DATE, ZIP], [make_row("SEE2")])
    batches = [batch_1, batch_2]
    schemas = valid_schemas(batches)

    with pytest.raises(ValueError) as exc_info:
        consolidate_batches(batches, schemas)

    message = str(exc_info.value)
    assert "bad_1.csv" in message
    assert "bad_2.csv" in message
    for column in schemas[0]["missing_required_columns"]:
        assert column in message
    for column in schemas[1]["missing_required_columns"]:
        assert column in message


@pytest.mark.parametrize("invalid_valid", [False, None, 1, "True"])
def test_strict_boolean_valid_required(invalid_valid):
    # Design requirement: valid must be boolean True, not merely truthy.
    batch_1 = make_batch("batch_1.csv", list(REQUIRED_COLUMNS), [make_row("SEE1")])
    batch_2 = make_batch("batch_2.csv", list(REQUIRED_COLUMNS), [make_row("SEE2")])
    batches = [batch_1, batch_2]
    schemas = valid_schemas(batches)
    schemas[1]["valid"] = invalid_valid

    with pytest.raises(ValueError) as exc_info:
        consolidate_batches(batches, schemas)

    assert "batch_2.csv" in str(exc_info.value)


@pytest.mark.parametrize("result_count", [0, 1, 3])
def test_schema_results_length_mismatch_raises_value_error(result_count):
    # Scenario: Schema results do not match supplied batches (length)
    batch_1 = make_batch("batch_1.csv", list(REQUIRED_COLUMNS), [make_row("SEE1")])
    batch_2 = make_batch("batch_2.csv", list(REQUIRED_COLUMNS), [make_row("SEE2")])
    batches = [batch_1, batch_2]
    schemas = valid_schemas(batches)
    if result_count < len(schemas):
        schemas = schemas[:result_count]
    else:
        schemas = schemas + [dict(schemas[0], source_path="extra.csv")]

    assert len(schemas) == result_count
    with pytest.raises(ValueError):
        consolidate_batches(batches, schemas)


def test_schema_results_source_path_order_mismatch_raises_value_error():
    # Scenario: Schema results do not match supplied batches (order/path)
    batch_1 = make_batch("batch_1.csv", list(REQUIRED_COLUMNS), [make_row("SEE1")])
    batch_2 = make_batch("batch_2.csv", list(REQUIRED_COLUMNS), [make_row("SEE2")])
    batches = [batch_1, batch_2]
    schemas = valid_schemas(batches)

    with pytest.raises(ValueError):
        consolidate_batches(batches, list(reversed(schemas)))

    swapped_path_schema = dict(schemas[0], source_path="other.csv")
    with pytest.raises(ValueError):
        consolidate_batches(batches, [swapped_path_schema, schemas[1]])


def test_record_level_issues_and_source_values_are_preserved_unchanged():
    # Scenario: Record-level data quality issues
    columns = FULL_COLUMNS
    messy_rows = [
        make_row(
            "",
            **{DATE: "", CAPACITY: "", GEMEINDE: "", EXTRA: "  ", BRUTTO: "0"},
        ),
        make_row(
            "   ",
            **{
                DATE: "31/2/2026",
                CAPACITY: "0",
                STATE: " NRW ",
                GEMEINDE: " Werne ",
                BRUTTO: "-1,5",
            },
        ),
        make_row(
            "SEE-BAD",
            **{DATE: "not-a-date", CAPACITY: "1.234,56", BRUTTO: "1,234.5"},
        ),
        make_row(
            "SEE-NEG",
            **{DATE: "2026-01-26", CAPACITY: "-3", BRUTTO: "NaN"},
        ),
    ]
    batch_1 = make_batch("batch_1.csv", columns, messy_rows[:2])
    batch_2 = make_batch("batch_2.csv", list(reversed(columns)), messy_rows[2:])
    batches = [batch_1, batch_2]

    result = consolidate_batches(batches, valid_schemas(batches))

    assert len(result) == 4
    assert list(result.columns) == columns
    assert result[ID].tolist() == ["", "   ", "SEE-BAD", "SEE-NEG"]
    assert result[DATE].tolist() == ["", "31/2/2026", "not-a-date", "2026-01-26"]
    assert result[CAPACITY].tolist() == ["", "0", "1.234,56", "-3"]
    assert result[STATE].tolist() == ["Nordrhein-Westfalen", " NRW ", "Nordrhein-Westfalen", "Nordrhein-Westfalen"]
    assert result[GEMEINDE].tolist() == ["", " Werne ", "Werne", "Werne"]
    assert result[BRUTTO].tolist() == ["0", "-1,5", "1,234.5", "NaN"]
    assert result[EXTRA].tolist() == ["  ", "extra-   ", "extra-SEE-BAD", "extra-SEE-NEG"]
    assert all(
        type(value) is str
        for column in columns
        for value in result[column].tolist()
    )


def test_repeated_identifiers_within_and_across_batches_are_preserved():
    # Scenario: Record-level data quality issues (cross-batch repeated-ID preservation)
    batch_1 = make_batch(
        "batch_1.csv",
        list(REQUIRED_COLUMNS),
        [
            make_row("SEE900"),
            make_row("SEE900", **{CAPACITY: "10,5"}),
            make_row(" SEE900 "),
        ],
    )
    batch_2 = make_batch(
        "batch_2.csv",
        list(reversed(REQUIRED_COLUMNS)),
        [make_row("SEE900", **{CAPACITY: "0"}), make_row("SEE901")],
    )
    batches = [batch_1, batch_2]

    result = consolidate_batches(batches, valid_schemas(batches))

    assert len(result) == 5
    assert result[ID].tolist() == ["SEE900", "SEE900", " SEE900 ", "SEE900", "SEE901"]
    assert result[CAPACITY].tolist() == ["9,7", "10,5", "9,7", "0", "9,7"]
    assert list(result.index) == [0, 1, 2, 3, 4]


def test_input_dataframes_are_not_mutated_on_success():
    batch_1 = make_batch(
        "batch_1.csv",
        list(REQUIRED_COLUMNS) + [GEMEINDE],
        [make_row("SEE1"), make_row("SEE2", **{GEMEINDE: ""})],
    )
    batch_2 = make_batch(
        "batch_2.csv",
        [EXTRA] + list(reversed(REQUIRED_COLUMNS)),
        [make_row("SEE1", **{CAPACITY: "0"})],
    )
    batches = [batch_1, batch_2]
    originals = [batch.dataframe.copy(deep=True) for batch in batches]
    original_columns = [list(batch.dataframe.columns) for batch in batches]
    original_indices = [list(batch.dataframe.index) for batch in batches]

    result = consolidate_batches(batches, valid_schemas(batches))

    assert type(result) is pd.DataFrame
    for batch, original, columns, index in zip(
        batches, originals, original_columns, original_indices
    ):
        assert batch.dataframe.equals(original)
        assert list(batch.dataframe.columns) == columns
        assert list(batch.dataframe.index) == index
        assert list(batch.dataframe.dtypes) == list(original.dtypes)


def test_input_dataframes_are_not_mutated_on_failure():
    batch_1 = make_batch("batch_1.csv", list(REQUIRED_COLUMNS), [make_row("SEE1")])
    batch_2 = make_batch("batch_2.csv", [ID, STATE], [make_row("SEE2")])
    batches = [batch_1, batch_2]
    originals = [batch.dataframe.copy(deep=True) for batch in batches]

    with pytest.raises(ValueError):
        consolidate_batches(batches, valid_schemas(batches))

    with pytest.raises(ValueError):
        consolidate_batches(batches, valid_schemas(batches)[:1])

    for batch, original in zip(batches, originals):
        assert batch.dataframe.equals(original)


def test_non_default_input_indices_are_reset_without_mutating_inputs():
    batch_1 = make_batch("batch_1.csv", list(REQUIRED_COLUMNS), [make_row("SEE1"), make_row("SEE2")])
    batch_1.dataframe.index = [10, 10]
    batch_2 = make_batch("batch_2.csv", list(REQUIRED_COLUMNS), [make_row("SEE3")])
    batch_2.dataframe.index = ["custom"]
    batches = [batch_1, batch_2]
    originals = [batch.dataframe.copy(deep=True) for batch in batches]

    result = consolidate_batches(batches, valid_schemas(batches))

    assert list(result.index) == [0, 1, 2]
    assert result[ID].tolist() == ["SEE1", "SEE2", "SEE3"]
    for batch, original in zip(batches, originals):
        assert batch.dataframe.equals(original)
