"""FastAPI Application Entry Point for VisiProof AI.

Provides RESTful API endpoints for benchmark generation, independent validation,
reviewer inspection, dataset export, and multimodal model evaluation.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .routers import evaluations, families, health, runs


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Enforce strict security validation on application startup."""
    settings.validate_security()
    yield


app = FastAPI(
    title="VisiProof AI API",
    description="VisiProof AI — Visual Intelligence Benchmarking Platform (Innodata Hackathon Track 2)",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS configuration allowing local development origins
allowed_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(health.router)
app.include_router(families.router)
app.include_router(runs.router)
app.include_router(evaluations.router)


@app.exception_handler(NotImplementedError)
async def not_implemented_exception_handler(request: Request, exc: NotImplementedError):
    """Return HTTP 503 Service Unavailable for modules pending teammate implementation."""
    return JSONResponse(
        status_code=503,
        content={"detail": f"Service Unavailable: {str(exc)}"},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Sanitize internal errors to prevent secret leakage in tracebacks."""
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Check server logs."},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("services.api.main:app", host=settings.api_host, port=settings.api_port, reload=True)
