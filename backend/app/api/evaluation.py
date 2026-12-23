"""AI Classification Testing & Evaluation API Router.

Supports:
- Labelled regression test dataset CRUD (admin-maintainable).
- Single live test evaluation (typed text or transcribed voice).
- Full dataset evaluation run computing REAL metrics (zero fabricated values):
  - Overall classification accuracy
  - Per-category accuracy
  - Per-language accuracy
  - Department routing accuracy
  - Confusion matrix
  - Low-confidence prediction percentage
  - Manual review percentage
  - Voice transcription success rate (null when no voice cases were tested)
  - Processing time (ms)
"""

from __future__ import annotations

import time
from collections import Counter, defaultdict
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.grievance import AIEvaluationRun, AITestCase, Department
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

router = APIRouter(prefix="/evaluation", tags=["AI Classification Testing"])

LOW_CONF_THRESHOLD = 0.65


class TestCaseCreate(BaseModel):
    text: str = Field(..., min_length=4, max_length=2000)
    expected_language: str = Field(..., min_length=2, max_length=16)
    expected_category: str = Field(..., min_length=2, max_length=48)
    expected_department_code: str = Field(..., min_length=2, max_length=48)
    input_mode: str = Field(default="text", pattern="^(text|voice)$")
    notes: Optional[str] = Field(default=None, max_length=500)


class SingleEvalRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=2000)
    expected_language: Optional[str] = None
    expected_category: Optional[str] = None
    expected_department_code: Optional[str] = None
    input_mode: str = Field(default="text", pattern="^(text|voice)$")
    spoken_language: Optional[str] = None
    spoken_language_probability: Optional[float] = None
    transcription_status: Optional[str] = None


