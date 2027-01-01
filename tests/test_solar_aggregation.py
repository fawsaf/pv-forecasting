import pandas as pd
import pytest

from forecasting.solar_aggregation import (
    build_monthly_installation_timeseries,
    filter_enervie_records,
    filter_nrw_records,
)


def _sample_df(**overrides):
    base = {
        "MaStR-Nr. der Einheit": ["SEE1", "SEE2", "SEE3", "SEE4"],
        "Inbetriebnahmedatum der Einheit": ["1/15/2024", "2/20/2024", "3/10/2024", "4/1/2024"],
        "Nettonennleistung der Einheit": ["10", "5,5", "7.2", "3"],
        "Bundesland": ["Nordrhein-Westfalen"] * 4,
        "Gemeinde": ["Hagen", "Köln", "Herdecke", "Dortmund"],
    }
    base.update(overrides)
    return pd.DataFrame(base)


def test_filter_enervie_records_selects_approved_municipalities_without_mutation():
    df = _sample_df()
    original = df.copy(deep=True)

    result = filter_enervie_records(df)

    assert result["Gemeinde"].tolist() == ["Hagen", "Herdecke"]
    assert result.index.tolist() == [0, 2]
    pd.testing.assert_frame_equal(df, original)
    assert result is not df


def test_filter_enervie_records_trims_whitespace_and_ignores_case():
    df = _sample_df(Gemeinde=["  hagen  ", "LÜDENSCHEID", "schalksmühle", "Münster"])

    result = filter_enervie_records(df)

    assert result["Gemeinde"].tolist() == ["  hagen  ", "LÜDENSCHEID", "schalksmühle"]
    # Original values preserved (no rewriting)
    assert df.loc[0, "Gemeinde"] == "  hagen  "


def test_filter_enervie_records_excludes_non_allow_list_and_missing_values():
    df = _sample_df(Gemeinde=["Hagen", "Hagen am Teutoburger Wald", "", None])
    df.loc[3, "Gemeinde"] = pd.NA

    result = filter_enervie_records(df)

    assert result["Gemeinde"].tolist() == ["Hagen"]


def test_filter_enervie_records_missing_column_raises_clear_error():
    df = _sample_df().drop(columns=["Gemeinde"])

    with pytest.raises(ValueError) as exc:
        filter_enervie_records(df)

    assert "Gemeinde" in str(exc.value)
    assert "missing" in str(exc.value).lower()


def test_filter_enervie_records_empty_result_preserves_columns():
    df = _sample_df().loc[[1, 3]].reset_index(drop=True)
    df["Gemeinde"] = ["Köln", "Dortmund"]

    result = filter_enervie_records(df)

    assert result.empty
    assert list(result.columns) == list(df.columns)


def test_filter_nrw_records_selects_nrw_without_mutation():
    df = _sample_df(Bundesland=["Nordrhein-Westfalen", "Bayern", "Nordrhein-Westfalen", "Hessen"])
    original = df.copy(deep=True)

    result = filter_nrw_records(df)

    assert result["Bundesland"].tolist() == ["Nordrhein-Westfalen", "Nordrhein-Westfalen"]
    assert result.index.tolist() == [0, 2]
    pd.testing.assert_frame_equal(df, original)
    assert result is not df


def test_filter_nrw_records_trims_whitespace_and_ignores_case():
    df = _sample_df(
        Bundesland=[
            "  nordrhein-westfalen  ",
            "NORDRHEIN-WESTFALEN",
            " NordRhein-WestFalen ",
            "Nordrhein-Westfalen (NRW)",
        ]
    )

    result = filter_nrw_records(df)

    assert result["Bundesland"].tolist() == [
        "  nordrhein-westfalen  ",
        "NORDRHEIN-WESTFALEN",
        " NordRhein-WestFalen ",
    ]
    # Original values preserved (no rewriting)
    assert df.loc[0, "Bundesland"] == "  nordrhein-westfalen  "


def test_filter_nrw_records_excludes_non_nrw_and_missing_values():
    df = _sample_df(Bundesland=["Nordrhein-Westfalen", "Bayern", "", None])
    df.loc[3, "Bundesland"] = pd.NA

    result = filter_nrw_records(df)

    assert result["Bundesland"].tolist() == ["Nordrhein-Westfalen"]


def test_filter_nrw_records_missing_column_raises_clear_error():
    df = _sample_df().drop(columns=["Bundesland"])

    with pytest.raises(ValueError) as exc:
        filter_nrw_records(df)

    assert "Bundesland" in str(exc.value)
    assert "missing" in str(exc.value).lower()


