"""MaStR solar PV CSV import interfaces and configurable CSV loading.

This module establishes the input/output interface for the
``add-data-import-validation`` change and implements configurable CSV loading.
Structural validation, record-level validation, raw consolidation, cleaning,
reporting, storage, and workflow orchestration are implemented in later tasks.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
import math
from pathlib import Path
import re
from typing import Any, Mapping

import pandas as pd

from forecasting.solar_schema import (
    OBSERVED_CSV_DELIMITER,
    OBSERVED_CSV_ENCODING,
    REQUIRED_COLUMNS,
)


@dataclass(frozen=True)
class LoadedBatch:
    """A single input batch loaded from disk."""

    source_path: Path
    dataframe: pd.DataFrame


def load_solar_csv_batches(
    paths: Sequence[str | Path],
    *,
    encoding: str = OBSERVED_CSV_ENCODING,
    delimiter: str = OBSERVED_CSV_DELIMITER,
) -> list[LoadedBatch]:
    """Load one or more MaStR CSV batches in the supplied order.

    Reads each explicitly provided CSV file using the configured encoding and
    delimiter, preserving raw string values without type conversion or
    missing-value coercion. Missing or inaccessible files and CSV parse/decode
    errors are raised with the offending path; no file is silently skipped.
    """
    if isinstance(paths, (str, Path)) or not isinstance(paths, Sequence):
        raise TypeError("paths must be a sequence of CSV file paths")
    if not paths:
        raise ValueError("at least one CSV file path is required")

    batches: list[LoadedBatch] = []
    for raw_path in paths:
        path = Path(raw_path)
        if not path.exists():
            raise FileNotFoundError(f"Input CSV file does not exist: {path}")
        if not path.is_file():
            raise IsADirectoryError(f"Input CSV path is not a regular file: {path}")
        try:
            dataframe = pd.read_csv(
                path,
                sep=delimiter,
                encoding=encoding,
                dtype=str,
                keep_default_na=False,
            )
        except OSError as exc:
            raise type(exc)(f"Failed to read CSV file '{path}': {exc}") from exc
        except (UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
            raise ValueError(f"Failed to read CSV file '{path}': {exc}") from exc
        batches.append(LoadedBatch(source_path=path, dataframe=dataframe))
    return batches


def validate_batch_schema(
    batch: LoadedBatch,
    *,
    required_columns: Sequence[str] = tuple(REQUIRED_COLUMNS),
) -> dict[str, Any]:
    """Validate structural/schema properties for one loaded batch.

    Structural validation checks that all required columns are present in the
    loaded tabular batch. A batch is structurally invalid only when one or more
    required columns are missing; additional columns and different column
    ordering are accepted. Missing required columns are reported in
    ``required_columns`` order, and all additional columns are reported in the
    batch's original column order.

    The function returns a schema result for the loaded batch and does not
    mutate the input batch or its DataFrame. It returns a schema-invalid result
    (``valid`` is ``False``) for missing required columns rather than raising.
    CSV decode/parse failures are loading errors handled by
    ``load_solar_csv_batches`` (which raises ``ValueError`` naming the affected
    file); they are not represented as schema-validation results.
    """
    columns = list(batch.dataframe.columns)
    required = list(required_columns)
    present_columns = set(columns)
    required_set = set(required)

    missing_required_columns = [
        column_name for column_name in required if column_name not in present_columns
    ]
    additional_columns = [
        column_name for column_name in columns if column_name not in required_set
    ]

    return {
        "source_path": str(batch.source_path),
        "valid": len(missing_required_columns) == 0,
        "record_count": len(batch.dataframe),
        "columns": columns,
        "missing_required_columns": missing_required_columns,
        "additional_columns": additional_columns,
    }


def _is_missing(value: Any) -> bool:
    """Return True if value is null or whitespace-only."""
    if pd.isna(value):
        return True
    if value is None:
        return True
    s = str(value)
    return s.strip() == ""


def _parse_date(value: Any) -> datetime.date | None:
    """Parse date string in strict M/D/YYYY format, returning date or None if invalid/missing."""
    if _is_missing(value):
        return None
    s = str(value).strip()
    if not re.match(r"^\d{1,2}/\d{1,2}/\d{4}$", s):
        return None
    try:
        return datetime.strptime(s, "%m/%d/%Y").date()
    except ValueError:
        return None


def _parse_capacity(value: Any) -> float | None:
    """Parse capacity value: positive number with one decimal comma or point.

    Returns float > 0 if valid, or None if missing/invalid/zero/negative.
    """
    if _is_missing(value):
        return None
    s = str(value).strip()
    if not re.match(r"^\d+(?:[.,]\d+)?$", s):
        return None
    normalized = s.replace(",", ".")
    try:
        val = float(normalized)
    except ValueError:
        return None
    if not math.isfinite(val) or val <= 0:
        return None
    return val


def validate_record_quality(batch: LoadedBatch) -> dict[str, Any]:
    """Validate record-level data quality for one loaded batch.

    Checks non-duplicate field issues: missing identifiers, missing dates,
    invalid dates, missing capacities, and invalid capacities.
    Does not mutate the input batch or DataFrame.
    """
    df = batch.dataframe
    source_path_str = str(batch.source_path)
    record_count = len(df)

    issue_counts = {
        "missing_identifier": 0,
        "missing_date": 0,
        "invalid_date": 0,
        "missing_capacity": 0,
        "invalid_capacity": 0,
    }
    affected_records: list[dict[str, Any]] = []

    id_col = "MaStR-Nr. der Einheit"
    date_col = "Inbetriebnahmedatum der Einheit"
    cap_col = "Nettonennleistung der Einheit"

    for idx in range(record_count):
        row = df.iloc[idx]

        # 1. Identifier check
        raw_id = row.get(id_col)
        missing_id = _is_missing(raw_id)
        identifier_val = None if missing_id else str(raw_id)

        if missing_id:
            issue_counts["missing_identifier"] += 1
            affected_records.append(
                {
                    "source_path": source_path_str,
                    "row_index": idx,
                    "identifier": None,
                    "field": id_col,
                    "reason": "missing_identifier",
                    "value": None,
                }
            )

        # 2. Date check
        raw_date = row.get(date_col)
        if _is_missing(raw_date):
            issue_counts["missing_date"] += 1
            affected_records.append(
                {
                    "source_path": source_path_str,
                    "row_index": idx,
                    "identifier": identifier_val,
                    "field": date_col,
                    "reason": "missing_date",
                    "value": None,
                }
            )
        elif _parse_date(raw_date) is None:
            issue_counts["invalid_date"] += 1
            affected_records.append(
                {
                    "source_path": source_path_str,
                    "row_index": idx,
                    "identifier": identifier_val,
                    "field": date_col,
                    "reason": "invalid_date",
                    "value": str(raw_date),
                }
            )

        # 3. Capacity check
        raw_cap = row.get(cap_col)
        if _is_missing(raw_cap):
            issue_counts["missing_capacity"] += 1
            affected_records.append(
                {
                    "source_path": source_path_str,
                    "row_index": idx,
                    "identifier": identifier_val,
                    "field": cap_col,
                    "reason": "missing_capacity",
                    "value": None,
                }
            )
        elif _parse_capacity(raw_cap) is None:
            issue_counts["invalid_capacity"] += 1
            affected_records.append(
                {
                    "source_path": source_path_str,
                    "row_index": idx,
                    "identifier": identifier_val,
                    "field": cap_col,
                    "reason": "invalid_capacity",
                    "value": str(raw_cap),
                }
            )

    valid = all(count == 0 for count in issue_counts.values())

    return {
        "source_path": source_path_str,
        "record_count": record_count,
        "valid": valid,
        "issue_counts": issue_counts,
        "affected_records": affected_records,
    }


def validate_cross_batch_duplicates(
    batches: Sequence[LoadedBatch],
) -> dict[str, Any]:
    """Detect duplicate non-missing MaStR IDs across loaded batches.

    Normalizes IDs by trimming whitespace for comparison only, preserves source values,
    and reports distinct duplicate IDs, excess duplicate record counts, and all affected occurrences.
    """
    if isinstance(batches, (str, Path)) or not isinstance(batches, Sequence):
        raise TypeError("batches must be a sequence of LoadedBatch objects")

    occurrences: list[tuple[str, str, int]] = []

    for batch in batches:
        source_path_str = str(batch.source_path)
        df = batch.dataframe
        id_col = "MaStR-Nr. der Einheit"
        for idx in range(len(df)):
            raw_id = df.iloc[idx].get(id_col)
            if not _is_missing(raw_id):
                norm_id = str(raw_id).strip()
                occurrences.append((norm_id, source_path_str, idx))

    from collections import defaultdict

    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    group_order: list[str] = []

    for norm_id, source_path_str, idx in occurrences:
        if norm_id not in groups:
            group_order.append(norm_id)
        groups[norm_id].append(
            {
                "identifier": norm_id,
                "source_path": source_path_str,
                "row_index": idx,
            }
        )

    duplicate_identifier_count = 0
    excess_duplicate_record_count = 0
    affected_records: list[dict[str, Any]] = []

    for norm_id in group_order:
        group = groups[norm_id]
        occ_count = len(group)
        if occ_count > 1:
            duplicate_identifier_count += 1
            excess_duplicate_record_count += occ_count - 1
            for item in group:
                affected_records.append(
                    {
                        "identifier": item["identifier"],
                        "source_path": item["source_path"],
                        "row_index": item["row_index"],
                        "occurrence_count": occ_count,
                    }
                )

    return {
        "duplicate_identifier_count": duplicate_identifier_count,
        "excess_duplicate_record_count": excess_duplicate_record_count,
        "affected_records": affected_records,
    }


def consolidate_batches(
    batches: Sequence[LoadedBatch],
    schema_results: Sequence[Mapping[str, Any]],
) -> pd.DataFrame:
    """Consolidate structurally valid batches into one raw dataset.

    This performs in-memory raw consolidation only: it concatenates all supplied
    batches in order, aligns columns by name (first batch's columns followed by
    previously unseen columns in input encounter order), resets the output row
    index, and fills only cells for columns absent from a batch with standard
    pandas missing values. Every record and source string is preserved unchanged,
    including repeated identifiers, missing values, and invalid dates or
    capacities. Unlike later fixed-rule cleaning, no rows are deduplicated or
    filtered and no values are parsed, stripped, converted, or corrected.

    Structural validation results must match ``batches`` in length, order, and
    ``source_path``, and every ``valid`` value must be boolean ``True``. All
    checks run before concatenation; if any fails, an ordinary ``ValueError``
    listing the invalid source paths and their ``missing_required_columns`` is
    raised, so consolidation is all-or-nothing and never returns a partial
    DataFrame. Input DataFrames are not mutated, and no files are written and no
    validation report is built or required.
    """
    if len(schema_results) != len(batches):
        raise ValueError(
            "schema_results length does not match batches: "
            f"got {len(schema_results)} results for {len(batches)} batches"
        )

    for batch, result in zip(batches, schema_results):
        expected_path = str(batch.source_path)
        if result["source_path"] != expected_path:
            raise ValueError(
                "schema_results source_path does not match supplied batches in order: "
                f"expected {expected_path!r}, got {result['source_path']!r}"
            )

    invalid_batches = [
        (str(result["source_path"]), result.get("missing_required_columns", []))
        for result in schema_results
        if result.get("valid") is not True
    ]
    if invalid_batches:
        details = "; ".join(
            f"{source_path} (missing_required_columns={missing_columns})"
            for source_path, missing_columns in invalid_batches
        )
        raise ValueError(
            "All batches must pass structural validation before consolidation; "
            f"invalid batches: {details}"
        )

    return pd.concat(
        [batch.dataframe for batch in batches],
        ignore_index=True,
        sort=False,
    )


def clean_consolidated_data(
    consolidated: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean a raw consolidated dataset using fixed project rules.

    Interface only: actual cleaning is implemented in a later task. The
    implementation will apply field-removal stages first, then keep the first
    surviving valid record per stripped non-missing MaStR ID in input order.
    """
    raise NotImplementedError