def _evaluate_one(
    db: Session,
    text: str,
    input_mode: str = "text",
    expected_language: Optional[str] = None,
    expected_category: Optional[str] = None,
    expected_department_code: Optional[str] = None,
    spoken_language: Optional[str] = None,
    spoken_language_probability: Optional[float] = None,
    dept_name_map: Optional[dict[str, str]] = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()

    text_lang, text_conf, text_reason = detect_language(text)
    if input_mode == "voice" and spoken_language and spoken_language in LANGUAGE_NAMES:
        detected_lang = spoken_language
        lang_conf = round(
            spoken_language_probability if spoken_language_probability is not None else text_conf,
            2,
        )
    else:
        detected_lang = text_lang
        lang_conf = text_conf

    cls = classify_with_safeguards(text)
    pred_cat = cls["predicted_category"]
    cls_conf = cls["classification_confidence"]
    dept_code = cls["recommended_department_code"]

    duration_hours, _ = extract_duration_hours(text, None)
    safety_flags = extract_safety_flags(text)
    priority_level, priority_score, _ = compute_priority(
        db,
        pred_cat,
        {
            "safety_flags": safety_flags,
            "duration_hours": duration_hours,
            "similar_count": 0,
            "nearby_similar_count": 0,
        },
    )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    if dept_name_map is None:
        dept_name_map = {d.code: d.name for d in db.query(Department).all()}

    reason = (
        cls["manual_review_reason"]
        if cls["needs_manual_review"]
        else f"Matched semantic/concept signals: {', '.join(cls['matched_terms'][:5])}"
    )

    return {
        "text": text,
        "input_mode": input_mode,
        "detected_language": detected_lang,
        "detected_language_name": LANGUAGE_NAMES.get(detected_lang, detected_lang),
        "language_confidence": lang_conf,
        "text_detected_language": text_lang,
        "language_explanation": text_reason,
        "predicted_category": pred_cat,
        "predicted_category_label": CATEGORY_LABELS.get(pred_cat, pred_cat),
        "recommended_department_code": dept_code,
        "recommended_department_name": dept_name_map.get(dept_code, dept_code),
        "classification_confidence": cls_conf,
        "priority_level": priority_level,
        "priority_score": priority_score,
        "reason": reason,
        "needs_manual_review": cls["needs_manual_review"],
        "needs_manual_routing_review": cls["needs_manual_routing_review"],
        "manual_routing_reason": cls["manual_routing_reason"],
        "is_low_confidence": cls_conf < LOW_CONF_THRESHOLD,
        "expected_language": expected_language,
        "expected_category": expected_category,
        "expected_department_code": expected_department_code,
        "language_correct": (detected_lang == expected_language) if expected_language else None,
        "category_correct": (pred_cat == expected_category) if expected_category else None,
        "department_correct": (dept_code == expected_department_code) if expected_department_code else None,
        "processing_ms": elapsed_ms,
    }


@router.get("/cases")
def list_test_cases(db: Session = Depends(get_db)):
    rows = db.query(AITestCase).order_by(AITestCase.id.asc()).all()
    return [
        {
            "id": r.id,
            "case_code": r.case_code,
            "text": r.text,
            "expected_language": r.expected_language,
            "expected_category": r.expected_category,
            "expected_department_code": r.expected_department_code,
            "input_mode": r.input_mode,
            "notes": r.notes,
            "is_builtin_seed": r.is_builtin_seed,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.post("/cases", status_code=status.HTTP_201_CREATED)
def create_test_case(payload: TestCaseCreate, db: Session = Depends(get_db)):
    count = db.query(AITestCase).count() + 1
    case = AITestCase(
        case_code=f"TC-CUSTOM-{count:03d}",
        text=payload.text.strip(),
        expected_language=payload.expected_language.strip().lower(),
        expected_category=payload.expected_category.strip().lower(),
        expected_department_code=payload.expected_department_code.strip().upper(),
        input_mode=payload.input_mode,
        notes=payload.notes.strip() if payload.notes else None,
        is_builtin_seed=False,
    )
    db.add(case)
    db.commit()
    db.refresh(case)
    return {
        "id": case.id,
        "case_code": case.case_code,
        "text": case.text,
        "expected_language": case.expected_language,
        "expected_category": case.expected_category,
        "expected_department_code": case.expected_department_code,
        "input_mode": case.input_mode,
        "notes": case.notes,
        "is_builtin_seed": case.is_builtin_seed,
    }


@router.delete("/cases/{case_id}")
def delete_test_case(case_id: int, db: Session = Depends(get_db)):
    case = db.query(AITestCase).filter(AITestCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Test case not found.")
    db.delete(case)
    db.commit()
    return {"deleted": True, "id": case_id}


@router.post("/single")
def evaluate_single_case(payload: SingleEvalRequest, db: Session = Depends(get_db)):
    result = _evaluate_one(
        db=db,
        text=payload.text.strip(),
        input_mode=payload.input_mode,
        expected_language=payload.expected_language or None,
        expected_category=payload.expected_category or None,
        expected_department_code=payload.expected_department_code or None,
        spoken_language=payload.spoken_language,
        spoken_language_probability=payload.spoken_language_probability,
    )
    result["transcription_status"] = payload.transcription_status
    result["engine_name"] = ANALYSIS_ENGINE_NAME
    return result


@router.post("/run")
def run_full_evaluation(db: Session = Depends(get_db)):
    """Execute every labelled case in ai_test_cases and compute real evaluation metrics."""
    cases = db.query(AITestCase).order_by(AITestCase.id.asc()).all()
    if not cases:
        raise HTTPException(status_code=400, detail="No test cases in dataset.")

    dept_name_map = {d.code: d.name for d in db.query(Department).all()}
    results: list[dict[str, Any]] = []

    cat_totals: Counter[str] = Counter()
    cat_hits: Counter[str] = Counter()
    lang_totals: Counter[str] = Counter()
    lang_hits: Counter[str] = Counter()
    confusion: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for tc in cases:
        res = _evaluate_one(
            db=db,
            text=tc.text,
            input_mode=tc.input_mode,
            expected_language=tc.expected_language,
            expected_category=tc.expected_category,
            expected_department_code=tc.expected_department_code,
            dept_name_map=dept_name_map,
        )
        res["case_id"] = tc.id
        res["case_code"] = tc.case_code
        res["notes"] = tc.notes
        results.append(res)

        cat_totals[tc.expected_category] += 1
        if res["category_correct"]:
            cat_hits[tc.expected_category] += 1

        lang_totals[tc.expected_language] += 1
        if res["language_correct"]:
            lang_hits[tc.expected_language] += 1

        confusion[tc.expected_category][res["predicted_category"]] += 1

    total = len(results)
    cat_acc = round((sum(1 for r in results if r["category_correct"]) / total) * 100.0, 1)
    lang_acc = round((sum(1 for r in results if r["language_correct"]) / total) * 100.0, 1)
    dept_acc = round((sum(1 for r in results if r["department_correct"]) / total) * 100.0, 1)
    low_conf_rate = round((sum(1 for r in results if r["is_low_confidence"]) / total) * 100.0, 1)
    manual_rate = round((sum(1 for r in results if r["needs_manual_review"]) / total) * 100.0, 1)
    avg_ms = round(sum(r["processing_ms"] for r in results) / total, 2)

    voice_cases = [r for r in results if r["input_mode"] == "voice"]
    voice_tested = len(voice_cases)
    voice_success = None
    if voice_tested > 0:
        voice_success = round(
            (sum(1 for r in voice_cases if r["language_correct"]) / voice_tested) * 100.0, 1
        )

    per_category = [
        {
            "category": cat,
            "label": CATEGORY_LABELS.get(cat, cat),
            "total": cat_totals[cat],
            "correct": cat_hits[cat],
            "accuracy": round((cat_hits[cat] / cat_totals[cat]) * 100.0, 1),
        }
        for cat in sorted(cat_totals.keys())
    ]

    per_language = [
        {
            "language": lang,
            "name": LANGUAGE_NAMES.get(lang, lang),
            "total": lang_totals[lang],
            "correct": lang_hits[lang],
            "accuracy": round((lang_hits[lang] / lang_totals[lang]) * 100.0, 1),
        }
        for lang in sorted(lang_totals.keys())
    ]

    confusion_dict = {k: dict(v) for k, v in sorted(confusion.items())}

    metrics_payload = {
        "per_category_accuracy": per_category,
        "per_language_accuracy": per_language,
        "confusion_matrix": confusion_dict,
        "low_confidence_threshold": LOW_CONF_THRESHOLD,
        "voice_note": (
            "No live/recorded voice cases were included in this batch run; use the live Voice/Audio tester above to measure real STT success rate."
            if voice_tested == 0
            else f"Computed across {voice_tested} voice-labelled case(s)."
        ),
    }

    run = AIEvaluationRun(
        engine_name=ANALYSIS_ENGINE_NAME,
        total_cases=total,
        category_accuracy=cat_acc,
        language_accuracy=lang_acc,
        department_accuracy=dept_acc,
        low_confidence_rate=low_conf_rate,
        manual_review_rate=manual_rate,
        voice_tested_count=voice_tested,
        voice_success_rate=voice_success,
        avg_processing_ms=avg_ms,
        metrics_json=metrics_payload,
        results_json=results,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    return _serialize_run(run)


@router.get("/runs/latest")
def get_latest_evaluation_run(db: Session = Depends(get_db)):
    run = db.query(AIEvaluationRun).order_by(AIEvaluationRun.created_at.desc()).first()
    if not run:
        return None
    return _serialize_run(run)


def _serialize_run(run: AIEvaluationRun) -> dict[str, Any]:
    return {
        "id": run.id,
        "engine_name": run.engine_name,
        "total_cases": run.total_cases,
        "category_accuracy": run.category_accuracy,
        "language_accuracy": run.language_accuracy,
        "department_accuracy": run.department_accuracy,
        "low_confidence_rate": run.low_confidence_rate,
        "manual_review_rate": run.manual_review_rate,
        "voice_tested_count": run.voice_tested_count,
        "voice_success_rate": run.voice_success_rate,
        "avg_processing_ms": run.avg_processing_ms,
        "metrics_json": run.metrics_json,
        "results_json": run.results_json,
        "created_at": run.created_at.isoformat() if run.created_at else None,
    }