def test_filter_nrw_records_empty_result_preserves_columns():
    df = _sample_df(Bundesland=["Bayern", "Hessen", "Sachsen", "Bremen"])
    original = df.copy(deep=True)

    result = filter_nrw_records(df)

    assert result.empty
    assert list(result.columns) == list(df.columns)
    assert result is not df
    pd.testing.assert_frame_equal(df, original)


def test_filter_nrw_records_supports_custom_state_column():
    df = _sample_df().rename(columns={"Bundesland": "State"})

    result = filter_nrw_records(df, state_column="State")

    assert result["State"].tolist() == ["Nordrhein-Westfalen"] * 4

    with pytest.raises(ValueError) as exc:
        filter_nrw_records(df)

    assert "Bundesland" in str(exc.value)


from forecasting.solar_aggregation import _parse_capacity_kw, _parse_commissioning_date


def test_parse_commissioning_date_accepts_strict_mdy_with_whitespace():
    parsed = _parse_commissioning_date(" 1/26/2026 ")
    assert parsed.year == 2026
    assert parsed.month == 1
    assert parsed.day == 26


@pytest.mark.parametrize(
    "value",
    ["", "   ", None, "2026-01-26", "26/1/2026", "1/32/2026", "2/30/2024", "1/1/26", "1/1/2026x"],
)
def test_parse_commissioning_date_rejects_missing_invalid_or_non_calendar(value):
    with pytest.raises(ValueError) as exc:
        _parse_commissioning_date(value)
    msg = str(exc.value)
    assert "commissioning date" in msg.lower()


def test_parse_capacity_accepts_integer_and_decimal_forms_with_whitespace():
    assert _parse_capacity_kw("15") == 15.0
    assert _parse_capacity_kw(" 9,7 ") == 9.7
    assert _parse_capacity_kw("1.98") == 1.98


@pytest.mark.parametrize("value", ["0", "0,0", "-1", "-0.1"])
def test_parse_capacity_rejects_zero_and_negative(value):
    with pytest.raises(ValueError) as exc:
        _parse_capacity_kw(value)
    assert "capacity" in str(exc.value).lower()


@pytest.mark.parametrize("value", ["", "   ", None, "abc", "1.234,56", "1,234.5", "NaN", "inf", "-inf", "nan"])
def test_parse_capacity_rejects_missing_malformed_thousands_and_non_finite(value):
    with pytest.raises(ValueError) as exc:
        _parse_capacity_kw(value)
    assert "capacity" in str(exc.value).lower()


# Task 3.1: monthly installation time-series fixtures and tests.


def _timeseries_df(**overrides):
    base = {
        "MaStR-Nr. der Einheit": ["SEE1", "SEE2", "SEE3", "SEE4", "SEE5", "SEE6"],
        "Inbetriebnahmedatum der Einheit": [
            "1/15/2024",
            "1/26/2024",
            "3/10/2024",
            "3/25/2024",
            "2/20/2024",
            "1/5/2026",
        ],
        "Nettonennleistung der Einheit": ["10", "5,5", "7.2", "3", "100", "50"],
        "Bundesland": ["Nordrhein-Westfalen"] * 5 + ["Bayern"],
        "Gemeinde": ["Hagen", "Herdecke", "Hagen", "Schwerte", "Köln", "München"],
        # Registration dates differ from commissioning dates and MUST be ignored.
        "Registrierungsdatum der Einheit": [
            "12/1/2023",
            "1/1/2024",
            "1/2/2024",
            "2/5/2024",
            "2/1/2024",
            "1/1/2026",
        ],
    }
    base.update(overrides)
    return pd.DataFrame(base)


def _expected_monthly(region, rows):
    return pd.DataFrame(
        {
            "region": [region] * len(rows),
            "month_start": pd.to_datetime([row[0] for row in rows]),
            "newly_commissioned_installations": [row[1] for row in rows],
            "newly_commissioned_capacity_kw": [row[2] for row in rows],
        }
    ).astype(
        {
            "region": "str",
            "month_start": "datetime64[ns]",
            "newly_commissioned_installations": "int64",
            "newly_commissioned_capacity_kw": "float64",
        }
    )


