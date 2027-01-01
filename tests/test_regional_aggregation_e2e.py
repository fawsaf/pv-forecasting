"""End-to-end fixture verification for regional aggregation and monthly time series.

Task 4.2 of OpenSpec change ``add-regional-aggregation-timeseries``. Uses a small
deterministic in-memory cleaned-like MaStR fixture aligned to the
``add-data-import-validation`` cleaned-data contract; it does not read any CSV or
depend on the ~100,000-record development dataset.
"""

import pandas as pd
import pytest

from forecasting.solar_aggregation import (
    build_monthly_installation_timeseries,
    filter_enervie_records,
    filter_nrw_records,
)

DATE_COLUMN = "Inbetriebnahmedatum der Einheit"
CAPACITY_COLUMN = "Nettonennleistung der Einheit"
STATE_COLUMN = "Bundesland"
MUNICIPALITY_COLUMN = "Gemeinde"
REGISTRATION_COLUMN = "Registrierungsdatum der Einheit"


def _cleaned_mastr_fixture():
    """Return a cleaned-like MaStR DataFrame with hand-calculable monthly totals.

    All rows have unique non-missing IDs, strict calendar-valid ``M/D/YYYY``
    commissioning dates, positive kW capacities, and preserved raw string values,
    matching the ``add-data-import-validation`` cleaned-data contract. Registration
    dates differ from commissioning dates so time-basis errors are detectable.
    """
    return pd.DataFrame(
        {
            "MaStR-Nr. der Einheit": [
                "SEE-001", "SEE-002", "SEE-003", "SEE-004",
                "SEE-005", "SEE-006", "SEE-007", "SEE-008", "SEE-009",
            ],
            DATE_COLUMN: [
                "1/15/2024", " 1/26/2024 ", "2/10/2024", "4/5/2024",
                "2/20/2024", "6/1/2024", "1/5/2024", "5/10/2024", "1/30/2024",
            ],
            CAPACITY_COLUMN: [
                "10", "5,5", "7.2", "3", "20", "1,98", "50", "8", "9",
            ],
            STATE_COLUMN: [
                "Nordrhein-Westfalen", " nordrhein-westfalen ",
                "NORDRHEIN-WESTFALEN", "Nordrhein-Westfalen",
                "Nordrhein-Westfalen", "Nordrhein-Westfalen",
                "Bayern", "Niedersachsen", "Nordrhein-Westfalen (NRW)",
            ],
            "Postleitzahl": [
                "58097", "58300", "58511", "58097",
                "50667", "44135", "80331", "30519", "50667",
            ],
            "Energieträger": ["Solare Strahlungsenergie"] * 9,
            "Gemeindeschlüssel": [
                "05114", "05114", "05162", "05114",
                "05113", "05113", "09162", "03201", "05113",
            ],
            MUNICIPALITY_COLUMN: [
                "Hagen", "  herdecke  ", "Lüdenscheid", "Hagen",
                "Köln", "Dortmund", "München", "Hagen am Teutoburger Wald", "Köln",
            ],
            "Landkreis": [
                "Hagen", "Hagen", "Märkischer Kreis", "Hagen",
                "Köln", "Dortmund", "München", "Hannover", "Köln",
            ],
            "Betriebs-Status": ["In Betrieb"] * 9,
            "Bruttoleistung der Einheit": [
                "10,8", "6", "8", "3,2", "21", "2,1", "52", "8,5", "9,5",
            ],
            REGISTRATION_COLUMN: [
                "12/1/2023", "3/10/2024", "1/1/2024", "2/20/2024",
                "1/5/2024", "1/1/2023", "12/1/2023", "3/1/2024", "1/2/2024",
            ],
        }
    )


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


def test_cleaned_fixture_matches_validation_data_contract():
    cleaned = _cleaned_mastr_fixture()

    for column in (
        "MaStR-Nr. der Einheit", DATE_COLUMN, CAPACITY_COLUMN,
        STATE_COLUMN, "Postleitzahl", "Energieträger",
        "Gemeindeschlüssel", MUNICIPALITY_COLUMN, "Landkreis",
        "Betriebs-Status", "Bruttoleistung der Einheit",
    ):
        assert column in cleaned.columns
    assert cleaned.index.tolist() == list(range(len(cleaned)))
    assert cleaned["MaStR-Nr. der Einheit"].is_unique
    assert cleaned["MaStR-Nr. der Einheit"].notna().all()
    assert cleaned[DATE_COLUMN].str.strip().str.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}").all()
    assert cleaned[CAPACITY_COLUMN].str.strip().str.fullmatch(r"\d+(?:[.,]\d+)?").all()
    assert (cleaned[CAPACITY_COLUMN].str.replace(",", ".").astype(float) > 0).all()


