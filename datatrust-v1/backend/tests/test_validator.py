"""Unit tests for the vectorized Pandas validation engine."""

import pytest

from app.schemas import ColumnRule, ValidationRules
from app.services.validator import validate_csv_bytes


def test_null_checks_respect_allow_null_flag() -> None:
    csv_data = (
        b"id,name,nickname\n"
        b"1,Alice,Ali\n"
        b"2,,\n"
        b"3,   ,Bobby\n"
        b"4,NULL,\n"
        b"5,N/A,N/A\n"
    )

    rules = ValidationRules(
        columns=[
            ColumnRule(name="name", dtype="str", allow_null=False),
            ColumnRule(name="nickname", dtype="str", allow_null=True),
        ]
    )
    result = validate_csv_bytes(csv_data, rules)

    assert result.total_rows == 5
    assert result.null_issues_count == 4
    assert result.type_issues_count == 0
    assert result.duplicate_issues_count == 0
    assert result.per_column_counts == {"name": 4}
    assert [issue.row_number for issue in result.issues] == [2, 3, 4, 5]


def test_type_checks_for_all_supported_dtypes() -> None:
    csv_data = (
        b"age,score,active,joined,note\n"
        b"25,99.5,true,2025-01-15,ok\n"
        b"abc,10.0,yes,2025-02-01,ok\n"
        b"30,not_float,0,2025-03-10,ok\n"
        b"40,inf,maybe,not-a-date,ok\n"
        b"12.5,5.5,false,2025-04-01,ok\n"
    )

    rules = ValidationRules(
        columns=[
            ColumnRule(name="age", dtype="int", allow_null=False),
            ColumnRule(name="score", dtype="float", allow_null=False),
            ColumnRule(name="active", dtype="bool", allow_null=False),
            ColumnRule(name="joined", dtype="date", allow_null=False),
            ColumnRule(name="note", dtype="str", allow_null=False),
        ]
    )
    result = validate_csv_bytes(csv_data, rules)

    assert result.null_issues_count == 0
    assert result.type_issues_count == 6
    assert result.per_column_counts == {"age": 2, "score": 2, "active": 1, "joined": 1}
    assert result.pass_rate == 20.0


def test_duplicate_checks_subset_and_full_row() -> None:
    csv_data = (
        b"id,dept,name\n"
        b"1,eng,Alice\n"
        b"1,hr,Alice Copy\n"
        b"2,eng,Bob\n"
        b"2,eng,Bob\n"
    )

    subset_res = validate_csv_bytes(
        csv_data,
        ValidationRules(duplicate_subset=["id"]),
    )
    assert subset_res.duplicate_issues_count == 2
    assert [issue.row_number for issue in subset_res.issues] == [2, 4]

    full_res = validate_csv_bytes(
        csv_data,
        ValidationRules(check_full_row_duplicates=True),
    )
    assert full_res.duplicate_issues_count == 1
    assert full_res.issues[0].row_number == 4


def test_missing_required_column_raises_value_error() -> None:
    csv_data = b"id,name\n1,Alice\n"
    rules = ValidationRules(
        columns=[ColumnRule(name="email", dtype="str", allow_null=False, required=True)]
    )
    with pytest.raises(ValueError, match="email"):
        validate_csv_bytes(csv_data, rules)


def test_issue_samples_capped_at_100_while_preserving_exact_counts() -> None:
    rows = ["id,name"] + [f"{i}," for i in range(1, 251)]
    csv_data = ("\n".join(rows) + "\n").encode("utf-8")

    rules = ValidationRules(
        columns=[ColumnRule(name="name", dtype="str", allow_null=False)],
        max_sample_issues=100,
    )
    result = validate_csv_bytes(csv_data, rules)

    assert result.total_rows == 250
    assert result.null_issues_count == 250
    assert result.total_issues == 250
    assert result.per_column_counts == {"name": 250}
    assert len(result.issues) == 100
    assert result.issues_truncated is True
