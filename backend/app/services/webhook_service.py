"""Authenticated Webhook Emitter for n8n complaint forwarding integration.

When an administrator approves (or overrides) a department routing decision —
or manually triggers a forwarding retry — this service emits an HMAC-SHA256
signed HTTP POST event to the configured `N8N_WEBHOOK_URL`. If no URL is
configured, it records `SKIPPED_NOT_CONFIGURED` and never falsely claims
external integration succeeded.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.grievance import Grievance, RoutingDecision, WebhookDelivery
from app.services.notification_service import extract_citizen_email


def sign_payload(payload_bytes: bytes, secret: str) -> str:
    if not secret:
        return "unsigned-no-secret-configured"
    digest = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_signature(payload_bytes: bytes, signature_header: Optional[str], secret: str) -> bool:
    """Verify an incoming `X-Grievance360-Signature` HMAC-SHA256 header."""
    if not secret:
        return True
    if not signature_header:
        return False
    expected = sign_payload(payload_bytes, secret)
    return hmac.compare_digest(signature_header.strip(), expected)


def emit_routing_approved_webhook(
    db: Session,
    grievance: Grievance,
    decision: RoutingDecision,
    department_code: str,
    department_name: str,
    department_contact_email: Optional[str] = None,
    citizen_email_status: Optional[str] = None,
    event_override: Optional[str] = None,
) -> WebhookDelivery:
    settings = get_settings()
    if event_override:
        event_type = event_override
    else:
        event_type = (
            "grievance.routing.approved"
            if decision.decision_status == "APPROVED"
            else "grievance.routing.overridden"
        )

    base_url = settings.public_api_base_url.rstrip("/")
    citizen_email = extract_citizen_email(grievance.citizen_contact)

    payload: dict[str, Any] = {
        "event_type": event_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "grievance360-ai-api",
        "grievance": {
            "id": grievance.id,
            "tracking_id": grievance.tracking_id,
            "status": grievance.status,
            "citizen_name": grievance.citizen_name,
            "citizen_contact": grievance.citizen_contact,
            "citizen_email": citizen_email,
            "locality": grievance.locality,
            "ward": grievance.ward,
            "address_landmark": grievance.address_landmark,
            "latitude": grievance.latitude,
            "longitude": grievance.longitude,
            "category": (
                grievance.analysis.predicted_category
                if grievance.analysis
                else grievance.citizen_selected_category
            ),
            "detected_language": (
                grievance.analysis.detected_language
                if grievance.analysis
                else grievance.selected_language
            ),
            "original_text": grievance.original_text,
            "english_summary": grievance.english_summary,
            "priority_level": decision.priority_level,
            "priority_score": decision.priority_score,
            "classification_confidence": decision.classification_confidence,
            "sla_due_at": grievance.sla_due_at.isoformat() if grievance.sla_due_at else None,
        },
        "routing": {
            "decision_id": decision.id,
            "decision_status": decision.decision_status,
            "final_department_code": department_code,
            "final_department_name": department_name,
            "department_contact_email": department_contact_email,
            "reviewed_by": decision.reviewed_by,
            "override_reason": decision.override_reason,
            "admin_notes": decision.admin_notes,
            "reviewed_at": decision.reviewed_at.isoformat() if decision.reviewed_at else None,
        },
        "notifications": {
            "backend_email_enabled": settings.smtp_configured,
            "citizen_email_status": citizen_email_status,
            "should_n8n_send_citizen_email": bool(citizen_email and not settings.smtp_configured),
        },
        "callbacks": {
            "acknowledgement_url": f"{base_url}/integrations/n8n/acknowledge",
            "tracking_url": f"{base_url}/grievances/track/{grievance.tracking_id}",
        },
    }

    payload_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    signature = sign_payload(payload_bytes, settings.n8n_webhook_secret)

    if not settings.n8n_webhook_url:
        delivery = WebhookDelivery(
            grievance_id=grievance.id,
            event_type=event_type,
            target_url=None,
            payload_json=payload,
            signature_header=None,
            delivery_status="SKIPPED_NOT_CONFIGURED",
            http_status_code=None,
            response_excerpt="N8N_WEBHOOK_URL is not configured in environment. Event payload stored locally for readiness.",
        )
        db.add(delivery)
        db.flush()
        return delivery

    headers = {
        "Content-Type": "application/json",
        "X-Grievance360-Event": event_type,
        "X-Grievance360-Signature": signature,
    }

    try:
        with httpx.Client(timeout=settings.n8n_webhook_timeout_seconds) as client:
            resp = client.post(settings.n8n_webhook_url, content=payload_bytes, headers=headers)
        status_label = "DELIVERED" if 200 <= resp.status_code < 300 else "FAILED"
        delivery = WebhookDelivery(
            grievance_id=grievance.id,
            event_type=event_type,
            target_url=settings.n8n_webhook_url,
            payload_json=payload,
            signature_header=signature,
            delivery_status=status_label,
            http_status_code=resp.status_code,
            response_excerpt=resp.text[:500],
        )
    except Exception as exc:
        delivery = WebhookDelivery(
            grievance_id=grievance.id,
            event_type=event_type,
            target_url=settings.n8n_webhook_url,
            payload_json=payload,
            signature_header=signature,
            delivery_status="FAILED",
            http_status_code=None,
            response_excerpt=f"Webhook request error: {exc}"[:500],
        )

    db.add(delivery)
    db.flush()
    return delivery
