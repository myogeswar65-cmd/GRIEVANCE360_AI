"""Multilingual 13-Language Voice Evaluation API Router.

Strictly separates REAL speech evaluation from typed classification testing:
- Expected reference language is stored for evaluation scoring ONLY — NEVER
  passed to faster-whisper as a forced language parameter.
- Calculates real WER, CER, native-script rate, language detection accuracy,
  unclear-audio abstention rate, audio processing time, and post-transcription
  classification accuracy per language.
- Languages with 0 real audio runs are reported honestly as "NOT YET EVALUATED".
"""

from __future__ import annotations

import time
from collections import defaultdict
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.grievance import Department, VoiceEvaluationResult
from app.services.ai_intelligence import (
    CATEGORY_LABELS,
    LANGUAGE_NAMES,
    classify_with_safeguards,
)
from app.services.speech_eval_dataset import (
    LANGUAGE_CAPABILITY_AUDIT,
    MODEL_COMPARISON_MATRIX,
    SPEECH_EVAL_MANIFEST,
)
from app.services.speech_metrics import check_native_script, compute_cer, compute_wer
from app.services.speech_to_text import transcribe_audio_bytes

router = APIRouter(prefix="/voice-eval", tags=["Multilingual Speech Evaluation"])

CHUNK_SIZE = 1024 * 1024


async def _read_bounded(file: UploadFile, max_bytes: int) -> bytes:
    buf = bytearray()
    while True:
        chunk = await file.read(CHUNK_SIZE)
        if not chunk:
            break
        buf.extend(chunk)
        if len(buf) > max_bytes:
            raise HTTPException(status_code=413, detail="Audio file exceeds max size limit.")
    return bytes(buf)


@router.get("/capabilities")
def get_voice_capabilities():
    """Return factual 13-language Whisper capability audit and model comparison matrix."""
    return {
        "languages": LANGUAGE_CAPABILITY_AUDIT,
        "model_comparison": MODEL_COMPARISON_MATRIX,
    }


@router.get("/manifest")
def get_speech_eval_manifest():
    """Return separate 13-language recording blueprint slots (no fabricated audio results)."""
    return {"slots": SPEECH_EVAL_MANIFEST, "total_slots": len(SPEECH_EVAL_MANIFEST)}


