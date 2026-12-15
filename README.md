# DataTrust V1 — CSV Data Validation & Quality Platform

A full-stack CSV data validation and quality reporting platform built with **FastAPI**, **Pandas**, **Pydantic v2**, **SQLAlchemy**, and a zero-build **HTML5/CSS3/Vanilla JavaScript** dashboard. Designed to validate large datasets (50,000+ rows) against configurable schema rules using vectorized checks and persist structured audit reports in SQL.

---

## Live Demo

- **Frontend (Vercel):** `https://<your-vercel-app>.vercel.app`
- **Backend API Docs (Swagger / Render):** `https://<your-render-api>.onrender.com/docs`
- **Health Check:** `https://<your-render-api>.onrender.com/api/health`
- **Note:** The free-tier Render backend may take ~30–50 seconds to wake up on the first request after inactivity.

---

## System Architecture

```mermaid
flowchart LR
    U[User Browser] -->|HTTPS| V[Vercel: Static HTML/CSS/JS]
    V -->|REST API / Multipart CSV| R[Render: Dockerized FastAPI]
    R -->|Rule Validation| P[Pydantic v2 Schema Engine]
    R -->|Vectorized Checks| PD[Pandas Validation Engine]
    R -->|SQLAlchemy 2.0| DB[(Neon PostgreSQL / Local SQLite)]
```

### Design Highlights

- **Vectorized Pandas Validation:** Runs null checks, type coercion (`int`, `float`, `str`, `bool`, `date`), and duplicate detection without slow row-by-row Python loops—validating 50,000-row CSVs in seconds.
- **Pydantic v2 Rule Contracts:** Strictly validates user-supplied JSON schema rules and API request/response payloads before dataset processing begins.
- **Bounded Violation Storage:** Persists exact aggregate error counts per check type and per column alongside a capped sample of failing rows (`ValidationIssue` with `ON DELETE CASCADE`) to keep API payloads and database storage predictable.
- **Dual Database Support:** Uses **SQLite** out of the box for local development and isolated Pytest runs, and switches cleanly to **Neon PostgreSQL** via `DATABASE_URL` in production.

---

## Core Capabilities

- **3 Automated Quality Checks:**
  1. **Null Value Checks:** Flags missing values in non-nullable columns while permitting nulls where configured.
  2. **Data-Type Mismatch Checks:** Detects invalid values against declared column types (`int`, `float`, `str`, `bool`, `date`).
  3. **Duplicate Record Checks:** Identifies duplicate records across configurable key subsets or full rows.
- **Interactive Schema Rule Builder:** Add/remove column rules, toggle nullability, configure duplicate key columns, or edit raw JSON directly in the UI.
- **Report History & Filtering:** Browse all persisted validation runs, inspect per-column health metrics, filter sample violations by check type, and delete old reports.
- **Automated CI Pipeline:** GitHub Actions runs `ruff` linting and the full `pytest` + FastAPI `TestClient` suite (including the 50,000-row end-to-end test) on every push to `main`.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python 3.11+, FastAPI, Pydantic v2, Pandas, SQLAlchemy 2.0, Uvicorn |
| **Database** | PostgreSQL (Neon in production), SQLite (local dev & tests) |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript (ES6+) |
| **Testing & Quality** | Pytest, FastAPI `TestClient`, HTTPX, Ruff, GitHub Actions CI |
| **Deployment** | Docker + Render (Backend), Vercel (Frontend), Neon (PostgreSQL) |

---

## API Reference

Interactive OpenAPI/Swagger documentation is available at `/docs`.

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health and database status check |
| `POST` | `/api/validate` | Upload a CSV file (`file`) + schema config (`rules` JSON); runs checks and stores the report (`201`) |
| `GET` | `/api/reports` | List all stored validation reports (newest first) |
| `GET` | `/api/reports/{report_id}` | Retrieve full report details, per-column metrics, and sample violations |
| `DELETE` | `/api/reports/{report_id}` | Delete a stored report and its associated issues (`204`) |

### Example Schema Rules Payload

```json
{
  "columns": [
    { "name": "order_id", "dtype": "int", "allow_null": false, "required": true },
    { "name": "email", "dtype": "str", "allow_null": false, "required": true },
    { "name": "amount", "dtype": "float", "allow_null": false, "required": true },
    { "name": "order_date", "dtype": "date", "allow_null": true, "required": true }
  ],
  "duplicate_subset": ["order_id"]
}
```

---

## Project Structure

```text
datatrust-v1/
├── .github/workflows/ci.yml      # Ruff + Pytest CI pipeline
├── .gitignore                    # Repo hygiene (venvs, caches, local DBs, large CSVs)
├── AGENTS.md                     # Developer & agent workflow guide
├── README.md                     # Project documentation
├── docker-compose.yml            # Local multi-container stack
├── backend/
│   ├── Dockerfile                # Production container for Render
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py               # FastAPI app & CORS configuration
│   │   ├── database.py           # SQLAlchemy engine (SQLite / PostgreSQL)
│   │   ├── models.py             # ValidationReport & ValidationIssue tables
│   │   ├── schemas.py            # Pydantic v2 rule & response models
│   │   ├── services/validator.py # Vectorized Pandas validation engine
│   │   └── routers/reports.py    # /api/validate & /api/reports endpoints
│   ├── scripts/
│   │   └── generate_50k_csv.py   # Deterministic 50,000-row benchmark CSV generator
│   └── tests/
│       ├── conftest.py           # Isolated test DB & FastAPI TestClient
│       ├── test_validator.py     # Unit tests for all 3 check types
│       └── test_api.py           # API CRUD & 50k-row E2E tests
├── frontend/
│   ├── index.html                # Dashboard layout
│   ├── styles.css                # Responsive dark-mode styling
│   ├── config.js                 # Runtime API_BASE configuration
│   ├── app.js                    # Upload, rule builder & report viewer logic
│   └── vercel.json               # Vercel static hosting config
└── nginx/
    └── default.conf              # Reverse proxy config for Docker Compose
```

---

## Local Setup & Testing

### 1. Clone & Start Backend

```bash
git clone https://github.com/shivanshgarg08/datatrust-v1.git
cd datatrust-v1/backend

python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- **API:** `http://localhost:8000`
- **Swagger UI:** `http://localhost:8000/docs`

### 2. Run Automated Tests & Linter

```bash
cd backend
ruff check app tests
pytest -v
```

### 3. Generate a 50,000-Row Benchmark CSV

```bash
python backend/scripts/generate_50k_csv.py
```

### 4. Run Frontend Locally

Ensure `frontend/config.js` points to `http://localhost:8000/api`, then serve `frontend/`:

```bash
cd frontend
python -m http.server 5500
```

Open `http://localhost:5500` in your browser.

---

## Deployment Architecture

- **Database (Neon):** Managed PostgreSQL connected via `DATABASE_URL`.
- **Backend (Render + Docker):** Deployed from `backend/Dockerfile` with `DATABASE_URL` and strict origin allowlisting via `CORS_ORIGINS`.
- **Frontend (Vercel):** Deployed directly from `frontend/` as a static site with `frontend/config.js` pointing `window.API_BASE` to the Render API.
