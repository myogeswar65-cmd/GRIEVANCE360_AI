"""Citizen email notification service using Python standard library SMTP.

Zero extra dependencies. Sends an approval/forwarding confirmation email ONLY
when `EMAIL_ENABLED=true` and `SMTP_HOST` is configured. In all other cases it
logs an honest `AuditLog` entry (`SKIPPED_NOT_CONFIGURED` or `NO_EMAIL`) so
administrators never mistake a skipped notification for a delivered email.
"""

from __future__ import annotations

import html
import re
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.grievance import AuditLog, Department, Grievance, RoutingDecision

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


def extract_citizen_email(citizen_contact: Optional[str]) -> Optional[str]:
    """Extract a valid email address from `grievance.citizen_contact`, if present."""
    if not citizen_contact:
        return None
    match = _EMAIL_RE.search(citizen_contact.strip())
    return match.group(0).lower() if match else None


def build_approval_email_content(
    grievance: Grievance,
    decision: RoutingDecision,
    department: Department,
    recipient_email: str,
) -> tuple[str, str, str]:
    """Return `(subject, text_body, html_body)` for an admin-approved routing email."""
    action_word = "approved" if decision.decision_status == "APPROVED" else "assigned (admin reviewed)"
    sla_text = (
        grievance.sla_due_at.strftime("%Y-%m-%d %H:%M UTC")
        if grievance.sla_due_at
        else f"Within {department.sla_hours_default} hours"
    )
    summary_text = (grievance.english_summary or grievance.original_text)[:280]
    subject = f"[GRIEVANCE360] {grievance.tracking_id} forwarded to {department.name}"

    text_body = (
        f"Hello {grievance.citizen_name},\n\n"
        f"Your grievance ({grievance.tracking_id}) has been {action_word} by an administrator "
        f"and queued for forwarding to the responsible department.\n\n"
        f"Tracking ID: {grievance.tracking_id}\n"
        f"Department: {department.name} ({department.code})\n"
        f"Department Contact: {department.contact_email or 'N/A'}\n"
        f"Priority: {decision.priority_level} (Score: {round(decision.priority_score)}/100)\n"
        f"Target SLA: {sla_text}\n"
        f"Locality: {grievance.locality}{f' ({grievance.ward})' if grievance.ward else ''}\n"
        f"Reviewed By: {decision.reviewed_by or 'Municipal Administrator'}\n"
        f"Summary: {summary_text}\n\n"
        f"Next Steps:\n"
        f"- The assigned department will acknowledge and act on your complaint.\n"
        f"- You can track progress anytime using Tracking ID {grievance.tracking_id} in the GRIEVANCE360 AI Citizen Portal.\n\n"
        f"Regards,\nGRIEVANCE360 AI Civic Desk\n"
    )

    escaped_name = html.escape(grievance.citizen_name)
    escaped_dept = html.escape(department.name)
    escaped_summary = html.escape(summary_text)
    escaped_locality = html.escape(f"{grievance.locality}{f' ({grievance.ward})' if grievance.ward else ''}")
    escaped_reviewer = html.escape(decision.reviewed_by or "Municipal Administrator")
    escaped_contact = html.escape(department.contact_email or "N/A")

    html_body = f"""<!doctype html>
<html>
  <body style="font-family: Arial, sans-serif; color: #142B4A; line-height: 1.5; background: #F7F3E9; padding: 20px;">
    <div style="max-width: 600px; margin: 0 auto; background: #FFFFFF; border: 1px solid #D4CEC0; border-radius: 10px; overflow: hidden;">
      <div style="background: #142B4A; color: #FFFFFF; padding: 16px 22px;">
        <h2 style="margin: 0; font-size: 18px;">GRIEVANCE360 AI — Complaint Approved &amp; Routed</h2>
        <p style="margin: 4px 0 0; font-size: 13px; color: #C7D9EB;">Tracking ID: <strong>{html.escape(grievance.tracking_id)}</strong></p>
      </div>
      <div style="padding: 20px 22px; font-size: 14px;">
        <p>Hello <strong>{escaped_name}</strong>,</p>
        <p>Your grievance has been <strong>{html.escape(action_word)}</strong> by an administrator and forwarded to the responsible department.</p>
        <table style="width: 100%; border-collapse: collapse; margin: 14px 0; font-size: 13px;">
          <tr><td style="padding: 6px 8px; background: #EAF1F8; font-weight: bold; width: 38%;">Department</td><td style="padding: 6px 8px; border: 1px solid #E2E8F0;">{escaped_dept} ({html.escape(department.code)})</td></tr>
          <tr><td style="padding: 6px 8px; background: #EAF1F8; font-weight: bold;">Department Email</td><td style="padding: 6px 8px; border: 1px solid #E2E8F0;">{escaped_contact}</td></tr>
          <tr><td style="padding: 6px 8px; background: #EAF1F8; font-weight: bold;">Priority</td><td style="padding: 6px 8px; border: 1px solid #E2E8F0;">{html.escape(decision.priority_level)} ({round(decision.priority_score)}/100)</td></tr>
          <tr><td style="padding: 6px 8px; background: #EAF1F8; font-weight: bold;">Target SLA</td><td style="padding: 6px 8px; border: 1px solid #E2E8F0;">{html.escape(sla_text)}</td></tr>
          <tr><td style="padding: 6px 8px; background: #EAF1F8; font-weight: bold;">Locality</td><td style="padding: 6px 8px; border: 1px solid #E2E8F0;">{escaped_locality}</td></tr>
          <tr><td style="padding: 6px 8px; background: #EAF1F8; font-weight: bold;">Reviewed By</td><td style="padding: 6px 8px; border: 1px solid #E2E8F0;">{escaped_reviewer}</td></tr>
        </table>
        <p style="background: #FAF7EF; border-left: 3px solid #3976B9; padding: 10px 12px; font-size: 13px;"><strong>Summary:</strong> {escaped_summary}</p>
        <p style="font-size: 13px; color: #475569;">Track live status updates anytime in the GRIEVANCE360 AI Citizen Portal using <strong>{html.escape(grievance.tracking_id)}</strong>.</p>
      </div>
    </div>
  </body>
</html>"""
    return subject, text_body, html_body