@router.post("/evaluate")
async def evaluate_real_voice_sample(
    file: UploadFile = File(...),
    reference_language: str = Form(...),  # LABEL ONLY — NEVER forced into Whisper!
    reference_transcript: Optional[str] = Form(default=None),
    reference_category: Optional[str] = Form(default=None),
    reference_department_code: Optional[str] = Form(default=None),
    condition_tag: Optional[str] = Form(default="quiet"),
    db: Session = Depends(get_db),
):
    """Run batch faster-whisper (auto language detection) on real audio and score vs. reference."""
    ref_lang = reference_language.strip().lower().split("-")[0]
    if ref_lang not in LANGUAGE_NAMES:
        raise HTTPException(status_code=400, detail=f"Unsupported reference language '{ref_lang}'.")

    settings = get_settings()
    audio_bytes = await _read_bounded(file, settings.whisper_max_upload_mb * 1024 * 1024)

    t0 = time.perf_counter()
    stt = transcribe_audio_bytes(
        audio_bytes=audio_bytes,
        filename=file.filename or "eval_audio.webm",
        language=ref_lang,
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    actual_text = stt.get("transcript") or ""
    det_lang = stt.get("spoken_language")
    lang_prob = float(stt.get("spoken_language_probability") or 0.0)
    is_abstained = bool(stt.get("is_abstained", False))

    wer_val = (
        compute_wer(reference_transcript, actual_text)
        if (reference_transcript and reference_transcript.strip() and not is_abstained)
        else None
    )
    cer_val = (
        compute_cer(reference_transcript, actual_text)
        if (reference_transcript and reference_transcript.strip() and not is_abstained)
        else None
    )
    script_ok = (
        check_native_script(ref_lang, actual_text) if not is_abstained else None
    )
    lang_correct = (det_lang == ref_lang) if (not is_abstained and det_lang) else None

    pred_cat: Optional[str] = None
    dept_code: Optional[str] = None
    dept_name: Optional[str] = None
    cat_correct: Optional[bool] = None
    dept_correct: Optional[bool] = None
    cls_conf: Optional[float] = None
    if not is_abstained and actual_text:
        cls = classify_with_safeguards(actual_text)
        pred_cat = cls["predicted_category"]
        dept_code = cls["recommended_department_code"]
        cls_conf = cls["classification_confidence"]
        dept = db.query(Department).filter(Department.code == dept_code).first()
        dept_name = dept.name if dept else dept_code
        if reference_category and reference_category.strip():
            cat_correct = pred_cat == reference_category.strip()
        if reference_department_code and reference_department_code.strip():
            dept_correct = dept_code == reference_department_code.strip().upper()

    row = VoiceEvaluationResult(
        reference_language=ref_lang,
        reference_transcript=reference_transcript.strip() if reference_transcript else None,
        reference_category=reference_category.strip() if reference_category else None,
        reference_department_code=reference_department_code.strip().upper() if reference_department_code else None,
        condition_tag=(condition_tag or "quiet").strip(),
        audio_filename=file.filename or "eval_audio.webm",
        audio_duration_seconds=stt.get("duration_seconds"),
        stt_status=stt.get("status", "UNKNOWN"),
        is_abstained=is_abstained,
        detected_language=det_lang,
        language_probability=lang_prob,
        actual_transcript=actual_text,
        wer=wer_val,
        cer=cer_val,
        native_script_match=script_ok,
        language_correct=lang_correct,
        predicted_category=pred_cat,
        category_correct=cat_correct,
        recommended_department_code=dept_code,
        department_correct=dept_correct,
        processing_ms=elapsed_ms,
        engine_name=stt.get("engine", "faster-whisper"),
        details_json={
            "top_language_candidates": stt.get("top_language_candidates", []),
            "audio_diagnostics": stt.get("audio_diagnostics", {}),
            "language_warning": stt.get("language_warning"),
            "abstention_reason": stt.get("abstention_reason"),
            "classification_confidence": cls_conf,
            "recommended_department_name": dept_name,
            "forced_language_used": False,
        },
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize_voice_eval(row)


@router.get("/report")
def get_multilingual_speech_report(db: Session = Depends(get_db)):
    """Compute real language-wise speech metrics; languages with 0 audio runs report NOT YET EVALUATED."""
    rows = db.query(VoiceEvaluationResult).order_by(VoiceEvaluationResult.created_at.desc()).all()
    by_lang: dict[str, list[VoiceEvaluationResult]] = defaultdict(list)
    for r in rows:
        by_lang[r.reference_language].append(r)

    per_language: list[dict[str, Any]] = []
    for cap in LANGUAGE_CAPABILITY_AUDIT:
        code = cap["code"]
        items = by_lang.get(code, [])
        if not items:
            per_language.append(
                {
                    "code": code,
                    "name": cap["name"],
                    "whisper_tokenizer_support": cap["whisper_tokenizer_support"],
                    "expected_tier_on_small": cap["expected_tier_on_small"],
                    "status": "NOT YET EVALUATED" if cap["whisper_tokenizer_support"] else "UNSUPPORTED BY WHISPER",
                    "sample_count": 0,
                    "lang_detection_accuracy": None,
                    "avg_wer": None,
                    "avg_cer": None,
                    "native_script_rate": None,
                    "unclear_audio_rate": None,
                    "post_stt_category_accuracy": None,
                    "avg_processing_ms": None,
                }
            )
            continue

        lang_scored = [x for x in items if x.language_correct is not None]
        wer_vals = [x.wer for x in items if x.wer is not None]
        cer_vals = [x.cer for x in items if x.cer is not None]
        script_scored = [x for x in items if x.native_script_match is not None]
        cat_scored = [x for x in items if x.category_correct is not None]
        abstained_cnt = sum(1 for x in items if x.is_abstained)

        per_language.append(
            {
                "code": code,
                "name": cap["name"],
                "whisper_tokenizer_support": cap["whisper_tokenizer_support"],
                "expected_tier_on_small": cap["expected_tier_on_small"],
                "status": "EVALUATED",
                "sample_count": len(items),
                "lang_detection_accuracy": (
                    round(sum(1 for x in lang_scored if x.language_correct) / len(lang_scored) * 100.0, 1)
                    if lang_scored
                    else None
                ),
                "avg_wer": round(sum(wer_vals) / len(wer_vals), 4) if wer_vals else None,
                "avg_cer": round(sum(cer_vals) / len(cer_vals), 4) if cer_vals else None,
                "native_script_rate": (
                    round(sum(1 for x in script_scored if x.native_script_match) / len(script_scored) * 100.0, 1)
                    if script_scored
                    else None
                ),
                "unclear_audio_rate": round((abstained_cnt / len(items)) * 100.0, 1),
                "post_stt_category_accuracy": (
                    round(sum(1 for x in cat_scored if x.category_correct) / len(cat_scored) * 100.0, 1)
                    if cat_scored
                    else None
                ),
                "avg_processing_ms": round(sum(x.processing_ms for x in items) / len(items), 1),
            }
        )

    evaluated_langs = sum(1 for p in per_language if p["sample_count"] > 0)
    return {
        "total_real_voice_samples": len(rows),
        "evaluated_languages_count": evaluated_langs,
        "total_supported_languages": len(LANGUAGE_CAPABILITY_AUDIT),
        "disclaimer": (
            "Metrics reflect REAL uploaded/recorded audio runs only. Typed classification tests are kept strictly separate. "
            "Languages with 0 real audio samples are marked NOT YET EVALUATED."
        ),
        "per_language": per_language,
        "recent_results": [_serialize_voice_eval(r) for r in rows[:25]],
    }


@router.delete("/results/{result_id}")
def delete_voice_eval_result(result_id: int, db: Session = Depends(get_db)):
    row = db.query(VoiceEvaluationResult).filter(VoiceEvaluationResult.id == result_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Voice evaluation record not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": result_id}


def _serialize_voice_eval(row: VoiceEvaluationResult) -> dict[str, Any]:
    return {
        "id": row.id,
        "reference_language": row.reference_language,
        "reference_language_name": LANGUAGE_NAMES.get(row.reference_language, row.reference_language),
        "reference_transcript": row.reference_transcript,
        "reference_category": row.reference_category,
        "reference_department_code": row.reference_department_code,
        "condition_tag": row.condition_tag,
        "audio_filename": row.audio_filename,
        "audio_duration_seconds": row.audio_duration_seconds,
        "stt_status": row.stt_status,
        "is_abstained": row.is_abstained,
        "detected_language": row.detected_language,
        "detected_language_name": LANGUAGE_NAMES.get(row.detected_language or "", row.detected_language),
        "language_probability": row.language_probability,
        "actual_transcript": row.actual_transcript,
        "wer": row.wer,
        "cer": row.cer,
        "native_script_match": row.native_script_match,
        "language_correct": row.language_correct,
        "predicted_category": row.predicted_category,
        "predicted_category_label": CATEGORY_LABELS.get(row.predicted_category or "", row.predicted_category),
        "category_correct": row.category_correct,
        "recommended_department_code": row.recommended_department_code,
        "department_correct": row.department_correct,
        "processing_ms": row.processing_ms,
        "engine_name": row.engine_name,
        "details_json": row.details_json,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }
