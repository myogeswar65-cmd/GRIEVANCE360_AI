from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.civic_pulse import build_civic_pulse_overview

router = APIRouter(prefix="/civic-pulse", tags=["CivicPulse Geo-Intelligence"])


@router.get("/overview")
def get_civic_pulse_overview(db: Session = Depends(get_db)):
    """Interactive map coordinates, spatial-semantic clusters, and hotspot signals."""
    return build_civic_pulse_overview(db)
