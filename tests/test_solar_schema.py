from forecasting.solar_schema import (
    IMPORTANT_OPTIONAL_COLUMNS,
    OBSERVED_COMMISSIONING_DATE_FORMAT,
    OBSERVED_CSV_DELIMITER,
    OBSERVED_CSV_ENCODING,
    OBSERVED_DECIMAL_SEPARATOR,
    PRESERVE_ADDITIONAL_COLUMNS,
    REQUIRED_COLUMNS,
)


def test_required_columns_match_approved_schema():
    assert REQUIRED_COLUMNS == [
        "MaStR-Nr. der Einheit",
        "Inbetriebnahmedatum der Einheit",
        "Nettonennleistung der Einheit",
        "Bundesland",
        "Postleitzahl",
        "Energieträger",
    ]


def test_important_optional_columns_match_approved_list():
    assert IMPORTANT_OPTIONAL_COLUMNS == [
        "Gemeindeschlüssel",
        "Gemeinde",
        "Landkreis",
        "Betriebs-Status",
        "Bruttoleistung der Einheit",
    ]


def test_schema_preserves_all_additional_columns():
    # All other additional columns must be preserved, not only the important ones.
    assert PRESERVE_ADDITIONAL_COLUMNS is True


def test_observed_csv_format_constants_are_distinct_from_import_logic():
    assert OBSERVED_CSV_ENCODING == "utf-8-sig"
    assert OBSERVED_CSV_DELIMITER == ";"
    assert OBSERVED_COMMISSIONING_DATE_FORMAT == "M/D/YYYY"
    assert OBSERVED_DECIMAL_SEPARATOR == ","


def test_required_and_important_optional_columns_do_not_overlap():
    assert set(REQUIRED_COLUMNS).isdisjoint(IMPORTANT_OPTIONAL_COLUMNS)


def test_schema_definitions_are_non_empty_and_unique():
    assert len(REQUIRED_COLUMNS) == 6
    assert len(IMPORTANT_OPTIONAL_COLUMNS) == 5
    assert len(REQUIRED_COLUMNS) == len(set(REQUIRED_COLUMNS))
    assert len(IMPORTANT_OPTIONAL_COLUMNS) == len(set(IMPORTANT_OPTIONAL_COLUMNS))