def test_build_monthly_installation_timeseries_enervie_hand_calculated_and_dtypes():
    df = _timeseries_df()
    original = df.copy(deep=True)

    result = build_monthly_installation_timeseries(df, region="enervie")

    expected = _expected_monthly(
        "enervie",
        [
            ("2024-01-01", 2, 15.5),  # 10 + 5,5 (two dates in January)
            ("2024-02-01", 0, 0.0),   # missing month filled with zeros
            ("2024-03-01", 2, 10.2),  # 7.2 + 3
        ],
    )
    pd.testing.assert_frame_equal(result, expected)
    assert list(result.columns) == [
        "region",
        "month_start",
        "newly_commissioned_installations",
        "newly_commissioned_capacity_kw",
    ]
    assert pd.api.types.is_string_dtype(result["region"])
    assert pd.api.types.is_datetime64_any_dtype(result["month_start"])
    assert pd.api.types.is_integer_dtype(result["newly_commissioned_installations"])
    assert pd.api.types.is_float_dtype(result["newly_commissioned_capacity_kw"])
    pd.testing.assert_frame_equal(df, original)


def test_build_monthly_installation_timeseries_nrw_hand_calculated_and_deterministic():
    df = _timeseries_df()
    original = df.copy(deep=True)

    result = build_monthly_installation_timeseries(df, region="nrw")
    again = build_monthly_installation_timeseries(df, region="nrw")

    expected = _expected_monthly(
        "nrw",
        [
            ("2024-01-01", 2, 15.5),
            ("2024-02-01", 1, 100.0),  # Köln is NRW, not ENERVIE
            ("2024-03-01", 2, 10.2),
        ],
    )
    pd.testing.assert_frame_equal(result, expected)
    pd.testing.assert_frame_equal(result, again)
    pd.testing.assert_frame_equal(df, original)


def test_build_monthly_installation_timeseries_empty_input_and_empty_region_schema():
    empty_df = pd.DataFrame(
        columns=[
            "Inbetriebnahmedatum der Einheit",
            "Nettonennleistung der Einheit",
            "Bundesland",
            "Gemeinde",
        ]
    )
    empty_schema = _expected_monthly("enervie", [])

    for region in ("enervie", "nrw"):
        empty_result = build_monthly_installation_timeseries(empty_df, region=region)
        pd.testing.assert_frame_equal(empty_result, empty_schema)

    no_matches = _timeseries_df(
        Bundesland=["Bayern"] * 6, Gemeinde=["München"] * 6
    )
    for region in ("enervie", "nrw"):
        empty_result = build_monthly_installation_timeseries(no_matches, region=region)
        pd.testing.assert_frame_equal(empty_result, empty_schema)


@pytest.mark.parametrize(
    "removed_column,region",
    [
        ("Inbetriebnahmedatum der Einheit", "enervie"),
        ("Nettonennleistung der Einheit", "enervie"),
        ("Gemeinde", "enervie"),
        ("Bundesland", "nrw"),
    ],
)
def test_build_monthly_installation_timeseries_missing_required_columns(removed_column, region):
    df = _timeseries_df().drop(columns=[removed_column])

    with pytest.raises(ValueError) as exc:
        build_monthly_installation_timeseries(df, region=region)

    assert removed_column in str(exc.value)


@pytest.mark.parametrize(
    "bad_date",
    ["2024-01-15", "2/30/2024", "1/1/26", "", None],
)
def test_build_monthly_installation_timeseries_invalid_dates_raise_with_row_context(bad_date):
    dates = _timeseries_df()["Inbetriebnahmedatum der Einheit"].tolist()
    dates[0] = bad_date
    df = _timeseries_df(**{"Inbetriebnahmedatum der Einheit": dates})
    original = df.copy(deep=True)

    with pytest.raises(ValueError) as exc:
        build_monthly_installation_timeseries(df, region="enervie")

    assert "Inbetriebnahmedatum der Einheit" in str(exc.value)
    assert "0" in str(exc.value)
    pd.testing.assert_frame_equal(df, original)


@pytest.mark.parametrize("bad_capacity", ["0", "-1", "1.234,56", "abc", "NaN", None])
def test_build_monthly_installation_timeseries_invalid_capacities_raise_with_row_context(bad_capacity):
    capacities = _timeseries_df()["Nettonennleistung der Einheit"].tolist()
    capacities[0] = bad_capacity
    df = _timeseries_df(**{"Nettonennleistung der Einheit": capacities})
    original = df.copy(deep=True)

    with pytest.raises(ValueError) as exc:
        build_monthly_installation_timeseries(df, region="enervie")

    assert "Nettonennleistung der Einheit" in str(exc.value)
    assert "0" in str(exc.value)
    pd.testing.assert_frame_equal(df, original)


def test_build_monthly_installation_timeseries_unsupported_region_raises():
    df = _timeseries_df()

    with pytest.raises(ValueError) as exc:
        build_monthly_installation_timeseries(df, region="germany")

    assert "enervie" in str(exc.value)
    assert "nrw" in str(exc.value)


