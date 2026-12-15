# AGENTS.md — DataTrust v1

## Architecture Overview
- **Backend (`backend/app/`)**: FastAPI + SQLAlchemy (SQLite) + Pydantic v2 + vectorized Pandas validation engine (`app/services/validator.py`).
- **Frontend (`frontend/`)**: Static HTML/CSS/JS dashboard communicating with `/api/*`.
- **Reverse Proxy (`nginx/default.conf`)**: Serves static frontend assets and proxies `/api/` to the FastAPI backend with `client_max_body_size 50M`.

## Key Commands
- **Install backend dependencies**:
  ```bash
  cd backend
  python -m pip install -r requirements.txt
  ```
- **Run API locally**:
  ```bash
  cd backend
  uvicorn app.main:app --reload --port 8000
  ```
- **Run tests (unit + API + 50k E2E benchmark)**:
  ```bash
  cd backend
  pytest -v
  ```
- **Generate 50k-row deterministic CSV**:
  ```bash
  cd backend
  python scripts/generate_50k_csv.py --output sample_50k.csv
  ```
- **Run full stack with Docker Compose**:
  ```bash
  docker compose up --build
  ```

## Conventions
- Validation rules are defined by `ValidationRulesConfig` (`not_null_columns`, `column_types`, `unique_columns`, `check_full_row_duplicates`, `max_issues_stored`).
- Null checks run before type checks so null cells are not double-counted as type errors.
- `tests/conftest.py` overrides `get_db` with an isolated per-test temporary SQLite database.
