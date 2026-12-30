"""MaStR solar PV CSV import interfaces and configurable CSV loading.

This module establishes the input/output interface for the
``add-data-import-validation`` change and implements configurable CSV loading.
Structural validation, record-level validation, raw consolidation, cleaning,
reporting, storage, and workflow orchestration are implemented in later tasks.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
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


def validate_record_quality(batch: LoadedBatch) -> dict[str, Any]:
    """Validate record-level data quality for one loaded batch.

    Interface only: actual record-level validation is implemented in a later task.
    """
    raise NotImplementedError


def validate_cross_batch_duplicates(
    batches: Sequence[LoadedBatch],
) -> dict[str, Any]:
    """Detect duplicate non-missing MaStR IDs across loaded batches.

    Interface only: actual cross-batch duplicate detection is implemented in a
    later task. The implementation will normalize IDs by trimming whitespace for
    comparison only, preserve source values, and report distinct duplicate IDs,
    excess duplicate record counts, and all affected occurrences.
    """
    raise NotImplementedError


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