def test_build_monthly_installation_timeseries_custom_column_names():
    df = _timeseries_df().rename(
        columns={
            "Inbetriebnahmedatum der Einheit": "Commissioning",
            "Nettonennleistung der Einheit": "CapacityKW",
        }
    )

    result = build_monthly_installation_timeseries(
        df,
        region="enervie",
        date_column="Commissioning",
        capacity_column="CapacityKW",
    )

    expected = _expected_monthly(
        "enervie",
        [
            ("2024-01-01", 2, 15.5),
            ("2024-02-01", 0, 0.0),
            ("2024-03-01", 2, 10.2),
        ],
    )
    pd.testing.assert_frame_equal(result, expected)


# Task 3.2: invalid-input handling, validation coverage, and edge cases.


@pytest.mark.parametrize(
    "region,removed_columns",
    [
        ("enervie", ["Inbetriebnahmedatum der Einheit"]),
        ("enervie", ["Nettonennleistung der Einheit"]),
        ("enervie", ["Gemeinde"]),
        ("enervie", ["Inbetriebnahmedatum der Einheit", "Nettonennleistung der Einheit"]),
        ("nrw", ["Inbetriebnahmedatum der Einheit"]),
        ("nrw", ["Nettonennleistung der Einheit"]),
        ("nrw", ["Bundesland"]),
        ("nrw", ["Inbetriebnahmedatum der Einheit", "Nettonennleistung der Einheit"]),
    ],
)
def test_build_monthly_installation_timeseries_missing_columns_both_regions(
    region, removed_columns
):
    df = _timeseries_df().drop(columns=removed_columns)
    original = df.copy(deep=True)

    with pytest.raises(ValueError) as exc:
        build_monthly_installation_timeseries(df, region=region)

    msg = str(exc.value)
    for column in removed_columns:
        assert column in msg
    pd.testing.assert_frame_equal(df, original)


@pytest.mark.parametrize("removed_column", ["Commissioning", "CapacityKW"])
def test_build_monthly_installation_timeseries_missing_custom_column(removed_column):
    df = _timeseries_df().rename(
        columns={
            "Inbetriebnahmedatum der Einheit": "Commissioning",
            "Nettonennleistung der Einheit": "CapacityKW",
        }
    ).drop(columns=[removed_column])
    original = df.copy(deep=True)

    with pytest.raises(ValueError) as exc:
        build_monthly_installation_timeseries(
            df,
            region="enervie",
            date_column="Commissioning",
            capacity_column="CapacityKW",
        )

    assert removed_column in str(exc.value)
    pd.testing.assert_frame_equal(df, original)


@pytest.mark.parametrize("region", ["enervie", "nrw"])
@pytest.mark.parametrize(
    "bad_date",
    [
        "",
        "   ",
        None,
        pd.NA,
        float("nan"),
        "2024-01-15",
        "26/1/2024",
        "2/30/2024",
        "1/1/26",
        "1/1/2024x",
    ],
)
def test_build_monthly_installation_timeseries_invalid_or_missing_dates_both_regions(
    region, bad_date
):
    dates = _timeseries_df()["Inbetriebnahmedatum der Einheit"].tolist()
    dates[0] = bad_date
    df = _timeseries_df(**{"Inbetriebnahmedatum der Einheit": dates})
    original = df.copy(deep=True)

    with pytest.raises(ValueError) as exc:
        build_monthly_installation_timeseries(df, region=region)

    assert "Inbetriebnahmedatum der Einheit" in str(exc.value)
    assert "row 0" in str(exc.value)
    pd.testing.assert_frame_equal(df, original)


@pytest.mark.parametrize("region", ["enervie", "nrw"])
@pytest.mark.parametrize(
    "bad_capacity",
    [
        "",
        "   ",
        None,
        pd.NA,
        float("nan"),
        "0",
        "0,0",
        "-1",
        "-0.1",
        "1.234,56",
        "1,234.5",
        "abc",
        "NaN",
        "inf",
        "-inf",
    ],
)
def test_build_monthly_installation_timeseries_invalid_or_missing_capacities_both_regions(
    region, bad_capacity
):
    capacities = _timeseries_df()["Nettonennleistung der Einheit"].tolist()
    capacities[0] = bad_capacity
    df = _timeseries_df(**{"Nettonennleistung der Einheit": capacities})
    original = df.copy(deep=True)

    with pytest.raises(ValueError) as exc:
        build_monthly_installation_timeseries(df, region=region)

    assert "Nettonennleistung der Einheit" in str(exc.value)
    assert "row 0" in str(exc.value)
    pd.testing.assert_frame_equal(df, original)


