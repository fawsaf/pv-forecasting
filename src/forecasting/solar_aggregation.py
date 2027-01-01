"""Regional aggregation and monthly time-series preparation for cleaned PV data.

This module provides deterministic ENERVIE/NRW filtering and monthly
commissioning time-series aggregation for cleaned MaStR solar PV records.
It consumes the cleaned-data contract from the add-data-import-validation
specification and applies rule-identical local date/capacity validity checks.
"""

from __future__ import annotations

from datetime import datetime
import math
import re
from typing import Any

import pandas as pd

# Approved ENERVIE supply-area municipalities (explicit allow-list).
_ENERVIE_MUNICIPALITIES = (
    "Hagen",
    "Lüdenscheid",
    "Altena",
    "Plettenberg",
    "Halver",
    "Kierspe",
    "Schalksmühle",
    "Herscheid",
    "Meinerzhagen",
    "Hemer",
    "Werdohl",
    "Herdecke",
    "Schwerte",
)
_ENERVIE_MUNICIPALITIES_CF = {name.casefold() for name in _ENERVIE_MUNICIPALITIES}

# Case-folded NRW state name for trimmed, case-insensitive exact matching.
_NRW_STATE_CF = "nordrhein-westfalen"

# Deterministic monthly time-series output schema and dtypes.
_MONTHLY_OUTPUT_COLUMNS = (
    "region",
    "month_start",
    "newly_commissioned_installations",
    "newly_commissioned_capacity_kw",
)
_MONTHLY_OUTPUT_DTYPES = {
    "region": "str",
    "month_start": "datetime64[ns]",
    "newly_commissioned_installations": "int64",
    "newly_commissioned_capacity_kw": "float64",
}

# Rule-identical local parsing helpers (same validity rules as
# add-data-import-validation spec). These are internal to this module; do not
# import private helpers from other modules.
_DATE_RE = re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$")
_CAPACITY_RE = re.compile(r"^\d+(?:[.,]\d+)?$")


def _is_missing(value: Any) -> bool:
    """Return True for null/None/whitespace-only values (spec missing rule)."""
    if value is None:
        return True
    try:
        if pd.isna(value):
            return True
    except (TypeError, ValueError):
        # Non-scalar objects may raise; fall back to string check.
        pass
    return str(value).strip() == ""


def _parse_commissioning_date(value: Any) -> datetime:
    """Parse strict calendar-valid M/D/YYYY commissioning date.

    Trims surrounding whitespace for parsing only. Returns a datetime at month
    precision context callers may normalize. Raises ValueError for missing or
    invalid values.
    """
    if _is_missing(value):
        raise ValueError("commissioning date is missing")
    text = str(value).strip()
    if not _DATE_RE.match(text):
        raise ValueError(
            f"commissioning date {value!r} is invalid; expected strict calendar-valid M/D/YYYY"
        )
    try:
        parsed = datetime.strptime(text, "%m/%d/%Y")
    except ValueError as exc:
        raise ValueError(
            f"commissioning date {value!r} is invalid; expected strict calendar-valid M/D/YYYY"
        ) from exc
    return parsed


def _parse_capacity_kw(value: Any) -> float:
    """Parse installed capacity in kW using the data-import validity rule.

    Accepts positive integer or decimal with comma or point after trimming.
    Rejects missing, zero, negative, malformed, thousands separators, and
    non-finite values. Returns float.
    """
    if _is_missing(value):
        raise ValueError("capacity is missing")
    text = str(value).strip()
    if not _CAPACITY_RE.match(text):
        raise ValueError(
            f"capacity {value!r} is invalid; expected a positive integer or decimal "
            "with comma or point"
        )
    try:
        parsed = float(text.replace(",", "."))
    except ValueError as exc:
        raise ValueError(
            f"capacity {value!r} is invalid; expected a positive integer or decimal "
            "with comma or point"
        ) from exc
    if not math.isfinite(parsed) or parsed <= 0:
        raise ValueError(
            f"capacity {value!r} is invalid; capacity must be a finite value greater than 0 kW"
        )
    return parsed


