from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.serializers import serialize_detail
from app.database import get_db
from app.models.grievance import AuditLog, ComplaintAnalysis, Grievance
from app.schemas.grievance import ComplaintAnalysisOut, GrievanceDetailOut
from app.services.ai_intelligence import analyze_grievance
from app.services.routing_engine import create_routing_recommendation

router = APIRouter(prefix="/intelligence", tags=["Grievance Intelligence"])


@router.get("/analyses", response_model=list[ComplaintAnalysisOut])
def list_analyses(db: Session = Depends(get_db)):
    return (
        db.query(ComplaintAnalysis)
        .order_by(ComplaintAnalysis.analyzed_at.desc())
        .all()
    )


@router.post("/grievances/{grievance_id}/reanalyze", response_model=GrievanceDetailOut)
def reanalyze_grievance(grievance_id: int, db: Session = Depends(get_db)):
    g = db.query(Grievance).filter(Grievance.id == grievance_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Grievance not found.")

    analysis = analyze_grievance(db, g)
    if g.status in ("SUBMITTED", "ANALYZED", "PENDING_REVIEW"):
        create_routing_recommendation(db, g, analysis)

    db.add(
        AuditLog(
            grievance_id=g.id,
            actor_role="AI_ENGINE",
            actor_name="Grievance360 MVP Engine",
            event_type="AI_REANALYSIS_EXECUTED",
            previous_status=g.status,
            new_status=g.status,
            summary=(
                f"Re-analyzed complaint: {analysis.predicted_category} "
                f"({int(analysis.classification_confidence * 100)}% confidence), "
                f"{len(analysis.similar_complaints_json)} related record(s)."
            ),
            details_json={"is_simulated_mvp": True},
        )
    )
    db.commit()
    db.refresh(g)
    return serialize_detail(g)
