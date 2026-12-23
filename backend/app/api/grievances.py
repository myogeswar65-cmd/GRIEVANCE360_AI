from datetime import datetime, timezone
from typing import Optional
import random

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.serializers import serialize_detail, serialize_summary
from app.database import get_db
from app.models.grievance import AuditLog, Department, Grievance
from app.schemas.grievance import (
    DepartmentOut,
    GrievanceCreate,
    GrievanceDetailOut,
    GrievancePreviewOut,
    GrievancePreviewRequest,
    GrievanceStatusUpdate,
    GrievanceSummaryOut,
)
from app.services.ai_intelligence import (
    ANALYSIS_ENGINE_NAME,
    CATEGORY_LABELS,
    LANGUAGE_NAMES,
    MANUAL_REVIEW_CONFIDENCE_THRESHOLD,
    SUPPORTED_LANGUAGES,
    analyze_grievance,
    classify_with_safeguards,
    detect_language,
    extract_duration_hours,
    extract_safety_flags,
    resolve_coordinates,
)
from app.services.routing_engine import compute_priority, create_routing_recommendation

router = APIRouter(tags=["Grievances"])


def _generate_tracking_id(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    for _ in range(25):
        candidate = f"GRV-{year}-{random.randint(2000, 9999)}"
        if not db.query(Grievance).filter(Grievance.tracking_id == candidate).first():
            return candidate
    count = db.query(Grievance).count() + 1
    return f"GRV-{year}-{count:05d}"


@router.get("/languages")
def list_supported_languages():
    """Supported input/detection languages with honest browser speech-recognition availability."""
    return SUPPORTED_LANGUAGES


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(db: Session = Depends(get_db)):
    return (
        db.query(Department)
        .filter(Department.is_active.is_(True))
        .order_by(Department.name.asc())
        .all()
    )


@router.post("/grievances/preview", response_model=GrievancePreviewOut)
def preview_grievance_analysis(payload: GrievancePreviewRequest, db: Session = Depends(get_db)):
    """Preview automatic language detection, category, department, and confidence BEFORE final submission."""
    text = payload.original_text.strip()
    text_lang, text_conf, text_reason = detect_language(text)

    spoken_code = (
        payload.spoken_language.strip().lower().split("-")[0]
        if payload.input_mode == "voice" and payload.spoken_language
        else None
    )
    consistent: Optional[bool] = None
    warning: Optional[str] = None
    if payload.input_mode == "voice" and spoken_code and spoken_code in LANGUAGE_NAMES:
        detected_lang = spoken_code
        lang_conf = round(
            payload.spoken_language_probability
            if payload.spoken_language_probability is not None
            else text_conf,
            2,
        )
        consistent = (spoken_code == text_lang)
        lang_reason = (
            f"Spoken language identified as {LANGUAGE_NAMES[spoken_code]} ({int(lang_conf * 100)}%) "
            f"by automatic speech recognition. Transcript text check: "
            f"{LANGUAGE_NAMES.get(text_lang, text_lang)} ({int(text_conf * 100)}%)."
        )
        if not consistent:
            warning = (
                f"Spoken audio detected as {LANGUAGE_NAMES[spoken_code]}, while transcript script "
                f"indicates {LANGUAGE_NAMES.get(text_lang, text_lang)} (possible mixed-language speech)."
            )
    else:
        detected_lang = text_lang
        lang_conf = text_conf
        lang_reason = text_reason

    cls = classify_with_safeguards(text)
    predicted_cat = cls["predicted_category"]
    cls_conf = cls["classification_confidence"]
    matched_terms = cls["matched_terms"]
    needs_manual_review = cls["needs_manual_review"]
    manual_review_reason = cls["manual_review_reason"]
    needs_manual_routing = cls["needs_manual_routing_review"]
    manual_routing_reason = cls["manual_routing_reason"]
    recommended_code = cls["recommended_department_code"]

    if needs_manual_review:
        cls_explanation = (
            f"Marked for manual review ({int(cls_conf * 100)}% confidence): "
            "insufficient semantic or concept evidence to assign a category confidently."
        )
    else:
        cls_explanation = (
            f"Classified as {CATEGORY_LABELS.get(predicted_cat, predicted_cat)} "
            f"({int(cls_conf * 100)}% confidence) based on meaning indicators: "
            f"[{', '.join(matched_terms[:5])}]."
        )

    duration_hours, duration_reason = extract_duration_hours(text, payload.duration_hours)
    safety_flags = extract_safety_flags(text)
    signals = {
        "safety_flags": safety_flags,
        "duration_hours": duration_hours,
        "duration_reason": duration_reason,
        "similar_count": 0,
        "nearby_similar_count": 0,
    }
    priority_level, priority_score, _ = compute_priority(db, predicted_cat, signals)

    dept = (
        db.query(Department)
        .filter(Department.code == recommended_code, Department.is_active.is_(True))
        .first()
    )
    if not dept:
        dept = db.query(Department).filter(Department.code == "GENERAL_ADMIN").first()

    return GrievancePreviewOut(
        original_text=text,
        detected_language=detected_lang,
        detected_language_name=LANGUAGE_NAMES.get(detected_lang, detected_lang),
        language_confidence=lang_conf,
        language_explanation=lang_reason,
        spoken_language=spoken_code,
        spoken_language_name=LANGUAGE_NAMES.get(spoken_code, spoken_code) if spoken_code else None,
        transcription_language=payload.transcription_language if payload.input_mode == "voice" else None,
        text_detected_language=text_lang,
        text_detected_language_name=LANGUAGE_NAMES.get(text_lang, text_lang),
        language_consistent=consistent,
        language_warning=warning,
        predicted_category=predicted_cat,
        predicted_category_label=(
            "Manual Review Required"
            if needs_manual_review
            else CATEGORY_LABELS.get(predicted_cat, predicted_cat)
        ),
        classification_confidence=cls_conf,
        needs_manual_review=needs_manual_review,
        manual_review_reason=manual_review_reason,
        needs_manual_routing_review=needs_manual_routing,
        manual_routing_reason=manual_routing_reason,
        classification_explanation=cls_explanation,
        recommended_department_name=dept.name if dept else "General Municipal Grievance Cell (Manual Triage)",
        recommended_department_code=dept.code if dept else "GENERAL_ADMIN",
        priority_level=priority_level,
        priority_score=priority_score,
        matched_terms=matched_terms[:8],
        analysis_engine=ANALYSIS_ENGINE_NAME,
    )


@router.post("/grievances", response_model=GrievanceDetailOut, status_code=status.HTTP_201_CREATED)
def submit_grievance(payload: GrievanceCreate, db: Session = Depends(get_db)):
    """Submit a citizen grievance and automatically run AI analysis + routing recommendation."""
    lat, lng = resolve_coordinates(payload.locality, payload.latitude, payload.longitude)
    tracking_id = _generate_tracking_id(db)

    grievance = Grievance(
        tracking_id=tracking_id,
        citizen_name=payload.citizen_name.strip(),
        citizen_contact=payload.citizen_contact.strip() if payload.citizen_contact else None,
        original_text=payload.original_text.strip(),
        citizen_selected_category=payload.citizen_selected_category,
        selected_language=payload.selected_language,
        input_mode=payload.input_mode,
        locality=payload.locality.strip(),
        ward=payload.ward.strip() if payload.ward else None,
        address_landmark=payload.address_landmark.strip() if payload.address_landmark else None,
        latitude=lat,
        longitude=lng,
        duration_hours=payload.duration_hours,
        status="SUBMITTED",
        is_demo_seed=False,
    )
    db.add(grievance)
    db.flush()

    transcription_lang = (
        payload.transcription_language.strip()
        if payload.input_mode == "voice" and payload.transcription_language
        else None
    )

    db.add(
        AuditLog(
            grievance_id=grievance.id,
            actor_role="CITIZEN",
            actor_name=grievance.citizen_name,
            event_type="GRIEVANCE_SUBMITTED",
            previous_status=None,
            new_status="SUBMITTED",
            summary=(
                f"Complaint registered via {grievance.input_mode} input in {grievance.locality} "
                f"(preferred language: {grievance.selected_language.upper()}"
                + (f", voice transcription hint: {transcription_lang}" if transcription_lang else "")
                + ")."
            ),
            details_json={
                "tracking_id": tracking_id,
                "locality": grievance.locality,
                "citizen_selected_category": grievance.citizen_selected_category,
                "preferred_language": grievance.selected_language,
                "transcription_language": transcription_lang,
                "input_mode": grievance.input_mode,
            },
        )
    )

    # Run MVP Grievance Intelligence Engine (independent language detection from audio + original_text)
    analysis = analyze_grievance(
        db,
        grievance,
        transcription_language=transcription_lang,
        spoken_language=payload.spoken_language if payload.input_mode == "voice" else None,
        spoken_language_probability=payload.spoken_language_probability if payload.input_mode == "voice" else None,
    )
    db.add(
        AuditLog(
            grievance_id=grievance.id,
            actor_role="AI_ENGINE",
            actor_name="Grievance360 MVP Engine",
            event_type="AI_ANALYSIS_COMPLETED",
            previous_status="SUBMITTED",
            new_status="ANALYZED",
            summary=(
                f"Detected {analysis.detected_language.upper()} from complaint text "
                f"(preferred: {grievance.selected_language.upper()}), classified as "
                f"'{analysis.predicted_category}' ({int(analysis.classification_confidence * 100)}% confidence), "
                f"found {len(analysis.similar_complaints_json)} related complaint(s)."
            ),
            details_json={
                "engine": analysis.analysis_engine,
                "is_simulated_mvp": True,
                "preferred_language": grievance.selected_language,
                "transcription_language": transcription_lang,
                "detected_language": analysis.detected_language,
                "preferred_language_differs": grievance.selected_language != "auto"
                and grievance.selected_language != analysis.detected_language,
                "predicted_category": analysis.predicted_category,
                "classification_confidence": analysis.classification_confidence,
            },
        )
    )

    # Run Explainable Smart Routing Recommendation (requires admin approval)
    decision = create_routing_recommendation(db, grievance, analysis)
    rec_dept = db.query(Department).filter(Department.id == decision.recommended_department_id).first()
    db.add(
        AuditLog(
            grievance_id=grievance.id,
            actor_role="AI_ENGINE",
            actor_name="Smart Routing Engine",
            event_type="ROUTING_RECOMMENDED",
            previous_status="ANALYZED",
            new_status="PENDING_REVIEW",
            summary=(
                f"Recommended '{rec_dept.name if rec_dept else 'Unknown'}' with priority "
                f"{decision.priority_level} ({decision.priority_score}/100). Awaiting admin approval."
            ),
            details_json={
                "priority_level": decision.priority_level,
                "priority_score": decision.priority_score,
                "classification_confidence": decision.classification_confidence,
                "recommended_department_id": decision.recommended_department_id,
            },
        )
    )

    db.commit()
    db.refresh(grievance)
    return serialize_detail(grievance)


@router.get("/grievances", response_model=list[GrievanceSummaryOut])
def list_grievances(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    category: Optional[str] = None,
    locality: Optional[str] = None,
    language: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Grievance).order_by(Grievance.created_at.desc())
    if status_filter:
        query = query.filter(Grievance.status == status_filter)
    if locality:
        query = query.filter(Grievance.locality.ilike(f"%{locality}%"))

    rows = query.all()
    results = []
    for g in rows:
        pred_cat = g.analysis.predicted_category if g.analysis else g.citizen_selected_category
        det_lang = g.analysis.detected_language if g.analysis else g.selected_language
        if category and pred_cat != category:
            continue
        if language and det_lang != language:
            continue
        if search:
            needle = search.lower()
            haystack = " ".join(
                filter(
                    None,
                    [g.tracking_id, g.citizen_name, g.locality, g.original_text, g.english_summary],
                )
            ).lower()
            if needle not in haystack:
                continue
        results.append(serialize_summary(g))
    return results


@router.get("/grievances/track/{tracking_id}", response_model=GrievanceDetailOut)
def track_grievance(tracking_id: str, db: Session = Depends(get_db)):
    g = (
        db.query(Grievance)
        .filter(Grievance.tracking_id.ilike(tracking_id.strip()))
        .first()
    )
    if not g:
        raise HTTPException(
            status_code=404,
            detail=f"No grievance found with tracking ID '{tracking_id}'.",
        )
    return serialize_detail(g)


@router.get("/grievances/{grievance_id}", response_model=GrievanceDetailOut)
def get_grievance(grievance_id: int, db: Session = Depends(get_db)):
    g = db.query(Grievance).filter(Grievance.id == grievance_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Grievance not found.")
    return serialize_detail(g)


@router.post("/grievances/{grievance_id}/status", response_model=GrievanceDetailOut)
def update_grievance_status(
    grievance_id: int,
    payload: GrievanceStatusUpdate,
    db: Session = Depends(get_db),
):
    g = db.query(Grievance).filter(Grievance.id == grievance_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Grievance not found.")
    prev = g.status
    g.status = payload.status
    db.add(
        AuditLog(
            grievance_id=g.id,
            actor_role="ADMIN",
            actor_name=payload.actor_name.strip(),
            event_type=f"STATUS_CHANGED_{payload.status}",
            previous_status=prev,
            new_status=payload.status,
            summary=payload.note.strip(),
        )
    )
    db.commit()
    db.refresh(g)
    return serialize_detail(g)
