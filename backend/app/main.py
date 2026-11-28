
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import settings
from app.db.session import engine

from app.api.documents import router as documents_router
from app.api.interviews import router as interviews_router

from app.services.chroma_service import check_chromadb


app = FastAPI(
    title=settings.app_name,
    description="AI-powered mock interview and voice coaching platform",
    version="1.0.0"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


app.include_router(documents_router)
app.include_router(interviews_router)


@app.get("/")
def root():
    return {
        "project": settings.app_name,
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "application": settings.app_name
    }


@app.get("/health/database")
def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {"postgresql": "connected"}

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"PostgreSQL connection failed: {str(error)}"
        )


@app.get("/health/chromadb")
def chromadb_health():
    try:
        check_chromadb()
        return {"chromadb": "connected"}

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"ChromaDB connection failed: {str(error)}"
        )


@app.get("/health/services")
def services_health():
    results = {
        "application": "running",
        "postgresql": "unknown",
        "chromadb": "unknown",
        "groq": (
            "configured"
            if settings.groq_api_key
            else "api_key_missing"
        ),
        "pipecat": "installed"
    }

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        results["postgresql"] = "connected"

    except Exception:
        results["postgresql"] = "disconnected"

    try:
        check_chromadb()
        results["chromadb"] = "connected"

    except Exception:
        results["chromadb"] = "disconnected"

    return results
