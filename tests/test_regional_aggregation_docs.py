"""Pytest-backed checks for the regional aggregation documentation example."""

from pathlib import Path

import pandas as pd

from forecasting.solar_aggregation import (
    build_monthly_installation_timeseries,
    filter_enervie_records,
    filter_nrw_records,
)

DOCS = Path(__file__).resolve().parents[1] / "docs" / "regional_aggregation_timeseries.md"
README = Path(__file__).resolve().parents[1] / "README.md"


def _documented_example():
    return pd.DataFrame(
        {
            "Inbetriebnahmedatum der Einheit": [
                "1/15/2024", "1/26/2024", "3/10/2024", "5/10/2024", "1/5/2026"
            ],
            "Nettonennleistung der Einheit": ["10", "5,5", "7.2", "20", "50"],
            "Bundesland": ["Nordrhein-Westfalen"] * 4 + ["Bayern"],
            "Gemeinde": ["Hagen", "Herdecke", "Hagen", "Köln", "München"],
            "Registrierungsdatum der Einheit": [
                "12/1/2023", "1/1/2024", "1/2/2024", "4/1/2024", "1/1/2026"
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


def test_documented_example_matches_filters_and_monthly_series():
    cleaned = _documented_example()
    original = cleaned.copy(deep=True)

    enervie_rows = filter_enervie_records(cleaned)
    nrw_rows = filter_nrw_records(cleaned)
    enervie_monthly = build_monthly_installation_timeseries(cleaned, region="enervie")
    nrw_monthly = build_monthly_installation_timeseries(cleaned, region="nrw")

    assert enervie_rows["Gemeinde"].tolist() == ["Hagen", "Herdecke", "Hagen"]
    assert nrw_rows["Gemeinde"].tolist() == ["Hagen", "Herdecke", "Hagen", "Köln"]

    pd.testing.assert_frame_equal(
        enervie_monthly,
        _expected_monthly(
            "enervie",
            [
                ("2024-01-01", 2, 15.5),
                ("2024-02-01", 0, 0.0),
                ("2024-03-01", 1, 7.2),
            ],
        ),
    )
    pd.testing.assert_frame_equal(
        nrw_monthly,
        _expected_monthly(
            "nrw",
            [
                ("2024-01-01", 2, 15.5),
                ("2024-02-01", 0, 0.0),
                ("2024-03-01", 1, 7.2),
                ("2024-04-01", 0, 0.0),
                ("2024-05-01", 1, 20.0),
            ],
        ),
    )
    pd.testing.assert_frame_equal(cleaned, original)


def test_documentation_states_required_api_and_scope_limits():
    text = DOCS.read_text(encoding="utf-8") + "\n" + README.read_text(encoding="utf-8")

    for required_fragment in (
        "filter_enervie_records",
        "filter_nrw_records",
        "build_monthly_installation_timeseries",
        "Gemeinde",
        "Bundesland",
        "Nordrhein-Westfalen",
        "Inbetriebnahmedatum der Einheit",
        "Nettonennleistung der Einheit",
        "newly_commissioned_installations",
        "newly_commissioned_capacity_kw",
        "datetime64[ns]",
        "int64",
        "float64",
        "M/D/YYYY",
        "Validation Owner",
        "Germany-wide aggregation",
        "development subset",
        "not a representative sample",
        "complete NRW",
        "do not represent all ENERVIE customers",
    ):
        assert required_fragment.lower() in text.lower()