@pytest.mark.parametrize("region", ["enervie", "nrw"])
@pytest.mark.parametrize(
    "bad_field,bad_value",
    [
        ("Inbetriebnahmedatum der Einheit", "2/30/2024"),
        ("Nettonennleistung der Einheit", "0"),
    ],
)
def test_build_monthly_installation_timeseries_errors_preserve_non_default_index(
    region, bad_field, bad_value
):
    df = _timeseries_df()
    df.index = [10, 12, 15, 18, 20, 25]
    df.loc[15, bad_field] = bad_value
    original = df.copy(deep=True)

    with pytest.raises(ValueError) as exc:
        build_monthly_installation_timeseries(df, region=region)

    assert bad_field in str(exc.value)
    assert "row 15" in str(exc.value)
    pd.testing.assert_frame_equal(df, original)


def test_build_monthly_installation_timeseries_unsupported_region_never_mutates_input():
    df = _timeseries_df()
    original = df.copy(deep=True)

    with pytest.raises(ValueError):
        build_monthly_installation_timeseries(df, region="germany")

    pd.testing.assert_frame_equal(df, original)


def test_build_monthly_installation_timeseries_missing_month_ranges_are_region_specific():
    df = pd.DataFrame(
        {
            "Inbetriebnahmedatum der Einheit": [
                "1/10/2024",
                "3/10/2024",
                "2/10/2024",
                "5/10/2024",
            ],
            "Nettonennleistung der Einheit": ["10", "5,5", "20", "7.2"],
            "Bundesland": ["Nordrhein-Westfalen"] * 4,
            "Gemeinde": ["Hagen", "Hagen", "Köln", "Köln"],
        }
    )
    original = df.copy(deep=True)

    enervie_result = build_monthly_installation_timeseries(df, region="enervie")
    pd.testing.assert_frame_equal(
        enervie_result,
        _expected_monthly(
            "enervie",
            [
                ("2024-01-01", 1, 10.0),
                ("2024-02-01", 0, 0.0),
                ("2024-03-01", 1, 5.5),
            ],
        ),
    )

    nrw_result = build_monthly_installation_timeseries(df, region="nrw")
    pd.testing.assert_frame_equal(
        nrw_result,
        _expected_monthly(
            "nrw",
            [
                ("2024-01-01", 1, 10.0),
                ("2024-02-01", 1, 20.0),
                ("2024-03-01", 1, 5.5),
                ("2024-04-01", 0, 0.0),
                ("2024-05-01", 1, 7.2),
            ],
        ),
    )
    pd.testing.assert_frame_equal(df, original)


@pytest.mark.parametrize("region", ["enervie", "nrw"])
def test_build_monthly_installation_timeseries_multi_year_across_year_boundary(region):
    df = pd.DataFrame(
        {
            "Inbetriebnahmedatum der Einheit": ["12/5/2024", "2/1/2025"],
            "Nettonennleistung der Einheit": ["3,5", "8"],
            "Bundesland": ["Nordrhein-Westfalen"] * 2,
            "Gemeinde": ["Hagen", "Herdecke"],
        }
    )
    original = df.copy(deep=True)

    result = build_monthly_installation_timeseries(df, region=region)

    pd.testing.assert_frame_equal(
        result,
        _expected_monthly(
            region,
            [
                ("2024-12-01", 1, 3.5),
                ("2025-01-01", 0, 0.0),
                ("2025-02-01", 1, 8.0),
            ],
        ),
    )
    pd.testing.assert_frame_equal(df, original)


def test_build_monthly_installation_timeseries_whitespace_padded_dates_and_capacities():
    df = _timeseries_df(
        **{
            "Inbetriebnahmedatum der Einheit": [
                " 1/15/2024 ",
                "1/26/2024",
                " 3/10/2024 ",
                "3/25/2024",
                "2/20/2024",
                "1/5/2026",
            ],
            "Nettonennleistung der Einheit": [
                " 10 ",
                "5,5",
                "7.2",
                " 3 ",
                "100",
                "50",
            ],
        }
    )
    original = df.copy(deep=True)

    result = build_monthly_installation_timeseries(df, region="enervie")

    pd.testing.assert_frame_equal(
        result,
        _expected_monthly(
            "enervie",
            [
                ("2024-01-01", 2, 15.5),
                ("2024-02-01", 0, 0.0),
                ("2024-03-01", 2, 10.2),
            ],
        ),
    )
    pd.testing.assert_frame_equal(df, original)
