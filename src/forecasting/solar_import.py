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

    Applies six sequential removal stages:
    1. missing_identifier
    2. missing_date
    3. invalid_date
    4. missing_capacity
    5. invalid_capacity (including zero and negative)
    6. duplicate_identifier (keep_first on non-missing stripped IDs among records surviving 1-5)

    Returns (cleaned_dataframe, cleaning_summary).
    Does not mutate input DataFrame.
    """
    id_col = "MaStR-Nr. der Einheit"
    date_col = "Inbetriebnahmedatum der Einheit"
    cap_col = "Nettonennleistung der Einheit"

    input_record_count = len(consolidated)
    removal_counts = {
        "missing_identifier": 0,
        "missing_date": 0,
        "invalid_date": 0,
        "missing_capacity": 0,
        "invalid_capacity": 0,
        "duplicate_identifier": 0,
    }

    surviving_indices: list[int] = []
    seen_valid_ids: set[str] = set()

    for idx in range(input_record_count):
        row = consolidated.iloc[idx]

        # Stage 1: missing_identifier
        raw_id = row.get(id_col)
        if _is_missing(raw_id):
            removal_counts["missing_identifier"] += 1
            continue

        # Stage 2: missing_date
        raw_date = row.get(date_col)
        if _is_missing(raw_date):
            removal_counts["missing_date"] += 1
            continue

        # Stage 3: invalid_date
        if _parse_date(raw_date) is None:
            removal_counts["invalid_date"] += 1
            continue

        # Stage 4: missing_capacity
        raw_cap = row.get(cap_col)
        if _is_missing(raw_cap):
            removal_counts["missing_capacity"] += 1
            continue

        # Stage 5: invalid_capacity
        if _parse_capacity(raw_cap) is None:
            removal_counts["invalid_capacity"] += 1
            continue

        # Stage 6: duplicate_identifier (keep_first among surviving valid records)
        norm_id = str(raw_id).strip()
        if norm_id in seen_valid_ids:
            removal_counts["duplicate_identifier"] += 1
            continue
        else:
            seen_valid_ids.add(norm_id)
            surviving_indices.append(idx)

    cleaned_dataframe = consolidated.iloc[surviving_indices].copy().reset_index(drop=True)
    output_record_count = len(cleaned_dataframe)
    removed_record_count = input_record_count - output_record_count

    cleaning_summary = {
        "duplicate_handling": "keep_first",
        "input_record_count": input_record_count,
        "output_record_count": output_record_count,
        "removed_record_count": removed_record_count,
        "removal_counts": removal_counts,
    }

    return cleaned_dataframe, cleaning_summary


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

    Validates consistency of inputs and constructs the fixed ten-key report structure
    for either successful runs or structural-failure runs.
    """
    if len(schema_results) != len(batches):
        raise ValueError("schema_results length does not match batches")
    for batch, res in zip(batches, schema_results):
        if res["source_path"] != str(batch.source_path):
            raise ValueError("schema_results source_path does not match batch source_path in order")

    if consolidation_status not in ("succeeded", "failed_structural_validation"):
        raise ValueError(f"Invalid consolidation_status: {consolidation_status!r}")

    total_imported_record_count = sum(len(b.dataframe) for b in batches)

    if consolidation_status == "succeeded":
        if record_results is None or len(record_results) != len(batches):
            raise ValueError("record_results must be provided and match batches length on success")
        if duplicate_result is None or cleaning_summary is None:
            raise ValueError("duplicate_result and cleaning_summary must be provided on success")
        if consolidated_record_count != total_imported_record_count:
            raise ValueError("consolidated_record_count must equal total_imported_record_count on success")
        if consolidated_output_path is None or cleaned_output_path is None:
            raise ValueError("consolidated_output_path and cleaned_output_path must be provided on success")
        if failure_reason is not None:
            raise ValueError("failure_reason must be None on success")

        # Verify cleaning invariants
        in_cnt = cleaning_summary.get("input_record_count")
        out_cnt = cleaning_summary.get("output_record_count")
        rem_cnt = cleaning_summary.get("removed_record_count")
        rem_counts = cleaning_summary.get("removal_counts", {})
        if in_cnt != total_imported_record_count:
            raise ValueError("cleaning_summary input_record_count must equal total_imported_record_count")
        if in_cnt != out_cnt + rem_cnt:
            raise ValueError("cleaning input_record_count != output_record_count + removed_record_count")
        if sum(rem_counts.values()) != rem_cnt:
            raise ValueError("sum of cleaning removal_counts does not equal removed_record_count")

    else:  # failed_structural_validation
        if record_results is not None or duplicate_result is not None or cleaning_summary is not None:
            raise ValueError("record_results, duplicate_result, cleaning_summary must be None on failure")
        if consolidated_record_count is not None or consolidated_output_path is not None or cleaned_output_path is not None:
            raise ValueError("consolidated record count and output paths must be None on failure")
        if not failure_reason or not isinstance(failure_reason, str):
            raise ValueError("failure_reason must be a non-empty string on failure")

    # Build batches report list
    batches_report = []
    for i, (batch, schema_res) in enumerate(zip(batches, schema_results)):
        df = batch.dataframe
        missing_val_counts = {
            col: sum(1 for v in df[col] if _is_missing(v))
            for col in df.columns
        }

        batch_entry = {
            "file_name": batch.source_path.name,
            "source_path": str(batch.source_path),
            "record_count": len(df),
            "columns": list(df.columns),
            "missing_required_columns": schema_res["missing_required_columns"],
            "additional_columns": schema_res["additional_columns"],
            "schema_valid": schema_res["valid"],
            "record_quality": {
                "missing_value_counts": missing_val_counts,
            },
        }

        if consolidation_status == "succeeded":
            rec_res = record_results[i]
            batch_entry["record_quality"]["status"] = "completed"
            batch_entry["record_quality"]["valid"] = rec_res["valid"]
            batch_entry["record_quality"]["issue_counts"] = rec_res["issue_counts"]
            batch_entry["record_quality"]["affected_records"] = rec_res["affected_records"]
        else:
            batch_entry["record_quality"]["status"] = "not_run"
            batch_entry["record_quality"]["valid"] = None
            batch_entry["record_quality"]["issue_counts"] = None
            batch_entry["record_quality"]["affected_records"] = None

        batches_report.append(batch_entry)

    # Date coverage
    date_col = "Inbetriebnahmedatum der Einheit"
    valid_dates: list[datetime.date] = []
    if consolidation_status == "succeeded":
        for batch in batches:
            df = batch.dataframe
            if date_col in df.columns:
                for v in df[date_col]:
                    dt = _parse_date(v)
                    if dt is not None:
                        valid_dates.append(dt)

        valid_date_count = len(valid_dates)
        missing_or_invalid_date_count = total_imported_record_count - valid_date_count
        min_date_str = min(valid_dates).strftime("%Y-%m-%d") if valid_dates else None
        max_date_str = max(valid_dates).strftime("%Y-%m-%d") if valid_dates else None

        date_coverage = {
            "status": "completed",
            "scope": "raw_input_commissioning_dates",
            "min_date": min_date_str,
            "max_date": max_date_str,
            "valid_date_count": valid_date_count,
            "missing_or_invalid_date_count": missing_or_invalid_date_count,
        }
    else:
        date_coverage = {
            "status": "not_run",
            "scope": "raw_input_commissioning_dates",
            "min_date": None,
            "max_date": None,
            "valid_date_count": None,
            "missing_or_invalid_date_count": None,
        }

    # Duplicate validation report section
    if consolidation_status == "succeeded" and duplicate_result is not None:
        duplicate_validation = {
            "status": "completed",
            "duplicate_identifier_count": duplicate_result["duplicate_identifier_count"],
            "excess_duplicate_record_count": duplicate_result["excess_duplicate_record_count"],
            "affected_records": duplicate_result["affected_records"],
        }
    else:
        duplicate_validation = {
            "status": "not_run",
            "duplicate_identifier_count": None,
            "excess_duplicate_record_count": None,
            "affected_records": None,
        }

    # Cleaning report section
    if consolidation_status == "succeeded" and cleaning_summary is not None:
        cleaning_report = {
            "status": "completed",
            "duplicate_handling": cleaning_summary["duplicate_handling"],
            "input_record_count": cleaning_summary["input_record_count"],
            "output_record_count": cleaning_summary["output_record_count"],
            "removed_record_count": cleaning_summary["removed_record_count"],
            "removal_counts": cleaning_summary["removal_counts"],
            "output_path": str(Path(cleaned_output_path)),
        }
    else:
        cleaning_report = {
            "status": "not_run",
            "duplicate_handling": "keep_first",
            "input_record_count": None,
            "output_record_count": None,
            "removed_record_count": None,
            "removal_counts": None,
            "output_path": None,
        }

    report = {
        "required_columns": list(REQUIRED_COLUMNS),
        "batches": batches_report,
        "total_imported_record_count": total_imported_record_count,
        "consolidation_status": consolidation_status,
        "consolidated_record_count": total_imported_record_count if consolidation_status == "succeeded" else None,
        "consolidated_output_path": str(Path(consolidated_output_path)) if consolidated_output_path is not None else None,
        "failure_reason": failure_reason,
        "duplicate_validation": duplicate_validation,
        "date_coverage": date_coverage,
        "cleaning": cleaning_report,
    }

    return report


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

    Writes consolidated raw CSV, cleaned CSV, and JSON validation report on success,
    or only the JSON validation report on structural failure. Never writes to data/raw/.
    """
    status = report.get("consolidation_status")
    report_p = Path(report_path)

    if status == "succeeded":
        if consolidated is None or cleaned is None or consolidated_path is None or cleaned_path is None:
            raise ValueError("DataFrames and output paths must be provided on success")

        expected_cons_path = report.get("consolidated_output_path")
        expected_clean_path = report.get("cleaning", {}).get("output_path")

        if str(Path(consolidated_path)) != expected_cons_path:
            raise ValueError("consolidated_path does not match report consolidated_output_path")
        if str(Path(cleaned_path)) != expected_clean_path:
            raise ValueError("cleaned_path does not match report cleaning.output_path")

        # Ensure parent directories exist
        report_p.parent.mkdir(parents=True, exist_ok=True)
        Path(consolidated_path).parent.mkdir(parents=True, exist_ok=True)
        Path(cleaned_path).parent.mkdir(parents=True, exist_ok=True)

        # Write datasets
        consolidated.to_csv(consolidated_path, sep=";", encoding="utf-8-sig", index=False)
        cleaned.to_csv(cleaned_path, sep=";", encoding="utf-8-sig", index=False)

    elif status == "failed_structural_validation":
        if consolidated is not None or cleaned is not None or consolidated_path is not None or cleaned_path is not None:
            raise ValueError("DataFrames and dataset paths must be None on structural failure")

        report_p.parent.mkdir(parents=True, exist_ok=True)

    else:
        raise ValueError(f"Unknown consolidation_status: {status!r}")

    # Write report last as JSON with allow_nan=False
    import json
    report_str = json.dumps(report, allow_nan=False, indent=2)
    report_p.write_text(report_str, encoding="utf-8")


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
