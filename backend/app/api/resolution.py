from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.serializers import serialize_detail
from app.database import get_db
from app.models.grievance import (
    AuditLog,
    CitizenFeedback,
    Grievance,
    ResolutionRecord,
)
from app.schemas.grievance import (
    FeedbackCreate,
    GrievanceDetailOut,
    ResolutionCreate,
)

router = APIRouter(tags=["Resolution Accountability"])


@router.post("/grievances/{grievance_id}/resolution", response_model=GrievanceDetailOut)
def submit_resolution(
    grievance_id: int,
    payload: ResolutionCreate,
    db: Session = Depends(get_db),
):
    g = db.query(Grievance).filter(Grievance.id == grievance_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Grievance not found.")

    record = ResolutionRecord(
        grievance_id=g.id,
        department_id=g.assigned_department_id,
        officer_name=payload.officer_name.strip(),
        action_taken=payload.action_taken.strip(),
        evidence_summary=payload.evidence_summary.strip() if payload.evidence_summary else None,
        evidence_reference=payload.evidence_reference.strip() if payload.evidence_reference else None,
        resolution_status=payload.resolution_status,
        resolved_at=datetime.now(timezone.utc),
    )
    db.add(record)

    prev = g.status
    g.status = payload.resolution_status
    db.add(
        AuditLog(
            grievance_id=g.id,
            actor_role="OFFICER",
            actor_name=record.officer_name,
            event_type="RESOLUTION_SUBMITTED" if payload.resolution_status == "RESOLVED" else "PROGRESS_UPDATED",
            previous_status=prev,
            new_status=g.status,
            summary=f"Official update: {record.action_taken[:140]}",
            details_json={
                "evidence_summary": record.evidence_summary,
                "evidence_reference": record.evidence_reference,
            },
        )
    )
    db.commit()
    db.refresh(g)
    return serialize_detail(g)


@router.post("/grievances/{grievance_id}/feedback", response_model=GrievanceDetailOut)
def submit_citizen_feedback(
    grievance_id: int,
    payload: FeedbackCreate,
    db: Session = Depends(get_db),
):
    g = db.query(Grievance).filter(Grievance.id == grievance_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Grievance not found.")

    feedback = CitizenFeedback(
        grievance_id=g.id,
        rating=payload.rating,
        is_satisfied=payload.is_satisfied,
        comment=payload.comment.strip() if payload.comment else None,
        action_requested=payload.action_requested,
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(feedback)

    prev = g.status
    event_type = "CITIZEN_FEEDBACK_RECORDED"
    summary = f"Citizen submitted feedback ({payload.rating}/5, satisfied={payload.is_satisfied})."

    if payload.action_requested == "REOPEN" or (not payload.is_satisfied and payload.action_requested == "REOPEN"):
        g.status = "REOPENED"
        g.reopen_count += 1
        event_type = "GRIEVANCE_REOPENED"
        summary = f"Citizen reopened grievance (rating {payload.rating}/5): {feedback.comment or 'Unsatisfactory resolution'}"
    elif payload.action_requested == "ESCALATE":
        g.status = "ESCALATED"
        event_type = "GRIEVANCE_ESCALATED"
        summary = f"Citizen escalated grievance (rating {payload.rating}/5): {feedback.comment or 'Escalation requested'}"
    elif payload.is_satisfied and g.status == "RESOLVED":
        g.status = "CLOSED"
        event_type = "GRIEVANCE_CLOSED"
        summary = f"Citizen confirmed satisfaction ({payload.rating}/5); grievance closed."

    db.add(
        AuditLog(
            grievance_id=g.id,
            actor_role="CITIZEN",
            actor_name=g.citizen_name,
            event_type=event_type,
            previous_status=prev,
            new_status=g.status,
            summary=summary,
            details_json={"rating": payload.rating, "action_requested": payload.action_requested},
        )
    )
    db.commit()
    db.refresh(g)
    return serialize_detail(g)
