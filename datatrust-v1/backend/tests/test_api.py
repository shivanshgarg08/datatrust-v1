"""API integration tests and 50,000-row E2E benchmark test."""

import json
import time
from pathlib import Path

from fastapi.testclient import TestClient

from scripts.generate_50k_csv import generate_csv


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_validate_list_get_and_delete_report(client: TestClient) -> None:
    csv_bytes = (
        b"id,name,age\n"
        b"1,Alice,30\n"
        b"2,,twenty\n"
        b"1,Alice Dup,31\n"
    )

    rules = {
        "columns": [
            {"name": "id", "dtype": "int", "allow_null": False, "required": True},
            {"name": "name", "dtype": "str", "allow_null": False, "required": True},
            {"name": "age", "dtype": "int", "allow_null": False, "required": True},
        ],
        "duplicate_subset": ["id"],
    }

    create_resp = client.post(
        "/api/validate",
        files={"file": ("users.csv", csv_bytes, "text/csv")},
        data={"rules": json.dumps(rules)},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    report_id = created["id"]

    assert created["filename"] == "users.csv"
    assert created["total_rows"] == 3
    assert created["total_columns"] == 3
    assert created["null_issues_count"] == 1
    assert created["type_issues_count"] == 1
    assert created["duplicate_issues_count"] == 1
    assert created["total_issues"] == 3
    assert created["per_column_counts"]["name"] == 1
    assert created["per_column_counts"]["age"] == 1
    assert len(created["issues"]) == 3

    list_resp = client.get("/api/reports")
    assert list_resp.status_code == 200
    reports = list_resp.json()
    assert len(reports) == 1
    assert reports[0]["id"] == report_id

    get_resp = client.get(f"/api/reports/{report_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == report_id
    assert len(get_resp.json()["issues"]) == 3

    del_resp = client.delete(f"/api/reports/{report_id}")
    assert del_resp.status_code == 204

    missing_resp = client.get(f"/api/reports/{report_id}")
    assert missing_resp.status_code == 404


def test_validate_error_status_codes(client: TestClient) -> None:
    # Invalid rules JSON -> 422
    bad_json_resp = client.post(
        "/api/validate",
        files={"file": ("data.csv", b"id,name\n1,A\n", "text/csv")},
        data={"rules": "{not-valid-json"},
    )
    assert bad_json_resp.status_code == 422

    # Missing required column -> 400
    missing_col_resp = client.post(
        "/api/validate",
        files={"file": ("data.csv", b"id,name\n1,A\n", "text/csv")},
        data={
            "rules": json.dumps(
                {"columns": [{"name": "nonexistent", "dtype": "str", "required": True}]}
            )
        },
    )
    assert missing_col_resp.status_code == 400
    assert "nonexistent" in missing_col_resp.json()["detail"]

    # Non-CSV file -> 400
    non_csv_resp = client.post(
        "/api/validate",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
        data={"rules": "{}"},
    )
    assert non_csv_resp.status_code == 400

    # Empty CSV file -> 400
    empty_resp = client.post(
        "/api/validate",
        files={"file": ("empty.csv", b"   \n", "text/csv")},
        data={"rules": "{}"},
    )
    assert empty_resp.status_code == 400


def test_50k_row_e2e_benchmark(client: TestClient, tmp_path: Path) -> None:
    csv_path = tmp_path / "benchmark_50k.csv"
    seeded = generate_csv(csv_path, num_rows=50_000, seed=42)

    rules = {
        "columns": [
            {"name": "id", "dtype": "int", "allow_null": False, "required": True},
            {"name": "name", "dtype": "str", "allow_null": False, "required": True},
            {"name": "age", "dtype": "int", "allow_null": False, "required": True},
            {"name": "balance", "dtype": "float", "allow_null": False, "required": True},
            {"name": "signup_date", "dtype": "date", "allow_null": False, "required": True},
            {"name": "is_active", "dtype": "bool", "allow_null": False, "required": True},
        ],
        "duplicate_subset": ["id"],
        "max_sample_issues": 100,
    }

    csv_bytes = csv_path.read_bytes()
    start = time.perf_counter()
    resp = client.post(
        "/api/validate",
        files={"file": ("benchmark_50k.csv", csv_bytes, "text/csv")},
        data={"rules": json.dumps(rules)},
    )
    elapsed_s = time.perf_counter() - start

    assert resp.status_code == 201
    data = resp.json()
    assert data["total_rows"] == 50_000
    assert data["null_issues_count"] == seeded.null_errors
    assert data["type_issues_count"] == seeded.type_errors
    assert data["duplicate_issues_count"] == seeded.duplicate_errors
    assert data["total_issues"] == (
        seeded.null_errors + seeded.type_errors + seeded.duplicate_errors
    )
    assert len(data["issues"]) == 100
    assert data["issues_truncated"] is True
    assert elapsed_s < 5.0, f"50k validation took too long: {elapsed_s:.2f}s"

    # Confirm SQLite persistence via GET
    persisted = client.get(f"/api/reports/{data['id']}")
    assert persisted.status_code == 200
    assert len(persisted.json()["issues"]) == 100
