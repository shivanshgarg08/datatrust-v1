"""API routes for CSV validation and report management."""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ValidationIssue, ValidationReport
from app.schemas import (
    ReportDetail,
    ReportSummary,
    ValidationIssueOut,
    ValidationRules,
)
from app.services.validator import validate_csv_bytes

router = APIRouter(tags=["Reports"])


def _to_detail(report: ValidationReport, issues: list[ValidationIssue]) -> ReportDetail:
    """Convert ORM report and sampled issues into a ReportDetail response."""
    parsed_rules = json.loads(report.rules_config) if report.rules_config else {}
    parsed_col_counts = json.loads(report.per_column_counts) if report.per_column_counts else {}
    return ReportDetail(
        id=report.id,
        filename=report.filename,
        total_rows=report.total_rows,
        total_columns=report.total_columns,
        total_issues=report.total_issues,
        null_issues_count=report.null_issues_count,
        type_issues_count=report.type_issues_count,
        duplicate_issues_count=report.duplicate_issues_count,
        pass_rate=report.pass_rate,
        duration_ms=report.duration_ms,
        created_at=report.created_at,
        rules_config=parsed_rules,
        per_column_counts=parsed_col_counts,
        issues=[ValidationIssueOut.model_validate(item) for item in issues],
        issues_truncated=report.total_issues > len(issues),
    )


def _ensure_csv_upload(file: UploadFile) -> None:
    """Validate that the uploaded file has a .csv extension or CSV content type."""
    filename = (file.filename or "").lower()
    content_type = (file.content_type or "").lower()
    is_csv_ext = filename.endswith(".csv")
    is_csv_mime = content_type in {"text/csv", "application/csv", "application/vnd.ms-excel"}
    if not is_csv_ext and not is_csv_mime:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Please upload a .csv file.",
        )


@router.post(
    "/validate",
    response_model=ReportDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Validate an uploaded CSV file",
    description="Run vectorized null, type, and duplicate checks on a CSV and persist the report.",
)
async def validate_csv_endpoint(
    file: Annotated[UploadFile, File(...)],
    db: Annotated[Session, Depends(get_db)],
    rules: Annotated[str, Form()] = "{}",
) -> ReportDetail:
    """Validate an uploaded CSV file against JSON rules and persist the report."""
    _ensure_csv_upload(file)

    try:
        parsed_rules = ValidationRules.model_validate_json(rules)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Invalid rules JSON: {exc}",
        ) from exc

    content = await file.read()
    try:
        result = validate_csv_bytes(content, parsed_rules)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    report = ValidationReport(
        filename=file.filename or "uploaded.csv",
        total_rows=result.total_rows,
        total_columns=result.total_columns,
        total_issues=result.total_issues,
        null_issues_count=result.null_issues_count,
        type_issues_count=result.type_issues_count,
        duplicate_issues_count=result.duplicate_issues_count,
        pass_rate=result.pass_rate,
        duration_ms=result.duration_ms,
        rules_config=parsed_rules.model_dump_json(),
        per_column_counts=json.dumps(result.per_column_counts),
    )
    db.add(report)
    db.flush()

    issue_models = [
        ValidationIssue(
            report_id=report.id,
            row_number=issue.row_number,
            column_name=issue.column_name,
            check_type=issue.check_type,
            severity=issue.severity,
            actual_value=issue.actual_value,
            message=issue.message,
        )
        for issue in result.issues
    ]
    if issue_models:
        db.add_all(issue_models)

    db.commit()
    db.refresh(report)
    return _to_detail(report, report.issues)


@router.get(
    "/reports",
    response_model=list[ReportSummary],
    summary="List validation reports",
    description="Return persisted validation report summaries ordered from newest to oldest.",
)
def list_reports(
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ValidationReport]:
    """List validation reports ordered from newest to oldest."""
    return (
        db.query(ValidationReport)
        .order_by(ValidationReport.created_at.desc(), ValidationReport.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get(
    "/reports/{report_id}",
    response_model=ReportDetail,
    summary="Get validation report detail",
    description="Retrieve a single validation report with per-column counts and sampled issues.",
)
def get_report(
    report_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> ReportDetail:
    """Retrieve a single validation report with its persisted issue samples."""
    report = db.query(ValidationReport).filter(ValidationReport.id == report_id).first()
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report {report_id} not found.",
        )
    return _to_detail(report, report.issues)


@router.delete(
    "/reports/{report_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a validation report",
    description="Delete a validation report and cascade-delete its sampled issues.",
)
def delete_report(
    report_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Delete a validation report and its associated issues."""
    report = db.query(ValidationReport).filter(ValidationReport.id == report_id).first()
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report {report_id} not found.",
        )
    db.delete(report)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
