"""Explainable Smart Routing Intelligence Engine.

Responsibilities:
- Recommend primary government department + alternative departments with reasons.
- Compute Priority separately from AI Classification Confidence using
  configurable database rules (safety, duration, recurrence).
- Support authorized administrator approval or override.
- Emit authenticated webhook event (if configured) on routing approval.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.grievance import (
    ComplaintAnalysis,
    Department,
    Grievance,
    PriorityRule,
    RoutingDecision,
)
from app.services.ai_intelligence import CATEGORY_LABELS

# Secondary cross-department mapping for explainable alternatives
ALTERNATIVE_DEPT_MAP: dict[str, list[tuple[str, str]]] = {
    "water_supply": [
        ("PUBLIC_HEALTH", "Relevant if drinking water is contaminated or causes health risk."),
        ("DRAINAGE", "Relevant if pipeline leaks are causing stagnant water or mixing with sewage."),
    ],
    "roads": [
        ("DRAINAGE", "Relevant if waterlogging or broken drains caused road damage."),
        ("STREET_LIGHTING", "Relevant if damaged stretches also pose night visibility hazards."),
    ],
    "electricity": [
        ("STREET_LIGHTING", "Relevant if the outage affects public road lighting fixtures."),
        ("ROADS", "Relevant if fallen poles or excavation obstruct traffic."),
    ],
    "sanitation": [
        ("PUBLIC_HEALTH", "Relevant if accumulated waste creates disease or vector-breeding risks."),
        ("DRAINAGE", "Relevant if dumped waste is blocking open storm-water drains."),
    ],
    "drainage": [
        ("WATER_SUPPLY", "Relevant if sewage overflow risks contaminating nearby water pipelines."),
        ("PUBLIC_HEALTH", "Relevant if stagnant sewage poses sanitation and disease hazards."),
        ("ROADS", "Relevant if open manholes or flooding affect road safety."),
    ],
    "public_health": [
        ("SANITATION", "Relevant when mosquito breeding or fever spikes correlate with garbage accumulation."),
        ("WATER_SUPPLY", "Relevant if waterborne illness is suspected."),
    ],
    "street_lighting": [
        ("ELECTRICITY", "Relevant if outage stems from feeder or transformer power failure."),
        ("ROADS", "Relevant for night-time road safety prioritization."),
    ],
    "railways": [
        ("PUBLIC_SAFETY", "Relevant if rail track/station safety requires Railway Protection Force or police."),
        ("PUBLIC_TRANSPORT", "Relevant for last-mile transit connectivity to the station."),
    ],
    "public_transport": [
        ("TRAFFIC_POLICE", "Relevant if congestion or signal delays impact bus schedules."),
        ("RAILWAYS", "Relevant for integrated metro/rail feeder transfers."),
    ],
    "traffic_safety": [
        ("ROADS", "Relevant if damaged road geometry or missing signage contributes to hazards."),
        ("STREET_LIGHTING", "Relevant if poor night lighting increases junction accident risk."),
    ],
    "government_services": [
        ("GENERAL_ADMIN", "Escalation path if inter-departmental clearance is stalled."),
    ],
    "public_infrastructure": [
        ("PUBLIC_SAFETY", "Immediate cordoning/evacuation if structural collapse risk exists."),
        ("ROADS", "Relevant for bridge/flyover deck resurfacing and traffic diversions."),
    ],
    "environmental": [
        ("PUBLIC_HEALTH", "Relevant if emissions or water pollution cause acute health symptoms."),
        ("SANITATION", "Relevant when illegal waste burning drives air pollution."),
    ],
    "public_safety": [
        ("PUBLIC_INFRASTRUCTURE", "Relevant if an unsafe civic structure requires structural repair."),
        ("STREET_LIGHTING", "Relevant if dark stretches contribute to safety incidents."),
    ],
    "parks_public_spaces": [
        ("SANITATION", "Relevant if park upkeep involves uncollected garbage."),
        ("STREET_LIGHTING", "Relevant for broken park walkway lights."),
    ],
    "other": [
        ("GENERAL_ADMIN", "Routed to Manual Triage Cell — no unrelated authority auto-assigned."),
    ],
}

# Baseline safety weights by category when specific hazard keywords aren't present
CATEGORY_BASE_SAFETY: dict[str, float] = {
    "public_safety": 0.80,
    "electricity": 0.65,
    "traffic_safety": 0.65,
    "drainage": 0.60,
    "public_health": 0.65,
    "railways": 0.60,
    "public_infrastructure": 0.60,
    "environmental": 0.55,
    "water_supply": 0.55,
    "roads": 0.50,
    "street_lighting": 0.45,
    "public_transport": 0.45,
    "sanitation": 0.40,
    "parks_public_spaces": 0.30,
    "government_services": 0.25,
    "other": 0.25,
}


def compute_priority(
    db: Session,
    predicted_category: str,
    signals: dict[str, Any],
) -> tuple[str, float, dict[str, Any]]:
    rules = db.query(PriorityRule).filter(PriorityRule.is_active.is_(True)).all()
    weights = {"safety": 40, "duration": 30, "recurrence": 30}
    for rule in rules:
        if rule.dimension in weights:
            weights[rule.dimension] = rule.max_weight

    total_possible = max(sum(weights.values()), 1)

    # 1. Safety dimension
    safety_flags: list[str] = signals.get("safety_flags", [])
    base_safety = CATEGORY_BASE_SAFETY.get(predicted_category, 0.3)
    flag_boost = min(0.45, len(safety_flags) * 0.22)
    safety_ratio = min(1.0, base_safety + flag_boost)
    safety_score = round(safety_ratio * weights["safety"], 1)
    if safety_flags:
        safety_reason = (
            f"Safety indicators detected ({', '.join(safety_flags[:3])}) combined with "
            f"{CATEGORY_LABELS.get(predicted_category, predicted_category)} essential-service impact."
        )
    else:
        safety_reason = (
            f"Baseline safety risk assigned for {CATEGORY_LABELS.get(predicted_category, predicted_category)} "
            f"(no acute hazard keywords detected)."
        )

    # 2. Duration dimension
    duration_hours = signals.get("duration_hours")
    if duration_hours is None:
        duration_ratio = 0.25
        duration_reason = "No explicit outage duration reported; conservative baseline applied."
    elif duration_hours >= 120:
        duration_ratio = 1.0
        duration_reason = f"Extended duration (~{duration_hours // 24} days / {duration_hours} hrs)."
    elif duration_hours >= 72:
        duration_ratio = 0.85
        duration_reason = f"Multi-day disruption (~{duration_hours // 24} days / {duration_hours} hrs)."
    elif duration_hours >= 24:
        duration_ratio = 0.60
        duration_reason = f"Disruption lasting ~{duration_hours} hours (>= 1 day)."
    else:
        duration_ratio = 0.35
        duration_reason = f"Recent issue reported (~{duration_hours} hours)."
    duration_score = round(duration_ratio * weights["duration"], 1)

    # 3. Recurrence / cluster signal dimension
    similar_count = int(signals.get("similar_count", 0))
    nearby_count = int(signals.get("nearby_similar_count", 0))
    recurrence_ratio = min(1.0, nearby_count * 0.32 + max(0, similar_count - nearby_count) * 0.14)
    if nearby_count == 0 and similar_count == 0:
        recurrence_ratio = 0.1
        recurrence_reason = "No similar active complaints found in this locality yet."
    else:
        recurrence_reason = (
            f"{similar_count} related complaint(s) detected ({nearby_count} geographically close "
            f"within cluster radius). Treated as a recurrence signal, not confirmed failure."
        )
    recurrence_score = round(recurrence_ratio * weights["recurrence"], 1)

    raw_total = safety_score + duration_score + recurrence_score
    normalized_score = round(min(100.0, (raw_total / total_possible) * 100.0), 1)

    if normalized_score >= 78:
        level = "CRITICAL"
    elif normalized_score >= 58:
        level = "HIGH"
    elif normalized_score >= 35:
        level = "MEDIUM"
    else:
        level = "LOW"

    breakdown = {
        "formula_note": "Priority score is rule-based (safety + duration + recurrence) and kept separate from AI classification confidence.",
        "total_possible_weight": total_possible,
        "safety": {
            "score": safety_score,
            "max_weight": weights["safety"],
            "reason": safety_reason,
            "flags": safety_flags,
        },
        "duration": {
            "score": duration_score,
            "max_weight": weights["duration"],
            "reason": duration_reason,
            "duration_hours": duration_hours,
        },
        "recurrence": {
            "score": recurrence_score,
            "max_weight": weights["recurrence"],
            "reason": recurrence_reason,
            "similar_count": similar_count,
            "nearby_similar_count": nearby_count,
        },
    }
    return level, normalized_score, breakdown


def compute_sla_due_at(priority_level: str, created_at: datetime | None = None) -> datetime:
    settings = get_settings()
    base = created_at or datetime.now(timezone.utc)
    hours_map = {
        "CRITICAL": settings.overdue_hours_critical,
        "HIGH": settings.overdue_hours_high,
        "MEDIUM": settings.overdue_hours_medium,
        "LOW": settings.overdue_hours_low,
    }
    return base + timedelta(hours=hours_map.get(priority_level, 72))


def create_routing_recommendation(
    db: Session,
    grievance: Grievance,
    analysis: ComplaintAnalysis,
) -> RoutingDecision:
    """Create or refresh a pending routing recommendation requiring human admin approval."""
    predicted_cat = analysis.predicted_category
    dept_by_cat = {
        d.primary_category: d
        for d in db.query(Department).filter(Department.is_active.is_(True)).all()
    }
    dept_by_code = {
        d.code: d
        for d in db.query(Department).filter(Department.is_active.is_(True)).all()
    }

    sig = analysis.extracted_signals_json or {}
    if sig.get("needs_manual_review"):
        primary_dept = dept_by_code.get("GENERAL_ADMIN") or dept_by_cat.get("other")
    else:
        primary_dept = dept_by_cat.get(predicted_cat) or dept_by_code.get("GENERAL_ADMIN")
    if primary_dept is None:
        raise ValueError("No active departments found in database. Seed departments first.")

    priority_level, priority_score, priority_breakdown = compute_priority(
        db, predicted_cat, analysis.extracted_signals_json or {}
    )

    alternatives: list[dict[str, Any]] = []
    for code, reason in ALTERNATIVE_DEPT_MAP.get(predicted_cat, []):
        alt_dept = dept_by_code.get(code)
        if alt_dept and alt_dept.id != primary_dept.id:
            alternatives.append(
                {
                    "department_id": alt_dept.id,
                    "code": alt_dept.code,
                    "name": alt_dept.name,
                    "reason": reason,
                }
            )

    cat_label = CATEGORY_LABELS.get(predicted_cat, predicted_cat)
    reasons = [
        f"Complaint classified as '{cat_label}' (AI confidence: {int(analysis.classification_confidence * 100)}%, separate from priority).",
        f"'{primary_dept.name}' is the designated nodal department for {cat_label} grievances (default SLA: {primary_dept.sla_hours_default}h).",
    ]
    if analysis.extracted_signals_json.get("needs_manual_routing_review"):
        reasons.append(
            f"MANUAL ROUTING REVIEW ADVISED: {analysis.extracted_signals_json.get('manual_routing_reason') or 'Multiple authorities may apply.'}"
        )
    if analysis.extracted_signals_json.get("needs_manual_review"):
        reasons.append(
            "MANUAL TRIAGE REQUIRED: Evidence insufficient to auto-assign an unrelated authority; routed to General Municipal Grievance Cell."
        )
    if analysis.extracted_signals_json.get("matched_terms"):
        terms = ", ".join(analysis.extracted_signals_json["matched_terms"][:4])
        reasons.append(f"Key complaint signals matched: {terms}.")
    if priority_breakdown["duration"]["duration_hours"]:
        reasons.append(priority_breakdown["duration"]["reason"])
    if priority_breakdown["recurrence"]["similar_count"] > 0:
        reasons.append(priority_breakdown["recurrence"]["reason"])

    grievance.priority_level = priority_level
    grievance.priority_score = priority_score
    grievance.sla_due_at = compute_sla_due_at(priority_level, grievance.created_at)
    grievance.status = "PENDING_REVIEW"

    # Supersede older pending recommendations if re-analyzed
    pending_existing = (
        db.query(RoutingDecision)
        .filter(
            RoutingDecision.grievance_id == grievance.id,
            RoutingDecision.decision_status == "PENDING_APPROVAL",
        )
        .first()
    )
    if pending_existing:
        pending_existing.recommended_department_id = primary_dept.id
        pending_existing.alternative_departments_json = alternatives
        pending_existing.recommendation_reasons_json = reasons
        pending_existing.priority_level = priority_level
        pending_existing.priority_score = priority_score
        pending_existing.priority_breakdown_json = priority_breakdown
        pending_existing.classification_confidence = analysis.classification_confidence
        decision = pending_existing
    else:
        decision = RoutingDecision(
            grievance_id=grievance.id,
            recommended_department_id=primary_dept.id,
            alternative_departments_json=alternatives,
            recommendation_reasons_json=reasons,
            priority_level=priority_level,
            priority_score=priority_score,
            priority_breakdown_json=priority_breakdown,
            classification_confidence=analysis.classification_confidence,
            decision_status="PENDING_APPROVAL",
        )
        db.add(decision)

    db.flush()
    return decision
