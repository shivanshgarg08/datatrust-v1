"""Pydantic v2 schemas for validation rules and report responses."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SupportedType = Literal["int", "float", "bool", "date", "str"]


class ColumnRule(BaseModel):
    """Validation rule for a single CSV column."""

    name: str = Field(..., min_length=1, description="Column header name in the CSV.")
    dtype: SupportedType = Field(
        default="str",
        description="Expected data type: int, float, bool, date, or str.",
    )
    allow_null: bool = Field(
        default=True,
        description="Whether null/empty values are permitted in this column.",
    )
    required: bool = Field(
        default=True,
        description="Whether this column must be present in the CSV header.",
    )


class ValidationRules(BaseModel):
    """Top-level rule configuration for vectorized CSV validation."""

    columns: list[ColumnRule] = Field(
        default_factory=list,
        description="Per-column nullability and data-type rules.",
    )
    duplicate_subset: list[str] | None = Field(
        default=None,
        description="Column subset to check for duplicate rows.",
    )
    check_full_row_duplicates: bool = Field(
        default=False,
        description="Check for full-row duplicates across all columns.",
    )
    max_sample_issues: int = Field(
        default=100,
        ge=1,
        le=1000,
        description="Maximum number of sample issue rows persisted per report.",
    )


class ValidationIssueOut(BaseModel):
    """Serialized validation issue sample."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    row_number: int
    column_name: str
    check_type: str
    severity: str
    actual_value: str | None
    message: str


class ReportSummary(BaseModel):
    """Summary metadata for a validation report."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    total_rows: int
    total_columns: int
    total_issues: int
    null_issues_count: int
    type_issues_count: int
    duplicate_issues_count: int
    pass_rate: float
    duration_ms: float
    created_at: datetime


class ReportDetail(ReportSummary):
    """Detailed validation report including rules, per-column counts, and sampled issues."""

    rules_config: dict[str, Any]
    per_column_counts: dict[str, int]
    issues: list[ValidationIssueOut]
    issues_truncated: bool = False
