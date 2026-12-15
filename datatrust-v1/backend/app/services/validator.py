"""Vectorized Pandas CSV validation engine for nulls, types, and duplicates."""

from __future__ import annotations

import io
import math
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.schemas import SupportedType, ValidationRules

NULL_MARKERS = frozenset({"", "null", "none", "na", "n/a", "nan"})
BOOL_MARKERS = frozenset({"true", "false", "1", "0", "yes", "no"})
INT_PATTERN = r"^[+-]?\d+$"


@dataclass(slots=True)
class IssueRecord:
    """In-memory representation of a single validation failure."""

    row_number: int
    column_name: str
    check_type: str
    severity: str
    actual_value: str | None
    message: str


@dataclass(slots=True)
class ValidationResult:
    """Aggregated outcome of validating a CSV dataset."""

    total_rows: int
    total_columns: int
    total_issues: int
    null_issues_count: int
    type_issues_count: int
    duplicate_issues_count: int
    pass_rate: float
    duration_ms: float
    per_column_counts: dict[str, int] = field(default_factory=dict)
    issues: list[IssueRecord] = field(default_factory=list)
    issues_truncated: bool = False


def _validate_referenced_columns(
    df_columns: pd.Index,
    rules: ValidationRules,
) -> list:
    """Validate column presence and return active ColumnRules present in the CSV."""
    available = set(df_columns)
    missing_required = sorted(
        rule.name for rule in rules.columns if rule.required and rule.name not in available
    )
    if missing_required:
        raise ValueError(f"Required columns not found in CSV: {', '.join(missing_required)}")

    if rules.duplicate_subset:
        missing_dup = sorted(col for col in rules.duplicate_subset if col not in available)
        if missing_dup:
            raise ValueError(
                f"Duplicate subset columns not found in CSV: {', '.join(missing_dup)}"
            )

    return [rule for rule in rules.columns if rule.name in available]


def _null_mask(series: pd.Series) -> pd.Series:
    """Return a boolean mask where values are empty or null-like strings."""
    stripped = series.str.strip()
    return (stripped == "") | stripped.str.lower().isin(NULL_MARKERS)


def _invalid_type_mask(non_null: pd.Series, expected_type: SupportedType) -> pd.Series:
    """Return a boolean mask of non-null values that fail the expected type check."""
    if expected_type == "str":
        return pd.Series(False, index=non_null.index)

    stripped = non_null.str.strip()

    if expected_type == "int":
        return ~stripped.str.match(INT_PATTERN, na=False)

    if expected_type == "float":
        numeric = pd.to_numeric(stripped, errors="coerce")
        return numeric.isna() | ~np.isfinite(numeric.to_numpy(dtype=float, na_value=math.nan))

    if expected_type == "bool":
        return ~stripped.str.lower().isin(BOOL_MARKERS)

    if expected_type == "date":
        parsed = pd.to_datetime(stripped, errors="coerce", format="mixed")
        return parsed.isna()

    raise ValueError(f"Unsupported column type: {expected_type}")


def _append_issues_from_mask(
    issues: list[IssueRecord],
    series: pd.Series,
    mask: pd.Series,
    column_name: str,
    check_type: str,
    message_template: str,
    max_samples: int,
) -> int:
    """Collect sample issue records up to max_samples and return exact failing count."""
    failing_indices = mask.index[mask].to_numpy()
    count = len(failing_indices)
    if count == 0 or len(issues) >= max_samples:
        return count

    remaining = max_samples - len(issues)
    for idx in failing_indices[:remaining]:
        raw_val = series.iat[idx]
        actual = str(raw_val)[:500] if raw_val != "" else None
        issues.append(
            IssueRecord(
                row_number=int(idx) + 1,
                column_name=column_name,
                check_type=check_type,
                severity="error",
                actual_value=actual,
                message=message_template.format(column=column_name, value=raw_val),
            )
        )
    return count