def build_validation_report(
    batches: Sequence[LoadedBatch],
    schema_results: Sequence[Mapping[str, Any]],
    record_results: Sequence[Mapping[str, Any]] | None,
    *,
    consolidation_status: str,
    consolidated_record_count: int | None = None,
    duplicate_result: Mapping[str, Any] | None = None,
    cleaning_summary: Mapping[str, Any] | None = None,
    failure_reason: str | None = None,
    consolidated_output_path: str | Path | None = None,
    cleaned_output_path: str | Path | None = None,
) -> dict[str, Any]:
    """Build a JSON-serializable validation report.

    Interface only: actual report composition is implemented in a later task.
    The implementation will validate status-specific inputs and return the
    fixed report structure for success or structural-failure runs.
    """
    raise NotImplementedError


def write_validation_outputs(
    report: Mapping[str, Any],
    report_path: str | Path,
    *,
    consolidated: pd.DataFrame | None = None,
    cleaned: pd.DataFrame | None = None,
    consolidated_path: str | Path | None = None,
    cleaned_path: str | Path | None = None,
) -> None:
    """Write validation outputs for a workflow run.

    Interface only: actual output storage is implemented in a later task. The
    implementation will write raw/cleaned CSVs and JSON report on success, or
    only the JSON report on structural failure, without writing to data/raw/.
    """
    raise NotImplementedError


def run_import_workflow(
    paths: Sequence[str | Path],
    *,
    processed_dir: str | Path = Path("data/processed"),
    report_dir: str | Path = Path("results/reports"),
) -> dict[str, Any]:
    """Run the solar CSV import workflow end to end.

    Interface only: actual workflow orchestration is implemented in a later
    task. The implementation will compose public stage functions in the fixed
    order, use explicit input-path order for duplicate keep_first priority, and
    return the report dictionary written for the run.
    """
    raise NotImplementedError
