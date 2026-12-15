"""FastAPI application entrypoint for DataTrust."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.routers import reports

OPENAPI_TAGS = [
    {
        "name": "Health",
        "description": "Service liveness and readiness checks.",
    },
    {
        "name": "Reports",
        "description": "CSV validation execution and persisted report management.",
    },
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize database tables on application startup."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="DataTrust API",
    description="High-speed vectorized CSV data quality validation service.",
    version="1.0.0",
    openapi_tags=OPENAPI_TAGS,
    lifespan=lifespan,
)

raw_origins = os.getenv("CORS_ORIGINS", "*")
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(reports.router, prefix="/api")


@app.get("/api/health", tags=["Health"], summary="Health check")
def health_check() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}