def send_citizen_approval_email(
    db: Session,
    grievance: Grievance,
    decision: RoutingDecision,
    department: Department,
    recipient_override: Optional[str] = None,
    actor_name: str = "Notification Service",
) -> dict[str, Any]:
    """Attempt to notify the citizen via SMTP email and record outcome in AuditLog."""
    settings = get_settings()
    recipient = extract_citizen_email(recipient_override or grievance.citizen_contact)
    attempted_at = datetime.now(timezone.utc).isoformat()

    if not recipient:
        result = {
            "email_status": "NO_EMAIL",
            "recipient": None,
            "mode": "no_email_address",
            "subject": None,
            "error": None,
            "attempted_at": attempted_at,
        }
        db.add(
            AuditLog(
                grievance_id=grievance.id,
                actor_role="SYSTEM",
                actor_name=actor_name,
                event_type="CITIZEN_EMAIL_NO_ADDRESS",
                previous_status=grievance.status,
                new_status=grievance.status,
                summary="Citizen email notification skipped: no email address provided in citizen_contact.",
                details_json=result,
            )
        )
        db.flush()
        return result

    subject, text_body, html_body = build_approval_email_content(
        grievance, decision, department, recipient
    )

    if not settings.smtp_configured:
        result = {
            "email_status": "SKIPPED_NOT_CONFIGURED",
            "recipient": recipient,
            "mode": "skipped_not_configured",
            "subject": subject,
            "error": "Set EMAIL_ENABLED=true and SMTP_HOST in backend .env to enable live SMTP delivery.",
            "attempted_at": attempted_at,
        }
        db.add(
            AuditLog(
                grievance_id=grievance.id,
                actor_role="SYSTEM",
                actor_name=actor_name,
                event_type="CITIZEN_EMAIL_SKIPPED_NOT_CONFIGURED",
                previous_status=grievance.status,
                new_status=grievance.status,
                summary=f"Citizen approval email prepared for {recipient} (SMTP not configured; set EMAIL_ENABLED=true and SMTP_HOST).",
                details_json=result,
            )
        )
        db.flush()
        return result

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{settings.smtp_from_name} <{settings.smtp_from_email}>"
    msg["To"] = recipient
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    try:
        if settings.smtp_port == 465 and not settings.smtp_use_tls:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds) as server:
                if settings.smtp_username:
                    server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds) as server:
                server.ehlo()
                if settings.smtp_use_tls:
                    server.starttls()
                    server.ehlo()
                if settings.smtp_username:
                    server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(msg)

        result = {
            "email_status": "SENT",
            "recipient": recipient,
            "mode": "smtp_live",
            "subject": subject,
            "error": None,
            "attempted_at": attempted_at,
        }
        event_type = "CITIZEN_EMAIL_SENT"
        summary = f"Citizen approval notification email sent to {recipient} via SMTP."
    except Exception as exc:
        err_msg = str(exc)[:300]
        result = {
            "email_status": "FAILED",
            "recipient": recipient,
            "mode": "smtp_live",
            "subject": subject,
            "error": err_msg,
            "attempted_at": attempted_at,
        }
        event_type = "CITIZEN_EMAIL_FAILED"
        summary = f"Citizen approval email failed for {recipient}: {err_msg}"

    db.add(
        AuditLog(
            grievance_id=grievance.id,
            actor_role="SYSTEM",
            actor_name=actor_name,
            event_type=event_type,
            previous_status=grievance.status,
            new_status=grievance.status,
            summary=summary,
            details_json=result,
        )
    )
    db.flush()
    return result
