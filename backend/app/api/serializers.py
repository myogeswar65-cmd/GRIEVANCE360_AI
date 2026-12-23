from datetime import datetime, timezone
from typing import Any

from app.models.grievance import Grievance
from app.schemas.grievance import (
    AuditLogOut,
    ComplaintAnalysisOut,
    DepartmentOut,
    FeedbackOut,
    GrievanceDetailOut,
    GrievanceSummaryOut,
    ResolutionOut,
    RoutingDecisionOut,
    WebhookDeliveryOut,
)
from app.services.notification_service import extract_citizen_email


def is_grievance_overdue(g: Grievance) -> bool:
    if g.status in ("RESOLVED", "CLOSED") or not g.sla_due_at:
        return False
    due = g.sla_due_at
    if due.tzinfo is None:
        due = due.replace(tzinfo=timezone.utc)
    return due < datetime.now(timezone.utc)


def derive_forwarding_and_email_status(g: Grievance) -> dict[str, Any]:
    """Compute forwarding, department acknowledgement, and citizen email status from existing audit + webhook tables."""
    latest_decision = g.routing_decisions[0] if g.routing_decisions else None
    is_approved = bool(
        latest_decision and latest_decision.decision_status in ("APPROVED", "OVERRIDDEN")
    )
    latest_hook = g.webhook_deliveries[0] if g.webhook_deliveries else None
    citizen_email = extract_citizen_email(g.citizen_contact)

    ack_event = None
    email_event = None
    for entry in reversed(g.audit_logs or []):
        if ack_event is None and entry.event_type == "DEPARTMENT_ACKNOWLEDGED":
            ack_event = entry
        if email_event is None and entry.event_type in (
            "CITIZEN_EMAIL_SENT",
            "CITIZEN_EMAIL_FAILED",
            "CITIZEN_EMAIL_SKIPPED_NOT_CONFIGURED",
            "CITIZEN_EMAIL_NO_ADDRESS",
        ):
            email_event = entry
        if ack_event is not None and email_event is not None:
            break

    # Forwarding & acknowledgement state
    if ack_event is not None:
        forwarding_status = "ACKNOWLEDGED"
        acknowledgement_status = "ACKNOWLEDGED"
        ack_details = ack_event.details_json or {}
        acknowledged_at = ack_event.created_at
        acknowledged_by = ack_details.get("acknowledged_by") or ack_event.actor_name
        department_reference = ack_details.get("department_reference")
    elif not is_approved:
        forwarding_status = "NOT_APPROVED"
        acknowledgement_status = "NOT_FORWARDED"
        acknowledged_at = None
        acknowledged_by = None
        department_reference = None
    elif latest_hook and latest_hook.delivery_status == "DELIVERED":
        forwarding_status = "FORWARDED"
        acknowledgement_status = "PENDING_ACK"
        acknowledged_at = None
        acknowledged_by = None
        department_reference = None
    elif latest_hook and latest_hook.delivery_status == "FAILED":
        forwarding_status = "FORWARDING_FAILED"
        acknowledgement_status = "NOT_FORWARDED"
        acknowledged_at = None
        acknowledged_by = None
        department_reference = None
    elif latest_hook and latest_hook.delivery_status == "SKIPPED_NOT_CONFIGURED":
        forwarding_status = "SKIPPED_NOT_CONFIGURED"
        acknowledgement_status = "NOT_FORWARDED"
        acknowledged_at = None
        acknowledged_by = None
        department_reference = None
    else:
        forwarding_status = "PENDING_FORWARD"
        acknowledgement_status = "NOT_FORWARDED"
        acknowledged_at = None
        acknowledged_by = None
        department_reference = None

    # Citizen email status
    if email_event is not None:
        details = email_event.details_json or {}
        citizen_email_status = details.get("email_status") or email_event.event_type.replace("CITIZEN_EMAIL_", "")
        citizen_email_sent_at = email_event.created_at if citizen_email_status == "SENT" else None
    else:
        citizen_email_status = "NO_EMAIL" if not citizen_email else "NOT_SENT"
        citizen_email_sent_at = None

    return {
        "has_citizen_email": bool(citizen_email),
        "citizen_email": citizen_email,
        "forwarding_status": forwarding_status,
        "acknowledgement_status": acknowledgement_status,
        "acknowledged_at": acknowledged_at,
        "acknowledged_by": acknowledged_by,
        "department_reference": department_reference,
        "citizen_email_status": citizen_email_status,
        "citizen_email_sent_at": citizen_email_sent_at,
        "latest_webhook_status": latest_hook.delivery_status if latest_hook else None,
    }