def test_end_to_end_filters_and_monthly_series_for_enervie_and_nrw():
    cleaned = _cleaned_mastr_fixture()
    original = cleaned.copy(deep=True)

    # Regional filtering via the two public filter functions.
    enervie_rows = filter_enervie_records(cleaned)
    nrw_rows = filter_nrw_records(cleaned)
    assert enervie_rows["MaStR-Nr. der Einheit"].tolist() == [
        "SEE-001", "SEE-002", "SEE-003", "SEE-004"
    ]
    assert nrw_rows["MaStR-Nr. der Einheit"].tolist() == [
        "SEE-001", "SEE-002", "SEE-003", "SEE-004", "SEE-005", "SEE-006"
    ]
    assert enervie_rows.index.tolist() == [0, 1, 2, 3]
    assert nrw_rows.index.tolist() == [0, 1, 2, 3, 4, 5]
    assert list(enervie_rows.columns) == list(cleaned.columns)
    assert list(nrw_rows.columns) == list(cleaned.columns)

    enervie_monthly = build_monthly_installation_timeseries(cleaned, region="enervie")
    nrw_monthly = build_monthly_installation_timeseries(cleaned, region="nrw")

    # Hand-calculated expectations: Jan 10+5,5; Feb 7,2 (+20 NRW-only);
    # Mar zero-filled; Apr 3; Jun 1,98 (NRW-only).
    expected_enervie = _expected_monthly(
        "enervie",
        [
            ("2024-01-01", 2, 15.5),
            ("2024-02-01", 1, 7.2),
            ("2024-03-01", 0, 0.0),
            ("2024-04-01", 1, 3.0),
        ],
    )
    expected_nrw = _expected_monthly(
        "nrw",
        [
            ("2024-01-01", 2, 15.5),
            ("2024-02-01", 2, 27.2),
            ("2024-03-01", 0, 0.0),
            ("2024-04-01", 1, 3.0),
            ("2024-05-01", 0, 0.0),
            ("2024-06-01", 1, 1.98),
        ],
    )
    pd.testing.assert_frame_equal(enervie_monthly, expected_enervie)
    pd.testing.assert_frame_equal(nrw_monthly, expected_nrw)

    # Region-specific date ranges and zero-filled months.
    assert enervie_monthly["month_start"].min() == pd.Timestamp("2024-01-01")
    assert enervie_monthly["month_start"].max() == pd.Timestamp("2024-04-01")
    assert nrw_monthly["month_start"].min() == pd.Timestamp("2024-01-01")
    assert nrw_monthly["month_start"].max() == pd.Timestamp("2024-06-01")
    assert enervie_monthly.loc[
        enervie_monthly["month_start"] == pd.Timestamp("2024-03-01"),
        ["newly_commissioned_installations", "newly_commissioned_capacity_kw"],
    ].values.tolist() == [[0, 0.0]]
    assert nrw_monthly.loc[
        nrw_monthly["month_start"].isin(
            [pd.Timestamp("2024-03-01"), pd.Timestamp("2024-05-01")]
        ),
        ["newly_commissioned_installations", "newly_commissioned_capacity_kw"],
    ].values.tolist() == [[0, 0.0], [0, 0.0]]

    # Deterministic output and idempotence when starting from a filtered frame.
    pd.testing.assert_frame_equal(
        build_monthly_installation_timeseries(cleaned, region="enervie"),
        enervie_monthly,
    )
    pd.testing.assert_frame_equal(
        build_monthly_installation_timeseries(cleaned, region="nrw"),
        nrw_monthly,
    )
    pd.testing.assert_frame_equal(
        build_monthly_installation_timeseries(enervie_rows, region="enervie"),
        expected_enervie,
    )
    pd.testing.assert_frame_equal(
        build_monthly_installation_timeseries(nrw_rows, region="nrw"),
        expected_nrw,
    )
    pd.testing.assert_frame_equal(cleaned, original)


