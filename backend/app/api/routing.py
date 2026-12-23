from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import verify_admin_access
from app.api.serializers import serialize_detail
from app.database import get_db
from app.models.grievance import (
    AuditLog,
    Department,
    Grievance,
    PriorityRule,
    RoutingDecision,
)
from app.schemas.grievance import (
    GrievanceDetailOut,
    PriorityRuleOut,
    PriorityRuleUpdate,
    RoutingApprovalRequest,
    RoutingDecisionOut,
)
from app.services.notification_service import send_citizen_approval_email
from app.services.routing_engine import compute_priority, compute_sla_due_at
from app.services.webhook_service import emit_routing_approved_webhook

router = APIRouter(prefix="/routing", tags=["Smart Routing"])


@router.get("/decisions", response_model=list[RoutingDecisionOut])
def list_routing_decisions(status_filter: str | None = None, db: Session = Depends(get_db)):
    q = db.query(RoutingDecision).order_by(RoutingDecision.created_at.desc())
    if status_filter:
        q = q.filter(RoutingDecision.decision_status == status_filter)
    return q.all()


@router.get("/rules", response_model=list[PriorityRuleOut])
def list_priority_rules(db: Session = Depends(get_db)):
    return db.query(PriorityRule).order_by(PriorityRule.id.asc()).all()


@router.patch("/rules/{rule_id}", response_model=PriorityRuleOut, dependencies=[Depends(verify_admin_access)])
def update_priority_rule(
    rule_id: int,
    payload: PriorityRuleUpdate,
    db: Session = Depends(get_db),
):
    rule = db.query(PriorityRule).filter(PriorityRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Priority rule not found.")
    rule.max_weight = payload.max_weight
    if payload.is_active is not None:
        rule.is_active = payload.is_active
    if payload.description is not None:
        rule.description = payload.description.strip()
    db.commit()

    # Recalculate priority scores for pending grievances so admin sees live rule impact
    pending_decisions = (
        db.query(RoutingDecision)
        .filter(RoutingDecision.decision_status == "PENDING_APPROVAL")
        .all()
    )
    for dec in pending_decisions:
        g = dec.grievance
        if g and g.analysis:
            level, score, breakdown = compute_priority(
                db, g.analysis.predicted_category, g.analysis.extracted_signals_json or {}
            )
            dec.priority_level = level
            dec.priority_score = score
            dec.priority_breakdown_json = breakdown
            g.priority_level = level
            g.priority_score = score
            g.sla_due_at = compute_sla_due_at(level, g.created_at)
    db.commit()
    db.refresh(rule)
    return rule


@router.post("/decisions/{decision_id}/review", response_model=GrievanceDetailOut, dependencies=[Depends(verify_admin_access)])
def review_routing_decision(
    decision_id: int,
    payload: RoutingApprovalRequest,
    db: Session = Depends(get_db),
):
    """Authorized administrator approves or overrides a department routing recommendation."""
    decision = db.query(RoutingDecision).filter(RoutingDecision.id == decision_id).first()
    if not decision:
        raise HTTPException(status_code=404, detail="Routing decision not found.")

    grievance = decision.grievance
    if not grievance:
        raise HTTPException(status_code=404, detail="Associated grievance not found.")

    if payload.action == "OVERRIDE":
        if not payload.final_department_id:
            raise HTTPException(
                status_code=400,
                detail="final_department_id is required when overriding a recommendation.",
            )
        if not payload.override_reason or len(payload.override_reason.strip()) < 5:
            raise HTTPException(
                status_code=400,
                detail="A clear override_reason (min 5 characters) is required for audit accountability.",
            )
        final_dept = (
            db.query(Department)
            .filter(Department.id == payload.final_department_id, Department.is_active.is_(True))
            .first()
        )
        if not final_dept:
            raise HTTPException(status_code=404, detail="Target override department not found.")
        decision.decision_status = "OVERRIDDEN"
        decision.override_reason = payload.override_reason.strip()
    else:
        final_dept = (
            db.query(Department)
            .filter(Department.id == decision.recommended_department_id)
            .first()
        )
        if not final_dept:
            raise HTTPException(status_code=404, detail="Recommended department not found.")
        decision.decision_status = "APPROVED"
        decision.override_reason = None

    prev_status = grievance.status
    decision.final_department_id = final_dept.id
    decision.admin_notes = payload.admin_notes.strip() if payload.admin_notes else None
    decision.reviewed_by = payload.reviewed_by.strip()
    decision.reviewed_at = datetime.now(timezone.utc)

    grievance.assigned_department_id = final_dept.id
    grievance.status = "ASSIGNED"
    grievance.sla_due_at = compute_sla_due_at(decision.priority_level, grievance.created_at)

    audit_summary = (
        f"Administrator '{decision.reviewed_by}' {decision.decision_status.lower()} routing "
        f"to '{final_dept.name}'."
    )
    if decision.override_reason:
        audit_summary += f" Override reason: {decision.override_reason}"

    db.add(
        AuditLog(
            grievance_id=grievance.id,
            actor_role="ADMIN",
            actor_name=decision.reviewed_by,
            event_type=f"ROUTING_{decision.decision_status}",
            previous_status=prev_status,
            new_status="ASSIGNED",
            summary=audit_summary,
            details_json={
                "recommended_department_id": decision.recommended_department_id,
                "final_department_id": final_dept.id,
                "final_department_name": final_dept.name,
                "override_reason": decision.override_reason,
                "priority_level": decision.priority_level,
                "priority_score": decision.priority_score,
                "classification_confidence": decision.classification_confidence,
            },
        )
    )

    # Notify citizen by email when SMTP is configured (logs honest status otherwise)
    email_result = send_citizen_approval_email(
        db=db,
        grievance=grievance,
        decision=decision,
        department=final_dept,
        actor_name=decision.reviewed_by,
    )

    # Emit authenticated webhook event for n8n complaint forwarding
    delivery = emit_routing_approved_webhook(
        db=db,
        grievance=grievance,
        decision=decision,
        department_code=final_dept.code,
        department_name=final_dept.name,
        department_contact_email=final_dept.contact_email,
        citizen_email_status=email_result["email_status"],
    )
    db.add(
        AuditLog(
            grievance_id=grievance.id,
            actor_role="SYSTEM",
            actor_name="Webhook Dispatcher",
            event_type="WEBHOOK_DISPATCH_ATTEMPTED",
            previous_status="ASSIGNED",
            new_status="ASSIGNED",
            summary=f"External n8n webhook status: {delivery.delivery_status}.",
            details_json={
                "delivery_status": delivery.delivery_status,
                "http_status_code": delivery.http_status_code,
                "department_contact_email": final_dept.contact_email,
                "citizen_email_status": email_result["email_status"],
            },
        )
    )

    db.commit()
    db.refresh(grievance)
    return serialize_detail(grievance)
