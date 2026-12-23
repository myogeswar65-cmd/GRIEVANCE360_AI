from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import civic_pulse, evaluation, governance, grievances, intelligence, resolution, routing, voice, voice_evaluation
from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.services.seed import seed_demo_grievances, seed_reference_data

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_reference_data(db)
        if settings.enable_dev_seed:
            seed_demo_grievances(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Modular monolith REST API for GRIEVANCE360 AI — multilingual citizen grievance "
        "intake, explainable AI classification, smart department routing, CivicPulse "
        "geo-intelligence, resolution accountability, and future n8n/Power BI integration hooks."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["System"])
def root_status():
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "health": "/api/v1/health",
        "docs": "/docs",
    }


@app.get("/api/v1/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "database_mode": "postgresql" if settings.is_postgres else "sqlite_dev_override",
        "ai_engine_mode": "heuristic_mvp_engine",
        "n8n_webhook_configured": bool(settings.n8n_webhook_url),
        "email_notifications_configured": settings.smtp_configured,
    }


app.include_router(grievances.router, prefix="/api/v1")
app.include_router(voice.router, prefix="/api/v1")
app.include_router(voice_evaluation.router, prefix="/api/v1")
app.include_router(intelligence.router, prefix="/api/v1")
app.include_router(evaluation.router, prefix="/api/v1")
app.include_router(routing.router, prefix="/api/v1")
app.include_router(resolution.router, prefix="/api/v1")
app.include_router(civic_pulse.router, prefix="/api/v1")
app.include_router(governance.router, prefix="/api/v1")