def serialize_summary(g: Grievance) -> GrievanceSummaryOut:
    latest_decision = g.routing_decisions[0] if g.routing_decisions else None
    signals = (g.analysis.extracted_signals_json or {}) if g.analysis else {}
    detected_lang = g.analysis.detected_language if g.analysis else None
    spoken_lang = signals.get("spoken_language") if g.input_mode == "voice" else None
    transcription_lang = signals.get("transcription_language") if g.input_mode == "voice" else None
    needs_manual_review = bool(signals.get("needs_manual_review", False))
    manual_review_reason = signals.get("manual_review_reason")
    needs_manual_routing_review = bool(signals.get("needs_manual_routing_review", False))
    manual_routing_reason = signals.get("manual_routing_reason")
    preferred_differs = bool(
        detected_lang and g.selected_language and g.selected_language != "auto" and g.selected_language != detected_lang
    )
    fwd = derive_forwarding_and_email_status(g)
    return GrievanceSummaryOut(
        id=g.id,
        tracking_id=g.tracking_id,
        citizen_name=g.citizen_name,
        original_text=g.original_text,
        english_summary=g.english_summary,
        citizen_selected_category=g.citizen_selected_category,
        selected_language=g.selected_language,
        input_mode=g.input_mode,
        locality=g.locality,
        ward=g.ward,
        address_landmark=g.address_landmark,
        latitude=g.latitude,
        longitude=g.longitude,
        duration_hours=g.duration_hours,
        status=g.status,
        assigned_department_id=g.assigned_department_id,
        assigned_department=DepartmentOut.model_validate(g.assigned_department)
        if g.assigned_department
        else None,
        priority_level=g.priority_level,
        priority_score=g.priority_score,
        sla_due_at=g.sla_due_at,
        is_overdue=is_grievance_overdue(g),
        is_demo_seed=g.is_demo_seed,
        reopen_count=g.reopen_count,
        created_at=g.created_at,
        updated_at=g.updated_at,
        predicted_category=g.analysis.predicted_category if g.analysis else None,
        detected_language=detected_lang,
        spoken_language=spoken_lang,
        transcription_language=transcription_lang,
        needs_manual_review=needs_manual_review,
        manual_review_reason=manual_review_reason,
        needs_manual_routing_review=needs_manual_routing_review,
        manual_routing_reason=manual_routing_reason,
        preferred_language_differs=preferred_differs,
        classification_confidence=g.analysis.classification_confidence if g.analysis else None,
        latest_decision_status=latest_decision.decision_status if latest_decision else None,
        recommended_department_name=latest_decision.recommended_department.name
        if latest_decision and latest_decision.recommended_department
        else None,
        has_citizen_email=fwd["has_citizen_email"],
        forwarding_status=fwd["forwarding_status"],
        acknowledgement_status=fwd["acknowledgement_status"],
        acknowledged_at=fwd["acknowledged_at"],
        acknowledged_by=fwd["acknowledged_by"],
        department_reference=fwd["department_reference"],
        citizen_email_status=fwd["citizen_email_status"],
        citizen_email_sent_at=fwd["citizen_email_sent_at"],
        latest_webhook_status=fwd["latest_webhook_status"],
    )


def serialize_detail(g: Grievance) -> GrievanceDetailOut:
    base = serialize_summary(g).model_dump()
    fwd = derive_forwarding_and_email_status(g)
    return GrievanceDetailOut(
        **base,
        citizen_contact=g.citizen_contact,
        citizen_email=fwd["citizen_email"],
        analysis=ComplaintAnalysisOut.model_validate(g.analysis) if g.analysis else None,
        routing_decisions=[
            RoutingDecisionOut.model_validate(rd) for rd in g.routing_decisions
        ],
        resolutions=[ResolutionOut.model_validate(r) for r in g.resolutions],
        feedback_entries=[FeedbackOut.model_validate(f) for f in g.feedback_entries],
        audit_logs=[AuditLogOut.model_validate(a) for a in g.audit_logs],
        webhook_deliveries=[
            WebhookDeliveryOut.model_validate(w) for w in g.webhook_deliveries
        ],
    )
