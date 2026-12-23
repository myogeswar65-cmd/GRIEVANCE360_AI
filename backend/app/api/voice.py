"""Simplified speech-to-text REST endpoints supporting Telugu (te), Hindi (hi), and English (en)."""

from __future__ import annotations

import time
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.grievance import Department
from app.services.ai_intelligence import (
    ANALYSIS_ENGINE_NAME,
    CATEGORY_LABELS,
    LANGUAGE_NAMES,
    classify_with_safeguards,
    detect_language,
    extract_duration_hours,
    extract_safety_flags,
)
from app.services.routing_engine import compute_priority
from app.services.speech_to_text import get_stt_status, transcribe_audio_bytes

router = APIRouter(prefix="/voice", tags=["Voice STT (Telugu, Hindi, English)"])

CHUNK_SIZE = 1024 * 1024  # 1 MB bounded read chunks


async def _read_bounded_audio(file: UploadFile, max_bytes: int) -> bytes:
    """Read uploaded audio safely in bounded chunks to prevent OOM on oversized uploads."""
    buffer = bytearray()
    while True:
        chunk = await file.read(CHUNK_SIZE)
        if not chunk:
            break
        buffer.extend(chunk)
        if len(buffer) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Audio file exceeds the maximum allowed size ({max_bytes // (1024 * 1024)} MB).",
            )
    return bytes(buffer)


@router.get("/status")
def voice_engine_status():
    """Return local faster-whisper status and supported voice languages (te, hi, en)."""
    settings = get_settings()
    info = get_stt_status()
    info["max_duration_seconds"] = int(settings.whisper_max_duration_seconds)
    info["max_upload_mb"] = settings.whisper_max_upload_mb
    return info


@router.post("/transcribe")
async def transcribe_voice_audio(
    file: UploadFile = File(...),
    language: str = Form(default=""),
):
    """Transcribe an audio recording directly in the selected language (`te`, `hi`, or `en`)."""
    settings = get_settings()
    audio_bytes = await _read_bounded_audio(file, settings.whisper_max_upload_mb * 1024 * 1024)
    t0 = time.perf_counter()
    result = transcribe_audio_bytes(
        audio_bytes=audio_bytes,
        filename=file.filename or "recording.webm",
        language=language,
    )
    result["processing_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    return result


@router.post("/analyze")
async def transcribe_and_analyze_audio(
    file: UploadFile = File(...),
    language: str = Form(default=""),
    locality: str = Form(default="Hyderabad"),
    duration_hours: Optional[int] = Form(default=None),
    db: Session = Depends(get_db),
):
    """Transcribe audio in the selected language (`te`, `hi`, or `en`) and run grievance classification/routing."""
    settings = get_settings()
    audio_bytes = await _read_bounded_audio(file, settings.whisper_max_upload_mb * 1024 * 1024)

    t0 = time.perf_counter()
    transcription = transcribe_audio_bytes(
        audio_bytes=audio_bytes,
        filename=file.filename or "recording.webm",
        language=language,
    )

    if transcription.get("is_abstained") or transcription.get("status") != "OK" or not transcription.get("transcript"):
        return {
            "status": transcription.get("status", "UNCLEAR_AUDIO"),
            "is_abstained": True,
            "abstention_reason": transcription.get("abstention_reason"),
            "transcription": transcription,
            "analysis": None,
            "processing_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    transcript = transcription["transcript"].strip()
    selected_lang = transcription.get("language")
    text_lang, text_conf, text_reason = detect_language(transcript)

    if selected_lang and selected_lang in LANGUAGE_NAMES:
        detected_lang = selected_lang
        lang_conf = round(float(text_conf), 2)
        lang_reason = (
            f"Transcribed using citizen-selected language: {LANGUAGE_NAMES[selected_lang]}. "
            f"Script check: {LANGUAGE_NAMES.get(text_lang, text_lang)} ({int(text_conf * 100)}%)."
        )
    else:
        detected_lang = text_lang
        lang_conf = text_conf
        lang_reason = text_reason

    cls = classify_with_safeguards(transcript)
    predicted_cat = cls["predicted_category"]
    cls_conf = cls["classification_confidence"]
    matched_terms = cls["matched_terms"]
    needs_manual_review = cls["needs_manual_review"]
    needs_manual_routing = cls["needs_manual_routing_review"]
    recommended_code = cls["recommended_department_code"]

    inferred_duration, duration_reason = extract_duration_hours(transcript, duration_hours)
    safety_flags = extract_safety_flags(transcript)
    priority_level, priority_score, _ = compute_priority(
        db,
        predicted_cat,
        {
            "safety_flags": safety_flags,
            "duration_hours": inferred_duration,
            "duration_reason": duration_reason,
            "similar_count": 0,
            "nearby_similar_count": 0,
        },
    )

    dept = (
        db.query(Department)
        .filter(Department.code == recommended_code, Department.is_active.is_(True))
        .first()
    )
    if not dept:
        dept = db.query(Department).filter(Department.code == "GENERAL_ADMIN").first()

    if needs_manual_review:
        cls_explanation = (
            f"Marked for manual review ({int(cls_conf * 100)}% confidence): "
            "insufficient semantic or concept evidence to assign a specific category."
        )
    else:
        cls_explanation = (
            f"Classified as {CATEGORY_LABELS.get(predicted_cat, predicted_cat)} "
            f"({int(cls_conf * 100)}% confidence) from transcript using signals: "
            f"[{', '.join(matched_terms[:6])}]."
        )

    analysis_payload = {
        "original_text": transcript,
        "detected_language": detected_lang,
        "detected_language_name": LANGUAGE_NAMES.get(detected_lang, detected_lang),
        "language_confidence": lang_conf,
        "language_explanation": lang_reason,
        "spoken_language": selected_lang,
        "spoken_language_name": LANGUAGE_NAMES.get(selected_lang, selected_lang) if selected_lang else None,
        "transcription_language": selected_lang,
        "text_detected_language": text_lang,
        "text_detected_language_name": LANGUAGE_NAMES.get(text_lang, text_lang),
        "language_consistent": (text_lang == selected_lang) if selected_lang else None,
        "language_warning": transcription.get("language_warning"),
        "predicted_category": predicted_cat,
        "predicted_category_label": (
            "Manual Review Required"
            if needs_manual_review
            else CATEGORY_LABELS.get(predicted_cat, predicted_cat)
        ),
        "classification_confidence": cls_conf,
        "needs_manual_review": needs_manual_review,
        "manual_review_reason": cls["manual_review_reason"],
        "needs_manual_routing_review": needs_manual_routing,
        "manual_routing_reason": cls["manual_routing_reason"],
        "classification_explanation": cls_explanation,
        "recommended_department_name": dept.name if dept else "General Municipal Grievance Cell (Manual Triage)",
        "recommended_department_code": dept.code if dept else "GENERAL_ADMIN",
        "priority_level": priority_level,
        "priority_score": priority_score,
        "matched_terms": matched_terms[:8],
        "analysis_engine": ANALYSIS_ENGINE_NAME,
    }

    return {
        "status": "OK",
        "is_abstained": False,
        "abstention_reason": None,
        "transcription": transcription,
        "analysis": analysis_payload,
        "processing_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }
