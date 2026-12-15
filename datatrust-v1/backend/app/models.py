"""SQLAlchemy ORM models for validation reports and issues."""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ValidationReport(Base):
    """Stores summary metadata and metrics for a single CSV validation run."""

    __tablename__ = "validation_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    total_columns: Mapped[int] = mapped_column(Integer, nullable=False)
    total_issues: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    null_issues_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    type_issues_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_issues_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pass_rate: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    rules_config: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    per_column_counts: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    issues: Mapped[list["ValidationIssue"]] = relationship(
        "ValidationIssue",
        back_populates="report",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class ValidationIssue(Base):
    """Stores a sampled row/column validation failure linked to a report."""

    __tablename__ = "validation_issues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    report_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("validation_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    column_name: Mapped[str] = mapped_column(String(255), nullable=False)
    check_type: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="error")
    actual_value: Mapped[str | None] = mapped_column(String(512), nullable=True)
    message: Mapped[str] = mapped_column(String(512), nullable=False)

    report: Mapped["ValidationReport"] = relationship(
        "ValidationReport",
        back_populates="issues",
    )
