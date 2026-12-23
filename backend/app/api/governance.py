"""Governance Performance Intelligence, n8n Forwarding/Acknowledgement, Email Notification & Power BI Exports."""

from __future__ import annotations

import csv
import hmac
import io
from collections import Counter
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.auth import verify_admin_access
from app.api.serializers import (
    derive_forwarding_and_email_status,
    is_grievance_overdue,
    serialize_detail,
)
from app.config import get_settings
from app.database import get_db
from app.models.grievance import (
    AuditLog,
    Department,
    Grievance,
    ResolutionRecord,
    RoutingDecision,
    WebhookDelivery,
)
from app.schemas.grievance import (
    CitizenNotifyRequest,
    DepartmentAcknowledgementRequest,
    GrievanceDetailOut,
    N8nAcknowledgeCallback,
)
from app.services.ai_intelligence import CATEGORY_LABELS
from app.services.notification_service import send_citizen_approval_email
from app.services.webhook_service import emit_routing_approved_webhook, verify_signature

router = APIRouter(tags=["Governance & Exports"])


def _to_csv_response(filename: str, fieldnames: list[str], rows: list[dict]) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _find_approved_decision_and_dept(db: Session, grievance: Grievance) -> tuple[RoutingDecision, Department]:
    decision = next(
        (d for d in (grievance.routing_decisions or []) if d.decision_status in ("APPROVED", "OVERRIDDEN")),
        None,
    )
    if not decision:
        raise HTTPException(
            status_code=400,
            detail="Grievance routing must be approved or overridden by an administrator before forwarding or notifying the citizen.",
        )
    dept_id = decision.final_department_id or grievance.assigned_department_id or decision.recommended_department_id
    dept = db.query(Department).filter(Department.id == dept_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Assigned department not found.")
    return decision, dept


@router.post(
    "/grievances/{grievance_id}/forward",
    response_model=GrievanceDetailOut,
    dependencies=[Depends(verify_admin_access)],
)
def forward_grievance_to_n8n(grievance_id: int, db: Session = Depends(get_db)):
    """Manually trigger or retry n8n webhook forwarding for an admin-approved grievance."""
    g = db.query(Grievance).filter(Grievance.id == grievance_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Grievance not found.")
    decision, dept = _find_approved_decision_and_dept(db, g)
    fwd = derive_forwarding_and_email_status(g)

    delivery = emit_routing_approved_webhook(
        db=db,
        grievance=g,
        decision=decision,
        department_code=dept.code,
        department_name=dept.name,
        department_contact_email=dept.contact_email,
        citizen_email_status=fwd["citizen_email_status"],
        event_override="grievance.routing.forwarded_retry",
    )
    db.add(
        AuditLog(
            grievance_id=g.id,
            actor_role="ADMIN",
            actor_name="Admin Forwarding Console",
            event_type="WEBHOOK_DISPATCH_ATTEMPTED",
            previous_status=g.status,
            new_status=g.status,
            summary=f"Manual n8n forwarding retry status: {delivery.delivery_status}.",
            details_json={
                "delivery_status": delivery.delivery_status,
                "http_status_code": delivery.http_status_code,
                "department_code": dept.code,
                "manual_retry": True,
            },
        )
    )
    db.commit()
    db.refresh(g)
    return serialize_detail(g)


@router.post(
    "/grievances/{grievance_id}/acknowledge",
    response_model=GrievanceDetailOut,
    dependencies=[Depends(verify_admin_access)],
)
def acknowledge_grievance_forwarding(
    grievance_id: int,
    payload: DepartmentAcknowledgementRequest,
    db: Session = Depends(get_db),
):
    """Record department acknowledgement for a forwarded complaint (admin manual or email confirmation)."""
    g = db.query(Grievance).filter(Grievance.id == grievance_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Grievance not found.")
    _find_approved_decision_and_dept(db, g)

    dept_ref = payload.department_reference.strip() if payload.department_reference else None
    note = payload.note.strip() if payload.note else None
    summary = f"Department acknowledgement recorded by {payload.acknowledged_by.strip()}"
    if dept_ref:
        summary += f" (Ref: {dept_ref})"
    if note:
        summary += f" — {note}"

    db.add(
        AuditLog(
            grievance_id=g.id,
            actor_role="OFFICER" if payload.source != "ADMIN_MANUAL" else "ADMIN",
            actor_name=payload.acknowledged_by.strip(),
            event_type="DEPARTMENT_ACKNOWLEDGED",
            previous_status=g.status,
            new_status=g.status,
            summary=summary,
            details_json={
                "acknowledged_by": payload.acknowledged_by.strip(),
                "department_reference": dept_ref,
                "note": note,
                "source": payload.source,
                "acknowledged_at": datetime.now(timezone.utc).isoformat(),
            },
        )
    )
    db.commit()
    db.refresh(g)
    return serialize_detail(g)


@router.post(
    "/grievances/{grievance_id}/notify-citizen",
    response_model=GrievanceDetailOut,
    dependencies=[Depends(verify_admin_access)],
)
def resend_citizen_notification(
    grievance_id: int,
    payload: CitizenNotifyRequest,
    db: Session = Depends(get_db),
):
    """Send or retry the citizen approval email notification via configured SMTP."""
    g = db.query(Grievance).filter(Grievance.id == grievance_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Grievance not found.")
    decision, dept = _find_approved_decision_and_dept(db, g)

    send_citizen_approval_email(
        db=db,
        grievance=g,
        decision=decision,
        department=dept,
        recipient_override=payload.recipient_email,
        actor_name=payload.actor_name.strip(),
    )
    db.commit()
    db.refresh(g)
    return serialize_detail(g)


@router.post("/integrations/n8n/acknowledge")
async def n8n_acknowledgement_callback(
    request: Request,
    payload: N8nAcknowledgeCallback,
    x_grievance360_signature: Optional[str] = Header(default=None),
    x_admin_token: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Callback endpoint for n8n workflows to report forwarding & department acknowledgement status.

    Security:
    - If `N8N_WEBHOOK_SECRET` is set, requires matching HMAC-SHA256 `X-Grievance360-Signature`
      OR valid `X-Admin-Token`.
    - In local hackathon dev mode with neither secret set, allows local testing.
    """
    settings = get_settings()
    raw_body = await request.body()
    secret = (settings.n8n_webhook_secret or "").strip()
    admin_token = (settings.admin_api_token or "").strip()
    admin_token_active = bool(admin_token and admin_token != "change_me_admin_token")

    if secret:
        sig_ok = verify_signature(raw_body, x_grievance360_signature, secret)
        token_ok = bool(
            admin_token_active
            and x_admin_token
            and hmac.compare_digest(x_admin_token.strip(), admin_token)
        )
        if not (sig_ok or token_ok):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid X-Grievance360-Signature header for n8n callback.",
            )

    g = None
    if payload.grievance_id:
        g = db.query(Grievance).filter(Grievance.id == payload.grievance_id).first()
    elif payload.tracking_id:
        g = db.query(Grievance).filter(Grievance.tracking_id.ilike(payload.tracking_id.strip())).first()
    else:
        raise HTTPException(status_code=400, detail="Provide either tracking_id or grievance_id.")

    if not g:
        raise HTTPException(status_code=404, detail="Referenced grievance not found.")

    if payload.status == "ACKNOWLEDGED":
        event_type = "DEPARTMENT_ACKNOWLEDGED"
        summary = f"n8n confirmed department acknowledgement by {payload.acknowledged_by.strip()}"
        if payload.department_reference:
            summary += f" (Ref: {payload.department_reference.strip()})"
        if payload.note:
            summary += f" — {payload.note.strip()}"
    elif payload.status == "FORWARDED":
        event_type = "WEBHOOK_DISPATCH_ATTEMPTED"
        summary = f"n8n confirmed complaint forwarded to department. {payload.note or ''}".strip()
    else:
        event_type = "WEBHOOK_DISPATCH_FAILED"
        summary = f"n8n reported forwarding failure: {payload.note or 'No error detail provided.'}"

    db.add(
        AuditLog(
            grievance_id=g.id,
            actor_role="SYSTEM",
            actor_name=payload.acknowledged_by.strip(),
            event_type=event_type,
            previous_status=g.status,
            new_status=g.status,
            summary=summary,
            details_json={
                "source": "N8N_CALLBACK",
                "status": payload.status,
                "acknowledged_by": payload.acknowledged_by.strip(),
                "department_reference": payload.department_reference.strip() if payload.department_reference else None,
                "note": payload.note.strip() if payload.note else None,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )
    )

    if payload.email_sent is True:
        db.add(
            AuditLog(
                grievance_id=g.id,
                actor_role="SYSTEM",
                actor_name="n8n Email Node",
                event_type="CITIZEN_EMAIL_SENT",
                previous_status=g.status,
                new_status=g.status,
                summary=f"Citizen approval email sent via n8n to {payload.email_recipient or 'citizen email'}.",
                details_json={
                    "email_status": "SENT",
                    "recipient": payload.email_recipient,
                    "mode": "n8n_email_node",
                    "attempted_at": datetime.now(timezone.utc).isoformat(),
                },
            )
        )
    elif payload.email_sent is False:
        db.add(
            AuditLog(
                grievance_id=g.id,
                actor_role="SYSTEM",
                actor_name="n8n Email Node",
                event_type="CITIZEN_EMAIL_FAILED",
                previous_status=g.status,
                new_status=g.status,
                summary=f"Citizen approval email failed in n8n: {payload.note or 'See n8n execution log.'}",
                details_json={
                    "email_status": "FAILED",
                    "recipient": payload.email_recipient,
                    "mode": "n8n_email_node",
                    "error": payload.note,
                    "attempted_at": datetime.now(timezone.utc).isoformat(),
                },
            )
        )

    db.commit()
    db.refresh(g)
    fwd = derive_forwarding_and_email_status(g)
    return {
        "ok": True,
        "tracking_id": g.tracking_id,
        "grievance_id": g.id,
        "forwarding_status": fwd["forwarding_status"],
        "acknowledgement_status": fwd["acknowledgement_status"],
        "citizen_email_status": fwd["citizen_email_status"],
    }


@router.get("/governance/metrics")
def get_governance_metrics(db: Session = Depends(get_db)):
    grievances = db.query(Grievance).all()
    decisions = db.query(RoutingDecision).all()
    departments = db.query(Department).filter(Department.is_active.is_(True)).all()
    resolutions = db.query(ResolutionRecord).all()

    total = len(grievances)
    pending_review = sum(1 for g in grievances if g.status in ("SUBMITTED", "ANALYZED", "PENDING_REVIEW"))
    in_progress = sum(1 for g in grievances if g.status in ("ASSIGNED", "IN_PROGRESS"))
    resolved = sum(1 for g in grievances if g.status in ("RESOLVED", "CLOSED"))
    reopened = sum(1 for g in grievances if g.status == "REOPENED" or g.reopen_count > 0)
    escalated = sum(1 for g in grievances if g.status == "ESCALATED")
    overdue = sum(1 for g in grievances if is_grievance_overdue(g))

    # Forwarding, acknowledgement, and email KPIs
    forwarded_count = 0
    acknowledged_count = 0
    forwarding_failed_count = 0
    emails_sent_count = 0
    for g in grievances:
        fwd = derive_forwarding_and_email_status(g)
        if fwd["forwarding_status"] in ("FORWARDED", "ACKNOWLEDGED"):
            forwarded_count += 1
        if fwd["acknowledgement_status"] == "ACKNOWLEDGED":
            acknowledged_count += 1
        if fwd["forwarding_status"] == "FORWARDING_FAILED":
            forwarding_failed_count += 1
        if fwd["citizen_email_status"] == "SENT":
            emails_sent_count += 1

    # Average resolution time (hours) from created_at -> earliest RESOLVED record
    res_by_grievance: dict[int, ResolutionRecord] = {}
    for r in resolutions:
        if r.resolution_status == "RESOLVED":
            existing = res_by_grievance.get(r.grievance_id)
            if not existing or r.resolved_at < existing.resolved_at:
                res_by_grievance[r.grievance_id] = r

    durations_hrs: list[float] = []
    for g in grievances:
        rec = res_by_grievance.get(g.id)
        if rec and g.created_at and rec.resolved_at:
            diff = (rec.resolved_at - g.created_at).total_seconds() / 3600.0
            if diff >= 0:
                durations_hrs.append(diff)
    avg_resolution_hours = round(sum(durations_hrs) / len(durations_hrs), 1) if durations_hrs else 0.0

    # Routing acceptance & override rates
    reviewed = [d for d in decisions if d.decision_status in ("APPROVED", "OVERRIDDEN")]
    approved_cnt = sum(1 for d in reviewed if d.decision_status == "APPROVED")
    overridden_cnt = sum(1 for d in reviewed if d.decision_status == "OVERRIDDEN")
    acceptance_rate = round((approved_cnt / len(reviewed)) * 100.0, 1) if reviewed else 0.0
    override_rate = round((overridden_cnt / len(reviewed)) * 100.0, 1) if reviewed else 0.0

    # Repeated unresolved issues by locality + category
    active_loc_cat: Counter[tuple[str, str]] = Counter()
    for g in grievances:
        if g.status not in ("RESOLVED", "CLOSED"):
            cat = g.analysis.predicted_category if g.analysis else (g.citizen_selected_category or "other")
            active_loc_cat[(g.locality, cat)] += 1

    repeated_unresolved = [
        {
            "locality": loc,
            "category": cat,
            "category_label": CATEGORY_LABELS.get(cat, cat),
            "active_count": cnt,
        }
        for (loc, cat), cnt in active_loc_cat.most_common()
        if cnt >= 2
    ]

    # Department distribution
    dept_stats: dict[int, dict] = {
        d.id: {
            "department_id": d.id,
            "code": d.code,
            "name": d.name,
            "total": 0,
            "active": 0,
            "resolved": 0,
            "overdue": 0,
        }
        for d in departments
    }
    unassigned_count = 0
    for g in grievances:
        if g.assigned_department_id and g.assigned_department_id in dept_stats:
            row = dept_stats[g.assigned_department_id]
            row["total"] += 1
            if g.status in ("RESOLVED", "CLOSED"):
                row["resolved"] += 1
            else:
                row["active"] += 1
            if is_grievance_overdue(g):
                row["overdue"] += 1
        else:
            unassigned_count += 1

    lang_counts = Counter(
        (g.analysis.detected_language if g.analysis else g.selected_language) for g in grievances
    )
    cat_counts = Counter(
        (g.analysis.predicted_category if g.analysis else (g.citizen_selected_category or "other"))
        for g in grievances
    )

    demo_count = sum(1 for g in grievances if g.is_demo_seed)
    live_count = total - demo_count

    return {
        "kpis": {
            "total_complaints": total,
            "pending_review": pending_review,
            "in_progress": in_progress,
            "resolved_complaints": resolved,
            "overdue_complaints": overdue,
            "reopened_complaints": reopened,
            "escalated_complaints": escalated,
            "avg_resolution_hours": avg_resolution_hours,
            "routing_acceptance_rate": acceptance_rate,
            "routing_override_rate": override_rate,
            "total_reviewed_decisions": len(reviewed),
            "repeated_unresolved_groups": len(repeated_unresolved),
            "unassigned_complaints": unassigned_count,
            "demo_seed_count": demo_count,
            "live_submission_count": live_count,
            "forwarded_complaints": forwarded_count,
            "acknowledged_complaints": acknowledged_count,
            "forwarding_failed_complaints": forwarding_failed_count,
            "citizen_emails_sent": emails_sent_count,
        },
        "department_distribution": list(dept_stats.values()),
        "category_distribution": [
            {"category": c, "label": CATEGORY_LABELS.get(c, c), "count": cnt}
            for c, cnt in cat_counts.most_common()
        ],
        "language_distribution": [
            {"language": lang, "count": cnt} for lang, cnt in lang_counts.most_common()
        ],
        "repeated_unresolved_issues": repeated_unresolved,
    }


@router.get("/integrations/status")
def get_integrations_status(db: Session = Depends(get_db)):
    settings = get_settings()
    deliveries = (
        db.query(WebhookDelivery)
        .order_by(WebhookDelivery.attempted_at.desc())
        .limit(10)
        .all()
    )
    grievances = db.query(Grievance).all()
    ack_count = 0
    fwd_count = 0
    failed_count = 0
    emails_sent = 0
    for g in grievances:
        fwd = derive_forwarding_and_email_status(g)
        if fwd["forwarding_status"] in ("FORWARDED", "ACKNOWLEDGED"):
            fwd_count += 1
        if fwd["acknowledgement_status"] == "ACKNOWLEDGED":
            ack_count += 1
        if fwd["forwarding_status"] == "FORWARDING_FAILED":
            failed_count += 1
        if fwd["citizen_email_status"] == "SENT":
            emails_sent += 1

    return {
        "database": {
            "engine": "postgresql" if settings.is_postgres else "sqlite_dev_override",
            "approved_target": "postgresql",
        },
        "n8n_webhook": {
            "configured": bool(settings.n8n_webhook_url),
            "signing_secret_configured": bool(settings.n8n_webhook_secret),
            "callback_endpoint": "/api/v1/integrations/n8n/acknowledge",
            "status_note": (
                "Webhook URL configured; approve a routing decision or use Retry Forward to verify delivery."
                if settings.n8n_webhook_url
                else "Not configured. Set N8N_WEBHOOK_URL (and optional N8N_WEBHOOK_SECRET) in backend .env to enable live forwarding."
            ),
            "counts": {
                "forwarded": fwd_count,
                "acknowledged": ack_count,
                "failed": failed_count,
            },
            "recent_deliveries": [
                {
                    "id": d.id,
                    "grievance_id": d.grievance_id,
                    "tracking_id": d.grievance.tracking_id if d.grievance else None,
                    "event_type": d.event_type,
                    "delivery_status": d.delivery_status,
                    "http_status_code": d.http_status_code,
                    "attempted_at": d.attempted_at.isoformat() if d.attempted_at else None,
                    "response_excerpt": d.response_excerpt,
                }
                for d in deliveries
            ],
        },
        "email_notifications": {
            "configured": settings.smtp_configured,
            "smtp_host": settings.smtp_host or None,
            "from_email": settings.smtp_from_email if settings.smtp_configured else None,
            "emails_sent_count": emails_sent,
            "status_note": (
                f"Live SMTP enabled via {settings.smtp_host}:{settings.smtp_port}."
                if settings.smtp_configured
                else "SMTP disabled. Set EMAIL_ENABLED=true, SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM_EMAIL in backend .env (or send via n8n Email node)."
            ),
        },
        "power_bi_read_apis": {
            "status": "ready_for_connection",
            "note": "Live read-only CSV & JSON REST endpoints backed by current database records. Connect Power BI Desktop via Get Data → Web.",
            "endpoints": [
                "/api/v1/export/grievances",
                "/api/v1/export/resolutions",
                "/api/v1/export/summary",
            ],
            "csv_endpoints": [
                "/api/v1/export/grievances.csv",
                "/api/v1/export/resolutions.csv",
                "/api/v1/export/forwarding.csv",
            ],
        },
    }


def _flat_grievance_rows(db: Session) -> list[dict]:
    rows = db.query(Grievance).order_by(Grievance.created_at.desc()).all()
    out: list[dict] = []
    for g in rows:
        fwd = derive_forwarding_and_email_status(g)
        out.append(
            {
                "tracking_id": g.tracking_id,
                "locality": g.locality,
                "ward": g.ward or "",
                "latitude": g.latitude,
                "longitude": g.longitude,
                "status": g.status,
                "priority_level": g.priority_level,
                "priority_score": g.priority_score,
                "predicted_category": g.analysis.predicted_category if g.analysis else (g.citizen_selected_category or ""),
                "classification_confidence": g.analysis.classification_confidence if g.analysis else None,
                "detected_language": g.analysis.detected_language if g.analysis else g.selected_language,
                "input_mode": g.input_mode,
                "department_code": g.assigned_department.code if g.assigned_department else "",
                "assigned_department": g.assigned_department.name if g.assigned_department else "",
                "forwarding_status": fwd["forwarding_status"],
                "acknowledgement_status": fwd["acknowledgement_status"],
                "acknowledged_by": fwd["acknowledged_by"] or "",
                "acknowledged_at": fwd["acknowledged_at"].isoformat() if fwd["acknowledged_at"] else "",
                "department_reference": fwd["department_reference"] or "",
                "citizen_email_status": fwd["citizen_email_status"],
                "is_overdue": is_grievance_overdue(g),
                "reopen_count": g.reopen_count,
                "is_demo_seed": g.is_demo_seed,
                "created_at": g.created_at.isoformat() if g.created_at else "",
                "sla_due_at": g.sla_due_at.isoformat() if g.sla_due_at else "",
            }
        )
    return out


def _flat_resolution_rows(db: Session) -> list[dict]:
    rows = db.query(ResolutionRecord).order_by(ResolutionRecord.resolved_at.desc()).all()
    return [
        {
            "resolution_id": r.id,
            "tracking_id": r.grievance.tracking_id if r.grievance else "",
            "department": r.department.name if r.department else "",
            "officer_name": r.officer_name,
            "resolution_status": r.resolution_status,
            "has_evidence": bool(r.evidence_reference or r.evidence_summary),
            "resolved_at": r.resolved_at.isoformat() if r.resolved_at else "",
        }
        for r in rows
    ]


@router.get("/export/grievances")
def export_grievances_for_bi(db: Session = Depends(get_db)):
    """Flat, Power BI-ready read-only JSON dataset of grievances including forwarding/ack/email status."""
    records = _flat_grievance_rows(db)
    return {
        "schema_version": "1.1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "records": records,
    }


@router.get("/export/grievances.csv")
def export_grievances_csv(db: Session = Depends(get_db)):
    """Flat CSV dataset ready for 1-click Power BI Desktop Web/CSV import."""
    records = _flat_grievance_rows(db)
    fields = [
        "tracking_id",
        "locality",
        "ward",
        "latitude",
        "longitude",
        "status",
        "priority_level",
        "priority_score",
        "predicted_category",
        "classification_confidence",
        "detected_language",
        "input_mode",
        "department_code",
        "assigned_department",
        "forwarding_status",
        "acknowledgement_status",
        "acknowledged_by",
        "acknowledged_at",
        "department_reference",
        "citizen_email_status",
        "is_overdue",
        "reopen_count",
        "is_demo_seed",
        "created_at",
        "sla_due_at",
    ]
    return _to_csv_response("grievance360_grievances.csv", fields, records)


@router.get("/export/resolutions")
def export_resolutions_for_bi(db: Session = Depends(get_db)):
    """Flat, Power BI-ready read-only JSON dataset of resolutions."""
    records = _flat_resolution_rows(db)
    return {
        "schema_version": "1.1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "records": records,
    }


@router.get("/export/resolutions.csv")
def export_resolutions_csv(db: Session = Depends(get_db)):
    """Flat CSV dataset of official resolutions for Power BI Desktop."""
    records = _flat_resolution_rows(db)
    fields = [
        "resolution_id",
        "tracking_id",
        "department",
        "officer_name",
        "resolution_status",
        "has_evidence",
        "resolved_at",
    ]
    return _to_csv_response("grievance360_resolutions.csv", fields, records)


@router.get("/export/forwarding.csv")
def export_forwarding_csv(db: Session = Depends(get_db)):
    """Flat CSV dataset of n8n forwarding attempts, department acknowledgements, and citizen email statuses."""
    grievances = db.query(Grievance).order_by(Grievance.created_at.desc()).all()
    rows: list[dict] = []
    for g in grievances:
        fwd = derive_forwarding_and_email_status(g)
        latest_hook = g.webhook_deliveries[0] if g.webhook_deliveries else None
        rows.append(
            {
                "tracking_id": g.tracking_id,
                "status": g.status,
                "department_code": g.assigned_department.code if g.assigned_department else "",
                "assigned_department": g.assigned_department.name if g.assigned_department else "",
                "forwarding_status": fwd["forwarding_status"],
                "acknowledgement_status": fwd["acknowledgement_status"],
                "acknowledged_by": fwd["acknowledged_by"] or "",
                "acknowledged_at": fwd["acknowledged_at"].isoformat() if fwd["acknowledged_at"] else "",
                "department_reference": fwd["department_reference"] or "",
                "citizen_email_status": fwd["citizen_email_status"],
                "latest_webhook_status": latest_hook.delivery_status if latest_hook else "",
                "latest_webhook_http_code": latest_hook.http_status_code if latest_hook and latest_hook.http_status_code else "",
                "latest_webhook_at": latest_hook.attempted_at.isoformat() if latest_hook and latest_hook.attempted_at else "",
                "webhook_attempt_count": len(g.webhook_deliveries or []),
            }
        )
    fields = [
        "tracking_id",
        "status",
        "department_code",
        "assigned_department",
        "forwarding_status",
        "acknowledgement_status",
        "acknowledged_by",
        "acknowledged_at",
        "department_reference",
        "citizen_email_status",
        "latest_webhook_status",
        "latest_webhook_http_code",
        "latest_webhook_at",
        "webhook_attempt_count",
    ]
    return _to_csv_response("grievance360_forwarding.csv", fields, rows)


@router.get("/export/summary")
def export_summary_for_bi(db: Session = Depends(get_db)):
    return get_governance_metrics(db)