def test_end_to_end_uses_commissioning_date_not_registration_date():
    cleaned = _cleaned_mastr_fixture()
    # SEE-002 has registration 3/10/2024 but commissioning 1/26/2024;
    # SEE-005 has registration 1/5/2024 but commissioning 2/20/2024.
    assert cleaned.loc[1, REGISTRATION_COLUMN] == "3/10/2024"
    assert cleaned.loc[4, REGISTRATION_COLUMN] == "1/5/2024"

    enervie_monthly = build_monthly_installation_timeseries(cleaned, region="enervie")
    nrw_monthly = build_monthly_installation_timeseries(cleaned, region="nrw")

    january_enervie = enervie_monthly.loc[
        enervie_monthly["month_start"] == pd.Timestamp("2024-01-01")
    ].iloc[0]
    february_nrw = nrw_monthly.loc[
        nrw_monthly["month_start"] == pd.Timestamp("2024-02-01")
    ].iloc[0]
    assert january_enervie["newly_commissioned_installations"] == 2
    assert january_enervie["newly_commissioned_capacity_kw"] == 15.5
    assert february_nrw["newly_commissioned_installations"] == 2
    assert february_nrw["newly_commissioned_capacity_kw"] == 27.2
    # March is zero-filled for both regions despite March registration dates.
    assert 0.0 in enervie_monthly["newly_commissioned_capacity_kw"].tolist()
    assert 0.0 in nrw_monthly["newly_commissioned_capacity_kw"].tolist()


@pytest.mark.parametrize("region", ["enervie", "nrw"])
@pytest.mark.parametrize(
    "bad_date",
    ["2/30/2024", "2024-01-15", "1/1/26", "", None],
)
def test_end_to_end_invalid_commissioning_date_raises_with_row_context(region, bad_date):
    cleaned = _cleaned_mastr_fixture()
    cleaned.loc[0, DATE_COLUMN] = bad_date
    original = cleaned.copy(deep=True)

    with pytest.raises(ValueError) as exc:
        build_monthly_installation_timeseries(cleaned, region=region)

    assert DATE_COLUMN in str(exc.value)
    assert "row 0" in str(exc.value)
    pd.testing.assert_frame_equal(cleaned, original)


@pytest.mark.parametrize("region", ["enervie", "nrw"])
@pytest.mark.parametrize(
    "bad_capacity",
    ["0", "-1", "1.234,56", "abc", "", None],
)
def test_end_to_end_invalid_capacity_raises_with_row_context(region, bad_capacity):
    cleaned = _cleaned_mastr_fixture()
    cleaned.loc[0, CAPACITY_COLUMN] = bad_capacity
    original = cleaned.copy(deep=True)

    with pytest.raises(ValueError) as exc:
        build_monthly_installation_timeseries(cleaned, region=region)

    assert CAPACITY_COLUMN in str(exc.value)
    assert "row 0" in str(exc.value)
    pd.testing.assert_frame_equal(cleaned, original)


def test_end_to_end_invalid_record_only_affects_region_that_includes_it():
    cleaned = _cleaned_mastr_fixture()
    # SEE-005 (Köln, NRW-only) has an invalid capacity.
    cleaned.loc[4, CAPACITY_COLUMN] = "0"
    original = cleaned.copy(deep=True)

    enervie_monthly = build_monthly_installation_timeseries(cleaned, region="enervie")
    assert enervie_monthly["newly_commissioned_installations"].sum() == 4

    with pytest.raises(ValueError) as exc:
        build_monthly_installation_timeseries(cleaned, region="nrw")

    assert CAPACITY_COLUMN in str(exc.value)
    assert "row 4" in str(exc.value)
    pd.testing.assert_frame_equal(cleaned, original)


def test_end_to_end_germany_aggregation_remains_out_of_scope():
    cleaned = _cleaned_mastr_fixture()
    original = cleaned.copy(deep=True)

    with pytest.raises(ValueError) as exc:
        build_monthly_installation_timeseries(cleaned, region="germany")

    assert "'enervie'" in str(exc.value)
    assert "'nrw'" in str(exc.value)
    pd.testing.assert_frame_equal(cleaned, original)