def validate_csv_bytes(
    content: bytes,
    rules: ValidationRules,
) -> ValidationResult:
    """Validate raw CSV bytes against ValidationRules using vectorized Pandas ops."""
    started = time.perf_counter()

    if not content or not content.strip():
        raise ValueError("Uploaded CSV file is empty.")

    try:
        df = pd.read_csv(
            io.BytesIO(content),
            dtype=str,
            keep_default_na=False,
        )
    except pd.errors.EmptyDataError as exc:
        raise ValueError("Uploaded CSV file contains no columns or data.") from exc
    except Exception as exc:
        raise ValueError(f"Failed to parse CSV file: {exc}") from exc

    total_rows, total_columns = df.shape
    active_rules = _validate_referenced_columns(df.columns, rules)

    if total_rows == 0:
        duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return ValidationResult(
            total_rows=0,
            total_columns=total_columns,
            total_issues=0,
            null_issues_count=0,
            type_issues_count=0,
            duplicate_issues_count=0,
            pass_rate=100.0,
            duration_ms=duration_ms,
        )

    issues: list[IssueRecord] = []
    per_column_counts: dict[str, int] = {}
    failing_row_mask = np.zeros(total_rows, dtype=bool)
    null_count = 0
    type_count = 0

    for rule in active_rules:
        col = rule.name
        col_null_mask = _null_mask(df[col])

        if not rule.allow_null:
            failing_row_mask |= col_null_mask.to_numpy()
            col_nulls = _append_issues_from_mask(
                issues=issues,
                series=df[col],
                mask=col_null_mask,
                column_name=col,
                check_type="null",
                message_template="Null or empty value in required column '{column}'.",
                max_samples=rules.max_sample_issues,
            )
            if col_nulls:
                null_count += col_nulls
                per_column_counts[col] = per_column_counts.get(col, 0) + col_nulls

        if rule.dtype != "str":
            non_null_series = df[col][~col_null_mask]
            if not non_null_series.empty:
                invalid_submask = _invalid_type_mask(non_null_series, rule.dtype)
                full_invalid_mask = pd.Series(False, index=df.index)
                full_invalid_mask.loc[invalid_submask.index] = invalid_submask
                failing_row_mask |= full_invalid_mask.to_numpy()

                col_types = _append_issues_from_mask(
                    issues=issues,
                    series=df[col],
                    mask=full_invalid_mask,
                    column_name=col,
                    check_type="type",
                    message_template=(
                        f"Invalid {rule.dtype} value '{{value}}' in column '{{column}}'."
                    ),
                    max_samples=rules.max_sample_issues,
                )
                if col_types:
                    type_count += col_types
                    per_column_counts[col] = per_column_counts.get(col, 0) + col_types

    duplicate_count = 0
    dup_subset = rules.duplicate_subset if rules.duplicate_subset else None
    if dup_subset is not None or rules.check_full_row_duplicates:
        dup_mask = df.duplicated(subset=dup_subset, keep="first")
        failing_row_mask |= dup_mask.to_numpy()
        col_label = ", ".join(dup_subset) if dup_subset else "__row__"
        dup_series = (
            df[dup_subset[0]]
            if dup_subset and len(dup_subset) == 1
            else df[dup_subset].agg(" | ".join, axis=1)
            if dup_subset
            else pd.Series(["<full row>"] * total_rows, index=df.index)
        )
        duplicate_count = _append_issues_from_mask(
            issues=issues,
            series=dup_series,
            mask=dup_mask,
            column_name=col_label,
            check_type="duplicate",
            message_template="Duplicate value '{value}' detected for '{column}'.",
            max_samples=rules.max_sample_issues,
        )
        if duplicate_count:
            per_column_counts[col_label] = per_column_counts.get(col_label, 0) + duplicate_count

    total_issues = null_count + type_count + duplicate_count
    failing_rows = int(failing_row_mask.sum())
    pass_rate = round(max(0.0, (1.0 - (failing_rows / total_rows)) * 100.0), 2)
    duration_ms = round((time.perf_counter() - started) * 1000.0, 2)

    return ValidationResult(
        total_rows=total_rows,
        total_columns=total_columns,
        total_issues=total_issues,
        null_issues_count=null_count,
        type_issues_count=type_count,
        duplicate_issues_count=duplicate_count,
        pass_rate=pass_rate,
        duration_ms=duration_ms,
        per_column_counts=per_column_counts,
        issues=issues,
        issues_truncated=total_issues > len(issues),
    )