def filter_enervie_records(
    df: pd.DataFrame,
    *,
    municipality_column: str = "Gemeinde",
) -> pd.DataFrame:
    """Filter cleaned records to the 13 approved ENERVIE municipalities.

    Matching uses the ``Gemeinde`` column by default with trimmed,
    case-insensitive exact matching against the approved allow-list.
    Original values are preserved and the input DataFrame is not mutated.

    Raises:
        ValueError: If the selected municipality column is missing.
    """
    if municipality_column not in df.columns:
        raise ValueError(
            f"Missing required column {municipality_column!r} for ENERVIE filtering"
        )

    municipality = df[municipality_column]
    mask = municipality.map(
        lambda value: (
            not _is_missing(value)
            and str(value).strip().casefold() in _ENERVIE_MUNICIPALITIES_CF
        )
    )
    return df.loc[mask].copy()


def filter_nrw_records(
    df: pd.DataFrame,
    *,
    state_column: str = "Bundesland",
) -> pd.DataFrame:
    """Filter cleaned records to Nordrhein-Westfalen.

    Matching uses the ``Bundesland`` column by default with trimmed,
    case-insensitive exact matching against ``Nordrhein-Westfalen``.
    Original values are preserved and the input DataFrame is not mutated.

    Raises:
        ValueError: If the selected state column is missing.
    """
    if state_column not in df.columns:
        raise ValueError(
            f"Missing required column {state_column!r} for NRW filtering"
        )

    state = df[state_column]
    mask = state.map(
        lambda value: (
            not _is_missing(value)
            and str(value).strip().casefold() == _NRW_STATE_CF
        )
    )
    return df.loc[mask].copy()


def build_monthly_installation_timeseries(
    df: pd.DataFrame,
    *,
    region: str,
    date_column: str = "Inbetriebnahmedatum der Einheit",
    capacity_column: str = "Nettonennleistung der Einheit",
) -> pd.DataFrame:
    """Build a deterministic monthly commissioning time series for a supported region.

    Supported regions are ``enervie`` and ``nrw``. Commissioning dates and
    capacities are parsed with rule-identical local helpers for aggregation
    calculations only; original source values are preserved and the input
    DataFrame is not mutated. Months with no commissioned installations between
    the first and last observed month are filled with zero counts and capacity.

    Raises:
        ValueError: If ``region`` is unsupported, a required column is missing,
            or a commissioning date / capacity value is invalid.
    """
    if region not in ("enervie", "nrw"):
        raise ValueError(
            f"Unsupported region {region!r}; supported regions are 'enervie' and 'nrw'"
        )

    missing_columns = [
        column for column in (date_column, capacity_column) if column not in df.columns
    ]
    if missing_columns:
        raise ValueError(f"Missing required time-series column(s): {missing_columns!r}")

    filtered = (
        filter_enervie_records(df) if region == "enervie" else filter_nrw_records(df)
    )

    monthly: dict[pd.Timestamp, list[float]] = {}
    for row_label, raw_date, raw_capacity in zip(
        filtered.index, filtered[date_column], filtered[capacity_column], strict=True
    ):
        try:
            parsed_date = _parse_commissioning_date(raw_date)
        except ValueError as exc:
            raise ValueError(
                f"Invalid {date_column!r} at row {row_label!r}: {exc}"
            ) from exc
        try:
            capacity_kw = _parse_capacity_kw(raw_capacity)
        except ValueError as exc:
            raise ValueError(
                f"Invalid {capacity_column!r} at row {row_label!r}: {exc}"
            ) from exc

        month_start = pd.Timestamp(year=parsed_date.year, month=parsed_date.month, day=1)
        totals = monthly.setdefault(month_start, [0, 0.0])
        totals[0] += 1
        totals[1] += capacity_kw

    if not monthly:
        return pd.DataFrame(columns=_MONTHLY_OUTPUT_COLUMNS).astype(
            _MONTHLY_OUTPUT_DTYPES
        )

    months = pd.date_range(min(monthly), max(monthly), freq="MS")
    result = pd.DataFrame(
        {
            "region": [region] * len(months),
            "month_start": months,
            "newly_commissioned_installations": [
                monthly.get(month, [0, 0.0])[0] for month in months
            ],
            "newly_commissioned_capacity_kw": [
                monthly.get(month, [0, 0.0])[1] for month in months
            ],
        },
        columns=list(_MONTHLY_OUTPUT_COLUMNS),
    )
    return (
        result.sort_values(["region", "month_start"])
        .reset_index(drop=True)
        .astype(_MONTHLY_OUTPUT_DTYPES)
    )
