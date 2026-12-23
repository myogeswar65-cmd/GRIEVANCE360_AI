"""End-to-end lifecycle tests for GRIEVANCE360 AI Milestone 1."""

import os
import sys

import pytest
from fastapi.testclient import TestClient

# Explicitly isolate tests using an in-memory SQLite override
TEST_DB_PATH = os.path.join(os.path.dirname(__file__), "test_grievance360.db")
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["ENABLE_DEV_SEED"] = "true"
os.environ["N8N_WEBHOOK_URL"] = ""
os.environ["ADMIN_API_TOKEN"] = ""

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.main import app  # noqa: E402
from app.database import Base, engine  # noqa: E402


@pytest.fixture(scope="module")
def client():
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)


def test_health_check(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["ai_engine_mode"] == "heuristic_mvp_engine"
    assert data["n8n_webhook_configured"] is False


def test_telugu_water_supply_demo_lifecycle(client):
    """Verify full demo flow: Submit -> AI -> Routing -> Admin Approve -> Audit -> Webhook skip."""
    submit_payload = {
        "citizen_name": "Sita Ram",
        "citizen_contact": "9876500001",
        "original_text": "మా ప్రాంతంలో మూడు రోజులుగా నీటి సరఫరా లేదు.",
        "selected_language": "te",
        "input_mode": "voice",
        "locality": "Kukatpally",
        "ward": "Ward 114",
        "address_landmark": "Near Phase 3 Water Tank",
        "duration_hours": 72,
    }
    resp = client.post("/api/v1/grievances", json=submit_payload)
    assert resp.status_code == 201
    detail = resp.json()

    # 1. Tracking ID & status
    assert detail["tracking_id"].startswith("GRV-")
    assert detail["status"] == "PENDING_REVIEW"

    # 2. Language ID & classification
    analysis = detail["analysis"]
    assert analysis is not None
    assert analysis["detected_language"] == "te"
    assert analysis["predicted_category"] == "water_supply"
    assert analysis["is_simulated_mvp"] is True
    assert analysis["classification_confidence"] >= 0.70

    # 3. Similar complaints detected without auto-merging
    similar = analysis["similar_complaints_json"]
    assert len(similar) >= 1
    assert all("not automatically merged" in s["note"].lower() for s in similar)

    # 4. Priority separate from confidence & recommends Municipal Water Supply Department
    decision = detail["routing_decisions"][0]
    assert decision["decision_status"] == "PENDING_APPROVAL"
    assert decision["recommended_department"]["code"] == "WATER_SUPPLY"
    assert decision["priority_level"] in ("CRITICAL", "HIGH")
    assert "safety" in decision["priority_breakdown_json"]
    assert "duration" in decision["priority_breakdown_json"]
    assert "recurrence" in decision["priority_breakdown_json"]
    assert len(decision["alternative_departments_json"]) >= 1

    # 5. Admin approves routing recommendation
    review_resp = client.post(
        f"/api/v1/routing/decisions/{decision['id']}/review",
        json={
            "action": "APPROVE",
            "reviewed_by": "Commissioner Test Admin",
            "admin_notes": "Approved for immediate tanker dispatch.",
        },
    )
    assert review_resp.status_code == 200
    after_review = review_resp.json()
    assert after_review["status"] == "ASSIGNED"
    assert after_review["assigned_department"]["code"] == "WATER_SUPPLY"
    assert after_review["routing_decisions"][0]["decision_status"] == "APPROVED"

    # 6. Webhook recorded honestly as skipped when unconfigured
    deliveries = after_review["webhook_deliveries"]
    assert len(deliveries) == 1
    assert deliveries[0]["delivery_status"] == "SKIPPED_NOT_CONFIGURED"

    # 7. Audit trail records full lifecycle
    event_types = [a["event_type"] for a in after_review["audit_logs"]]
    assert "GRIEVANCE_SUBMITTED" in event_types
    assert "AI_ANALYSIS_COMPLETED" in event_types
    assert "ROUTING_RECOMMENDED" in event_types
    assert "ROUTING_APPROVED" in event_types
    assert "WEBHOOK_DISPATCH_ATTEMPTED" in event_types

    # 8. Track by ID
    track_resp = client.get(f"/api/v1/grievances/track/{detail['tracking_id']}")
    assert track_resp.status_code == 200
    assert track_resp.json()["id"] == detail["id"]

    # 9. Official submits resolution with evidence
    res_resp = client.post(
        f"/api/v1/grievances/{detail['id']}/resolution",
        json={
            "officer_name": "Engineer Rao",
            "action_taken": "Repaired main valve and restored water supply pressure.",
            "evidence_summary": "Valve pressure log verified at 2.4 bar.",
            "evidence_reference": "https://evidence.example.gov/valve-log-123.pdf",
            "resolution_status": "RESOLVED",
        },
    )
    assert res_resp.status_code == 200
    assert res_resp.json()["status"] == "RESOLVED"

    # 10. Citizen submits unsatisfactory feedback and reopens
    fb_resp = client.post(
        f"/api/v1/grievances/{detail['id']}/feedback",
        json={
            "rating": 2,
            "is_satisfied": False,
            "comment": "Supply stopped again in the evening.",
            "action_requested": "REOPEN",
        },
    )
    assert fb_resp.status_code == 200
    assert fb_resp.json()["status"] == "REOPENED"
    assert fb_resp.json()["reopen_count"] == 1


def test_admin_override_requires_reason_and_saves(client):
    depts = client.get("/api/v1/departments").json()
    public_health = next(d for d in depts if d["code"] == "PUBLIC_HEALTH")

    resp = client.post(
        "/api/v1/grievances",
        json={
            "citizen_name": "Mohan Rao",
            "original_text": "Garbage piled up near market with foul smell and mosquitoes.",
            "selected_language": "en",
            "locality": "Ameerpet",
        },
    )
    assert resp.status_code == 201
    detail = resp.json()
    dec_id = detail["routing_decisions"][0]["id"]

    # Missing reason must fail validation
    bad = client.post(
        f"/api/v1/routing/decisions/{dec_id}/review",
        json={
            "action": "OVERRIDE",
            "final_department_id": public_health["id"],
            "reviewed_by": "Admin Officer",
        },
    )
    assert bad.status_code == 400

    good = client.post(
        f"/api/v1/routing/decisions/{dec_id}/review",
        json={
            "action": "OVERRIDE",
            "final_department_id": public_health["id"],
            "override_reason": "Prioritizing vector-control fogging first due to mosquito spike.",
            "reviewed_by": "Admin Officer",
        },
    )
    assert good.status_code == 200
    assert good.json()["routing_decisions"][0]["decision_status"] == "OVERRIDDEN"
    assert good.json()["assigned_department"]["code"] == "PUBLIC_HEALTH"


def test_civic_pulse_and_governance_endpoints(client):
    cp = client.get("/api/v1/civic-pulse/overview")
    assert cp.status_code == 200
    cp_data = cp.json()
    assert "not verified proof" in cp_data["disclaimer"].lower()
    assert cp_data["hotspot_signal_count"] >= 1

    gov = client.get("/api/v1/governance/metrics")
    assert gov.status_code == 200
    kpis = gov.json()["kpis"]
    assert kpis["total_complaints"] >= 12
    assert kpis["overdue_complaints"] >= 1

    exp = client.get("/api/v1/export/grievances")
    assert exp.status_code == 200
    assert exp.json()["record_count"] == kpis["total_complaints"]


def test_independent_language_detection_and_voice_mismatch(client):
    """Verify selected language never overrides detected language across typed & voice cases."""
    cases = [
        # (name, selected_language, input_mode, transcription_language, text, expected_detected, expect_diff)
        (
            "te_selected_te_text",
            "te",
            "text",
            None,
            "మా ప్రాంతంలో మూడు రోజులుగా నీటి సరఫరా లేదు.",
            "te",
            False,
        ),
        (
            "te_selected_en_text",
            "te",
            "text",
            None,
            "There has been no water supply in our locality for three days.",
            "en",
            True,
        ),
        (
            "hi_selected_te_text",
            "hi",
            "text",
            None,
            "మా వీధిలో చెత్త మూడు రోజులుగా ఎత్తలేదు.",
            "te",
            True,
        ),
        (
            "en_selected_hi_text",
            "en",
            "text",
            None,
            "हमारे इलाके में तीन दिन से पानी नहीं आ रहा है।",
            "hi",
            True,
        ),
        (
            "voice_te_hint_en_transcript",
            "te",
            "voice",
            "te-IN",
            "No street lights working near the main road school for four days.",
            "en",
            True,
        ),
        (
            "voice_en_hint_hi_transcript",
            "en",
            "voice",
            "en-IN",
            "हमारे इलाके में चार दिन से सड़क पर बड़े गड्ढे हैं और दुर्घटना का खतरा है।",
            "hi",
            True,
        ),
    ]

    for name, pref, mode, trans_lang, text, expected_det, expect_diff in cases:
        resp = client.post(
            "/api/v1/grievances",
            json={
                "citizen_name": f"Tester {name}",
                "original_text": text,
                "selected_language": pref,
                "input_mode": mode,
                "transcription_language": trans_lang,
                "locality": "Ameerpet",
            },
        )
        assert resp.status_code == 201, f"Failed for {name}: {resp.text}"
        d = resp.json()
        assert d["selected_language"] == pref, name
        assert d["original_text"] == text, name  # preserved verbatim
        assert d["detected_language"] == expected_det, f"{name}: got {d['detected_language']}"
        assert d["analysis"]["detected_language"] == expected_det, name
        assert d["preferred_language_differs"] is expect_diff, name
        assert d["input_mode"] == mode, name
        if mode == "voice":
            assert d["transcription_language"] == trans_lang, name
            assert d["analysis"]["extracted_signals_json"]["transcription_language"] == trans_lang
            assert d["analysis"]["extracted_signals_json"]["transcription_language_differs"] is True
        else:
            assert d["transcription_language"] is None, name


def test_expanded_thirteen_languages_catalog_and_detection(client):
    """Verify 13-language API catalog and script/marker detection accuracy."""
    lang_resp = client.get("/api/v1/languages")
    assert lang_resp.status_code == 200
    langs = lang_resp.json()
    codes = {item["code"] for item in langs}
    expected_codes = {"en", "te", "hi", "ta", "kn", "ml", "mr", "bn", "gu", "pa", "ur", "or", "as"}
    assert expected_codes.issubset(codes)
    assert all("voice_support" in item and "speech_locale" in item for item in langs)

    from app.services.ai_intelligence import detect_language

    samples = [
        ("ta", "எங்கள் பகுதியில் மூன்று நாட்களாக குடிநீர் வரவில்லை."),
        ("kn", "ನಮ್ಮ ಪ್ರದೇಶದಲ್ಲಿ ಮೂರು ದಿನಗಳಿಂದ ಕುಡಿಯುವ ನೀರು ಬರುತ್ತಿಲ್ಲ."),
        ("ml", "ഞങ്ങളുടെ പ്രദേശത്ത് മൂന്ന് ദിവസമായി കുടിവെള്ളം ലഭിക്കുന്നില്ല."),
        ("mr", "आमच्या भागात तीन दिवसांपासून पाणीपुरवठा नाही आहे."),
        ("bn", "আমাদের এলাকায় তিন দিন ধরে পানীয় জল নেই।"),
        ("gu", "અમારા વિસ્તારમાં ત્રણ દિવસથી પીવાનું પાણી આવતું નથી."),
        ("pa", "ਸਾਡੇ ਇਲਾਕੇ ਵਿੱਚ ਤਿੰਨ ਦਿਨਾਂ ਤੋਂ ਪਾਣੀ ਨਹੀਂ ਆ ਰਿਹਾ।"),
        ("ur", "ہمارے علاقے میں تین دن سے پانی نہیں آ رہا ہے۔"),
        ("or", "ଆମ ଅଞ୍ଚଳରେ ତିନି ଦିନ ହେଲା ପାନୀୟ ଜଳ ଆସୁନାହିଁ।"),
        ("as", "আমাৰ অঞ্চলত তিনি দিন ধৰি পানী সৰবৰাহ নাই।"),
    ]
    for expected_code, text in samples:
        # Deliberately pass a conflicting preferred language to prove independence
        detected, conf, reason = detect_language(text, "en")
        assert detected == expected_code, f"Expected {expected_code}, got {detected} ({reason})"
        assert conf >= 0.65, f"Low confidence for {expected_code}: {conf}"


def test_multilingual_category_classification_and_manual_review(client):
    """Verify meaning-based classification across Tamil, Telugu, Hindi, English & low-confidence review."""
    cases = [
        (
            "tamil_roads",
            "எங்கள் பகுதியில் சாலையில் பெரிய குழிகள் உள்ளன, உடனடியாக சீரமைக்க வேண்டும்.",
            "ta",
            "roads",
            "ROADS",
            False,
        ),
        (
            "tamil_water_supply",
            "எங்கள் தெருவில் மூன்று நாட்களாக குடிநீர் வரவில்லை, தண்ணீர் கடுமையான தட்டுப்பாடு.",
            "ta",
            "water_supply",
            "WATER_SUPPLY",
            False,
        ),
        (
            "telugu_electricity",
            "మా వీధిలో రెండు రోజులుగా విద్యుత్ సరఫరా లేదు, ట్రాన్స్ఫార్మర్ పాడైపోయింది.",
            "te",
            "electricity",
            "ELECTRICITY",
            False,
        ),
        (
            "hindi_sanitation",
            "हमारे इलाके में तीन दिन से कचरा नहीं उठाया गया है और बहुत बदबू आ रही है।",
            "hi",
            "sanitation",
            "SANITATION",
            False,
        ),
        (
            "english_water",
            "No drinking water supply in our locality for three days.",
            "en",
            "water_supply",
            "WATER_SUPPLY",
            False,
        ),
        (
            "ambiguous_low_confidence_manual_review",
            "நன்றி வணக்கம் உங்கள் சேவை பற்றி பேச வேண்டும்.",
            "ta",
            "other",
            "GENERAL_ADMIN",
            True,  # Must flag manual review instead of confidently assigning 'other'
        ),
    ]

    for label, text, exp_lang, exp_cat, exp_dept, exp_manual in cases:
        # Test pre-submission preview (auto language, no dropdown)
        prev = client.post(
            "/api/v1/grievances/preview",
            json={"original_text": text, "locality": "Ameerpet"},
        )
        assert prev.status_code == 200, f"Preview failed for {label}"
        p = prev.json()
        assert p["detected_language"] == exp_lang, f"{label}: lang {p['detected_language']}"
        assert p["predicted_category"] == exp_cat, f"{label}: cat {p['predicted_category']}"
        assert p["recommended_department_code"] == exp_dept, f"{label}: dept {p['recommended_department_code']}"
        assert p["needs_manual_review"] is exp_manual, f"{label}: manual {p['needs_manual_review']}"

        # Test actual submission with default auto language
        sub = client.post(
            "/api/v1/grievances",
            json={
                "citizen_name": f"Citizen {label}",
                "original_text": text,
                "locality": "Ameerpet",
            },
        )
        assert sub.status_code == 201
        d = sub.json()
        assert d["selected_language"] == "auto"
        assert d["detected_language"] == exp_lang
        assert d["predicted_category"] == exp_cat
        assert d["needs_manual_review"] is exp_manual
        assert d["original_text"] == text


def test_voice_status_and_unclear_audio_abstention(client):
    """Verify simplified 3-language voice status (te, hi, en) and abstention on empty audio."""
    st = client.get("/api/v1/voice/status")
    assert st.status_code == 200
    status_data = st.json()
    assert status_data["engine"] == "faster-whisper"
    assert status_data["mode"] == "explicit_language_selection"
    assert status_data["supported_languages"] == ["en", "hi", "te"]

    # Tiny / empty audio must abstain cleanly
    res = client.post(
        "/api/v1/voice/transcribe",
        files={"file": ("empty.webm", b"\x00" * 64, "audio/webm")},
        data={"language": "te"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["is_abstained"] is True
    assert body["status"] == "UNCLEAR_AUDIO"
    assert body["transcript"] == ""
    assert body["language"] == "te"
    assert body["verified"] is False

    # Unsupported language codes must be rejected cleanly
    bad_lang = client.post(
        "/api/v1/voice/transcribe",
        files={"file": ("sample.webm", b"\x01" * 512, "audio/webm")},
        data={"language": "ta"},
    )
    assert bad_lang.status_code == 200
    assert bad_lang.json()["status"] == "UNSUPPORTED_LANGUAGE"
    assert bad_lang.json()["is_abstained"] is True


def test_sixteen_departments_and_full_regression_evaluation(client):
    """Verify all 16 authorities, safeguard rules, dataset CRUD, and real computed metrics."""
    depts = client.get("/api/v1/departments").json()
    codes = {d["code"] for d in depts}
    required_codes = {
        "WATER_SUPPLY",
        "ROADS",
        "ELECTRICITY",
        "SANITATION",
        "DRAINAGE",
        "PUBLIC_HEALTH",
        "STREET_LIGHTING",
        "RAILWAYS",
        "PUBLIC_TRANSPORT",
        "TRAFFIC_POLICE",
        "GOVT_SERVICES",
        "PUBLIC_INFRASTRUCTURE",
        "ENVIRONMENT",
        "PUBLIC_SAFETY",
        "PARKS_RECREATION",
        "GENERAL_ADMIN",
    }
    assert required_codes.issubset(codes)

    # Run full labelled regression dataset (all 14 real-world scenarios x te/hi/en + all 13 languages)
    run_resp = client.post("/api/v1/evaluation/run")
    assert run_resp.status_code == 200
    run = run_resp.json()
    assert run["total_cases"] >= 50
    assert run["voice_tested_count"] == 0
    assert run["voice_success_rate"] is None  # Honest: no fabricated voice score
    assert run["language_accuracy"] == 100.0, f"Lang accuracy: {run['language_accuracy']}"
    assert run["category_accuracy"] >= 95.0, (
        f"Cat accuracy {run['category_accuracy']}% — misses: "
        f"{[(r['case_code'], r['expected_category'], r['predicted_category']) for r in run['results_json'] if not r['category_correct']]}"
    )
    assert run["department_accuracy"] >= 95.0, (
        f"Dept accuracy {run['department_accuracy']}% — misses: "
        f"{[(r['case_code'], r['expected_department_code'], r['recommended_department_code']) for r in run['results_json'] if not r['department_correct']]}"
    )
    assert "confusion_matrix" in run["metrics_json"]
    assert "per_category_accuracy" in run["metrics_json"]
    assert "per_language_accuracy" in run["metrics_json"]

    # Safeguard: railway complaint must NEVER route to municipal roads
    rlw = client.post(
        "/api/v1/evaluation/single",
        json={"text": "Trains stopped skipping our station and railway platform has no shelter."},
    ).json()
    assert rlw["predicted_category"] == "railways"
    assert rlw["recommended_department_code"] == "RAILWAYS"

    # Safeguard: cross-authority overlap retains category & flags manual routing review
    overlap = client.post(
        "/api/v1/evaluation/single",
        json={"text": "Approach road near the railway station is full of deep potholes."},
    ).json()
    assert overlap["predicted_category"] in ("railways", "roads")
    assert overlap["needs_manual_routing_review"] is True

    # Dataset CRUD: add and delete a custom case
    added = client.post(
        "/api/v1/evaluation/cases",
        json={
            "text": "City bus service cancelled on route 225 causing long waits.",
            "expected_language": "en",
            "expected_category": "public_transport",
            "expected_department_code": "PUBLIC_TRANSPORT",
            "notes": "Custom regression test",
        },
    )
    assert added.status_code == 201
    cid = added.json()["id"]
    deleted = client.delete(f"/api/v1/evaluation/cases/{cid}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


def test_batch_voice_analyze_and_authority_separation_audit(client):
    """Verify batch /voice/analyze abstention, mixed-language, multi-sentence, and authority separation."""
    import io
    import math
    import struct
    import wave

    # 1. Voice status confirms explicit 3-language mode
    vs = client.get("/api/v1/voice/status").json()
    assert vs["mode"] == "explicit_language_selection"
    assert vs["supported_languages"] == ["en", "hi", "te"]
    assert vs["max_duration_seconds"] >= 180

    # 2. Empty upload abstains cleanly via /voice/analyze
    empty_res = client.post(
        "/api/v1/voice/analyze",
        files={"file": ("empty.webm", b"", "audio/webm")},
        data={"language": "hi", "locality": "Kukatpally"},
    )
    assert empty_res.status_code == 200
    assert empty_res.json()["status"] == "UNCLEAR_AUDIO"
    assert empty_res.json()["is_abstained"] is True
    assert empty_res.json()["analysis"] is None

    # 3. Real 2s non-speech/noisy WAV runs through faster-whisper small and abstains cleanly
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(
            struct.pack("<" + "h" * 32000, *[int(40 * math.sin(i * 0.15)) for i in range(32000)])
        )
    silent_res = client.post(
        "/api/v1/voice/analyze",
        files={"file": ("silent_tone.wav", buf.getvalue(), "audio/wav")},
        data={"language": "en", "locality": "Ameerpet"},
    )
    assert silent_res.status_code == 200
    sr = silent_res.json()
    assert sr["is_abstained"] is True
    assert sr["status"] == "UNCLEAR_AUDIO"
    assert sr["transcription"]["transcript"] == ""
    assert sr["transcription"]["verified"] is False

    # 4. Mixed Telugu-English code-mixed complaint
    mixed = client.post(
        "/api/v1/grievances/preview",
        json={"original_text": "మా area లో three days నుంచి water supply లేదు."},
    )
    assert mixed.status_code == 200
    m = mixed.json()
    assert m["detected_language"] == "te"
    assert m["predicted_category"] == "water_supply"
    assert m["recommended_department_code"] == "WATER_SUPPLY"

    # 5. Multi-sentence complaint: greeting first, real railway issue in sentence 3
    multi = client.post(
        "/api/v1/grievances/preview",
        json={
            "original_text": (
                "Hello sir, good morning. I am a daily office commuter from our town. "
                "For the past two weeks express trains are not stopping at our railway station "
                "and passengers face severe inconvenience."
            )
        },
    ).json()
    assert multi["predicted_category"] == "railways"
    assert multi["recommended_department_code"] == "RAILWAYS"

    # 6. Priority 4 strict authority separation matrix
    separation = [
        ("Trains skip our railway station every morning.", "railways", "RAILWAYS"),
        ("City buses are not arriving at the bus stand for hours.", "public_transport", "PUBLIC_TRANSPORT"),
        ("Broken traffic signal causing dangerous traffic and wrong side driving.", "traffic_safety", "TRAFFIC_POLICE"),
        ("Cracks on the flyover bridge and retaining wall need engineering repair.", "public_infrastructure", "PUBLIC_INFRASTRUCTURE"),
        ("My ration card and pension application is delayed for months at government office.", "government_services", "GOVT_SERVICES"),
        ("Toxic factory smoke causes severe air pollution in our neighborhood.", "environmental", "ENVIRONMENT"),
        ("Unsafe building collapse hazard and theft risk require police safety patrol.", "public_safety", "PUBLIC_SAFETY"),
        ("Poor maintenance in public park with broken benches and damaged swings.", "parks_public_spaces", "PARKS_RECREATION"),
    ]
    for text, exp_cat, exp_dept in separation:
        out = client.post("/api/v1/grievances/preview", json={"original_text": text}).json()
        assert out["predicted_category"] == exp_cat, f"{text} -> {out['predicted_category']}"
        assert out["recommended_department_code"] == exp_dept, f"{text} -> {out['recommended_department_code']}"

    # 7. Competing authority warning check (environmental + sanitation overlap)
    overlap = client.post(
        "/api/v1/grievances/preview",
        json={"original_text": "Illegal garbage dumping and toxic waste burning causing heavy air pollution."},
    ).json()
    assert overlap["needs_manual_routing_review"] is True
    assert overlap["manual_routing_reason"] is not None

    # 8. Transcript edit before submission: edited text drives final saved category
    edited_sub = client.post(
        "/api/v1/grievances",
        json={
            "citizen_name": "Edit Verifier",
            "original_text": "Express trains stopped halting at our railway station since last week.",
            "input_mode": "voice",
            "spoken_language": "en",
            "spoken_language_probability": 0.94,
            "transcription_language": "en",
            "locality": "Secunderabad",
        },
    )
    assert edited_sub.status_code == 201
    ed = edited_sub.json()
    assert ed["predicted_category"] == "railways"
    assert ed["routing_decisions"][0]["recommended_department"]["code"] == "RAILWAYS"


def test_optional_admin_token_guard(client, monkeypatch):
    """When ADMIN_API_TOKEN is set, admin routing endpoints reject unauthorized calls."""
    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "admin_api_token", "secret-audit-token")

    rules = client.get("/api/v1/routing/rules").json()
    rule_id = rules[0]["id"]

    denied = client.patch(f"/api/v1/routing/rules/{rule_id}", json={"max_weight": 35})
    assert denied.status_code == 401

    allowed = client.patch(
        f"/api/v1/routing/rules/{rule_id}",
        json={"max_weight": 40},
        headers={"X-Admin-Token": "secret-audit-token"},
    )
    assert allowed.status_code == 200


def test_audio_preprocessing_wer_cer_and_voice_eval_apis(client):
    """Verify 16kHz mono normalization, WER/CER/native-script metrics, and honest 13-language report."""
    import io
    import math
    import struct
    import wave

    from app.services.audio_preprocessing import preprocess_audio_to_16k_mono
    from app.services.speech_metrics import check_native_script, compute_cer, compute_wer

    # 1. 48kHz stereo normal-level tone -> resampled to 16kHz mono WITHOUT aggressive boosting
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(48000)
        frames = []
        for i in range(48000):  # 1 second stereo
            val = int(4000 * math.sin(2 * math.pi * 440 * i / 48000))
            frames.append(val)
            frames.append(val)
        wf.writeframes(struct.pack("<" + "h" * len(frames), *frames))
    pcm, diag = preprocess_audio_to_16k_mono(buf.getvalue(), "stereo_48k.wav")
    assert diag["input_sample_rate"] == 48000
    assert diag["input_channels"] == 2
    assert diag["output_sample_rate"] == 16000
    assert diag["normalization_applied"] is False  # Non-destructive on normal levels
    assert diag["decoder"] == "faster_whisper.audio.decode_audio"
    assert diag["is_near_silent"] is False
    assert abs(diag["duration_seconds"] - 1.0) < 0.05
    assert pcm.size >= 15800

    # 1b. Ultra-quiet tone -> untouched pass-through (restored baseline: zero gain mutation)
    qbuf = io.BytesIO()
    with wave.open(qbuf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        qframes = [int(250 * math.sin(2 * math.pi * 440 * i / 16000)) for i in range(16000)]
        wf.writeframes(struct.pack("<" + "h" * len(qframes), *qframes))
    _, qdiag = preprocess_audio_to_16k_mono(qbuf.getvalue(), "quiet.wav")
    assert qdiag["normalization_applied"] is False
    assert qdiag["gain_db"] == 0.0

    # 2. Exact silence detected early (avoids wasting Whisper CPU inference)
    sbuf = io.BytesIO()
    with wave.open(sbuf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(struct.pack("<" + "h" * 16000, *([0] * 16000)))
    _, sdiag = preprocess_audio_to_16k_mono(sbuf.getvalue(), "silence.wav")
    assert sdiag["is_near_silent"] is True

    # 3. Deterministic WER / CER / native-script checks
    assert compute_wer("no water supply today", "no water supply today") == 0.0
    assert compute_wer("no water supply today", "no water today") == 0.25
    assert compute_cer("water", "watr") == 0.2
    assert check_native_script("ta", "எங்கள் பகுதியில் குடிநீர் வரவில்லை") is True
    assert check_native_script("ta", "No water supply in our area") is False
    assert check_native_script("ur", "ہمارے علاقے میں پانی نہیں") is True

    # 4. Capabilities & manifest APIs reflect 13 languages and Odia limitation honestly
    caps = client.get("/api/v1/voice-eval/capabilities").json()
    assert len(caps["languages"]) == 13
    odia = next(l for l in caps["languages"] if l["code"] == "or")
    assert odia["whisper_tokenizer_support"] is False
    assert len(caps["model_comparison"]) >= 4

    manifest = client.get("/api/v1/voice-eval/manifest").json()
    assert manifest["total_slots"] >= 18

    # 5. Evaluate real silent WAV (must abstain cleanly)
    eval_res = client.post(
        "/api/v1/voice-eval/evaluate",
        files={"file": ("silence.wav", sbuf.getvalue(), "audio/wav")},
        data={
            "reference_language": "ta",
            "reference_transcript": "எங்கள் பகுதியில் குடிநீர் வரவில்லை",
            "condition_tag": "quiet",
        },
    )
    assert eval_res.status_code == 200
    er = eval_res.json()
    assert er["is_abstained"] is True
    rec_id = er["id"]

    # 6. Report marks un-evaluated languages honestly as NOT YET EVALUATED and Odia as UNSUPPORTED
    rep = client.get("/api/v1/voice-eval/report").json()
    assert rep["total_real_voice_samples"] == 1
    by_code = {p["code"]: p for p in rep["per_language"]}
    assert by_code["or"]["status"] == "UNSUPPORTED BY WHISPER"
    assert by_code["te"]["status"] == "NOT YET EVALUATED"
    assert by_code["ta"]["status"] == "EVALUATED"
    assert by_code["ta"]["unclear_audio_rate"] == 100.0

    # Clean up test record
    assert client.delete(f"/api/v1/voice-eval/results/{rec_id}").status_code == 200


def test_three_language_voice_passes_exact_code_to_whisper(client, monkeypatch):
    """Verify te, hi, and en are passed directly to Faster-Whisper with zero auto-detection."""
    import os
    import tempfile
    import av
    import numpy as np
    from app.services import speech_to_text as stt

    # 1. Real PyAV WebM/Opus 48kHz mono decode fidelity stays intact
    sr = 48000
    dur = 1.5
    t = np.arange(int(sr * dur), dtype=np.float32) / sr
    sig = (0.16 * np.sin(2 * np.pi * 220 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 3.0 * t))).astype(np.float32)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as f:
            tmp_path = f.name
        with av.open(tmp_path, mode="w", format="webm") as c:
            s = c.add_stream("libopus", rate=sr)
            s.layout = "mono"
            for i in range(0, len(sig) - 960, 960):
                fr = av.AudioFrame.from_ndarray(sig[i : i + 960].reshape(1, -1), format="fltp", layout="mono")
                fr.sample_rate = sr
                for pkt in s.encode(fr):
                    c.mux(pkt)
            for pkt in s.encode(None):
                c.mux(pkt)
        webm_bytes = open(tmp_path, "rb").read()
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)

    # 2. Assert EXACT language code reaches Faster-Whisper for te, hi, and en
    calls = []

    class DummySeg:
        def __init__(self, text, avg_logprob=-0.25, no_speech_prob=0.05, compression_ratio=1.1):
            self.text = text
            self.avg_logprob = avg_logprob
            self.no_speech_prob = no_speech_prob
            self.compression_ratio = compression_ratio

    class DummyInfo:
        duration_after_vad = 1.2

    samples = {
        "te": "మా ప్రాంతంలో డ్రైనేజీ లీక్ అవుతోంది.",
        "hi": "हमारे इलाके में नाली लीक हो रही है।",
        "en": "There is a drainage leak in our area.",
    }

    class DummyModel:
        def transcribe(self, _audio, **kwargs):
            calls.append(kwargs)
            return iter([DummySeg(samples[kwargs["language"]])]), DummyInfo()

    monkeypatch.setattr(stt, "is_faster_whisper_installed", lambda: True)
    monkeypatch.setattr(stt, "_load_model", lambda _name: DummyModel())

    for code, expected_text in samples.items():
        resp = client.post(
            "/api/v1/voice/analyze",
            files={"file": (f"{code}.webm", webm_bytes, "audio/webm")},
            data={"language": code, "locality": "Kukatpally"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "OK"
        assert body["is_abstained"] is False
        assert body["transcription"]["language"] == code
        assert body["transcription"]["transcript"] == expected_text
        assert body["transcription"]["verified"] is False
        assert body["transcription"]["language_warning"] is None
        assert body["analysis"]["predicted_category"] == "drainage"
        assert body["analysis"]["recommended_department_code"] == "DRAINAGE"

    assert [c["language"] for c in calls] == ["te", "hi", "en"]
    assert all(c["task"] == "transcribe" for c in calls)
    assert all(c["language"] is not None for c in calls)
    assert all(c["beam_size"] == 5 for c in calls)
    assert all(c["best_of"] == 5 for c in calls)
    assert all(c["patience"] == 1.0 for c in calls)
    assert all(c["temperature"] == [0.0, 0.2] for c in calls)
    assert all(c["no_repeat_ngram_size"] == 3 for c in calls)
    assert all(c["condition_on_previous_text"] is False for c in calls)
    assert all(c["vad_parameters"] == {"min_silence_duration_ms": 700, "speech_pad_ms": 400} for c in calls)

    # Verify word-level diff metrics helper
    from app.services.speech_metrics import compute_word_diff

    diff = compute_word_diff(
        "there is a drainage leak in our area",
        "there is drainage pipe in our area",
    )
    assert diff["correct_words"] == ["there", "is", "drainage", "in", "our", "area"]
    assert diff["missing_words"] == ["a"]
    assert diff["substituted_words"] == [{"expected": "leak", "actual": "pipe"}]
    assert diff["wer"] == 0.25

    # 3. Unsupported languages rejected cleanly without calling Whisper
    before = len(calls)
    for bad in ("ta", "ur", "kn", "ml", "or", "auto", ""):
        r = client.post(
            "/api/v1/voice/transcribe",
            files={"file": ("test.webm", webm_bytes, "audio/webm")},
            data={"language": bad},
        )
        assert r.status_code == 200
        assert r.json()["status"] == "UNSUPPORTED_LANGUAGE"
        assert r.json()["is_abstained"] is True
    assert len(calls) == before

    # 4. Script mismatch gives an honest warning and never marks transcript verified
    class WrongScriptModel:
        def transcribe(self, _audio, **kwargs):
            return iter([DummySeg("हमारे इलाके में नाली लीक हो रही है।")]), DummyInfo()

    monkeypatch.setattr(stt, "_load_model", lambda _name: WrongScriptModel())
    warn_res = client.post(
        "/api/v1/voice/transcribe",
        files={"file": ("te_wrong_script.webm", webm_bytes, "audio/webm")},
        data={"language": "te"},
    ).json()
    assert warn_res["status"] == "OK"
    assert warn_res["language"] == "te"
    assert warn_res["verified"] is False
    assert warn_res["language_warning"] is not None
    assert "telugu" in warn_res["language_warning"].lower()

    # 5. Simple no-VAD retry rescues audible audio when VAD returns 0 segments
    attempt = {"n": 0}

    class VadDropThenRecoverModel:
        def transcribe(self, _audio, **kwargs):
            attempt["n"] += 1
            if kwargs.get("vad_filter") is True:
                return iter([]), DummyInfo()
            return iter([DummySeg("There is a drainage leak in our area.")]), DummyInfo()

    monkeypatch.setattr(stt, "_load_model", lambda _name: VadDropThenRecoverModel())
    retry_res = client.post(
        "/api/v1/voice/transcribe",
        files={"file": ("en_vad_retry.webm", webm_bytes, "audio/webm")},
        data={"language": "en"},
    ).json()
    assert attempt["n"] == 2
    assert retry_res["status"] == "OK"
    assert retry_res["language"] == "en"
    assert retry_res["transcript"] == "There is a drainage leak in our area."
    assert retry_res["verified"] is False



def test_n8n_forwarding_email_acknowledgement_and_powerbi_exports(client, monkeypatch):
    """End-to-end verification of n8n forwarding, SMTP citizen email, dept ack tracking, and Power BI exports."""
    import json as _json
    import httpx as _httpx
    import smtplib as _smtplib
    from app.config import get_settings
    from app.services.webhook_service import sign_payload

    settings = get_settings()
    orig_webhook_url = settings.n8n_webhook_url
    orig_webhook_secret = settings.n8n_webhook_secret
    orig_email_enabled = settings.email_enabled
    orig_smtp_host = settings.smtp_host
    orig_smtp_from = settings.smtp_from_email

    captured_webhook = {}
    captured_emails = []

    class DummyResp:
        status_code = 200
        text = '{"received": true}'

    class DummyClient:
        def __init__(self, timeout=8.0):
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, content, headers):
            captured_webhook["url"] = url
            captured_webhook["content"] = content
            captured_webhook["headers"] = headers
            return DummyResp()

    class DummySMTP:
        def __init__(self, host, port, timeout=10.0):
            self.host = host
            self.port = port

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def ehlo(self):
            pass

        def starttls(self):
            pass

        def login(self, user, pwd):
            pass

        def send_message(self, msg):
            captured_emails.append(msg)

    try:
        # 1. Submit grievance WITH citizen email
        create_res = client.post(
            "/api/v1/grievances",
            json={
                "citizen_name": "Anjali Rao",
                "citizen_contact": "anjali.rao@example.com",
                "original_text": "Major drainage leak and sewage overflow near Banjara Hills school.",
                "selected_language": "en",
                "input_mode": "text",
                "locality": "Banjara Hills",
                "ward": "Ward 93",
                "duration_hours": 36,
            },
        )
        assert create_res.status_code == 201
        created = create_res.json()
        gid = created["id"]
        tid = created["tracking_id"]
        dec_id = created["routing_decisions"][0]["id"]
        assert created["forwarding_status"] == "NOT_APPROVED"
        assert created["acknowledgement_status"] == "NOT_FORWARDED"
        assert created["has_citizen_email"] is True

        # Cannot forward or acknowledge before admin approval
        assert client.post(f"/api/v1/grievances/{gid}/forward").status_code == 400
        assert (
            client.post(
                f"/api/v1/grievances/{gid}/acknowledge",
                json={"acknowledged_by": "Admin"},
            ).status_code
            == 400
        )

        # 2. Configure live n8n webhook + SMTP email (mocked network transports)
        settings.n8n_webhook_url = "https://n8n.local.test/webhook/grievance360"
        settings.n8n_webhook_secret = "test_hmac_secret_123"
        settings.email_enabled = True
        settings.smtp_host = "smtp.local.test"
        settings.smtp_from_email = "noreply@grievance360.test"
        monkeypatch.setattr(_httpx, "Client", DummyClient)
        monkeypatch.setattr(_smtplib, "SMTP", DummySMTP)

        # 3. Admin approves routing -> triggers citizen email + signed n8n webhook
        approve_res = client.post(
            f"/api/v1/routing/decisions/{dec_id}/review",
            json={
                "action": "APPROVE",
                "reviewed_by": "Commissioner Test",
                "admin_notes": "Dispatch drainage crew promptly.",
            },
        )
        assert approve_res.status_code == 200
        approved = approve_res.json()
        assert approved["status"] == "ASSIGNED"
        assert approved["forwarding_status"] == "FORWARDED"
        assert approved["acknowledgement_status"] == "PENDING_ACK"
        assert approved["citizen_email_status"] == "SENT"
        assert approved["latest_webhook_status"] == "DELIVERED"

        # Verify webhook payload + HMAC-SHA256 signature
        assert captured_webhook["url"] == "https://n8n.local.test/webhook/grievance360"
        raw_payload = captured_webhook["content"]
        expected_sig = sign_payload(raw_payload, "test_hmac_secret_123")
        assert captured_webhook["headers"]["X-Grievance360-Signature"] == expected_sig
        parsed = _json.loads(raw_payload.decode("utf-8"))
        assert parsed["grievance"]["tracking_id"] == tid
        assert parsed["grievance"]["citizen_email"] == "anjali.rao@example.com"
        assert parsed["routing"]["department_contact_email"] is not None
        assert parsed["callbacks"]["acknowledgement_url"].endswith("/integrations/n8n/acknowledge")

        # Verify SMTP email content
        assert len(captured_emails) == 1
        assert captured_emails[0]["To"] == "anjali.rao@example.com"
        assert tid in captured_emails[0]["Subject"]

        # 4. n8n callback rejects bad signature when secret is configured
        bad_cb = client.post(
            "/api/v1/integrations/n8n/acknowledge",
            json={"tracking_id": tid, "status": "ACKNOWLEDGED"},
            headers={"X-Grievance360-Signature": "sha256=deadbeef"},
        )
        assert bad_cb.status_code == 401

        # 5. n8n callback with valid HMAC records department acknowledgement
        cb_body = _json.dumps(
            {
                "tracking_id": tid,
                "status": "ACKNOWLEDGED",
                "acknowledged_by": "Drainage Desk (n8n)",
                "department_reference": "DRN-ACK-77",
                "note": "Work order queued.",
            }
        ).encode("utf-8")
        cb_sig = sign_payload(cb_body, "test_hmac_secret_123")
        good_cb = client.post(
            "/api/v1/integrations/n8n/acknowledge",
            content=cb_body,
            headers={"Content-Type": "application/json", "X-Grievance360-Signature": cb_sig},
        )
        assert good_cb.status_code == 200
        cb_json = good_cb.json()
        assert cb_json["forwarding_status"] == "ACKNOWLEDGED"
        assert cb_json["acknowledgement_status"] == "ACKNOWLEDGED"

        # 6. Manual retry forward & citizen email resend work cleanly
        fwd_retry = client.post(f"/api/v1/grievances/{gid}/forward")
        assert fwd_retry.status_code == 200
        assert len(fwd_retry.json()["webhook_deliveries"]) == 2
        assert fwd_retry.json()["acknowledgement_status"] == "ACKNOWLEDGED"
        assert fwd_retry.json()["department_reference"] == "DRN-ACK-77"

        notify_retry = client.post(
            f"/api/v1/grievances/{gid}/notify-citizen",
            json={"actor_name": "Commissioner Test"},
        )
        assert notify_retry.status_code == 200
        assert notify_retry.json()["citizen_email_status"] == "SENT"
        assert len(captured_emails) == 2

        # 7. Integrations status & Governance KPIs reflect live forwarding/ack/email counts
        ig = client.get("/api/v1/integrations/status").json()
        assert ig["n8n_webhook"]["configured"] is True
        assert ig["email_notifications"]["configured"] is True
        assert ig["n8n_webhook"]["counts"]["acknowledged"] >= 1
        assert "/api/v1/export/grievances.csv" in ig["power_bi_read_apis"]["csv_endpoints"]

        metrics = client.get("/api/v1/governance/metrics").json()
        assert metrics["kpis"]["acknowledged_complaints"] >= 1
        assert metrics["kpis"]["forwarded_complaints"] >= 1
        assert metrics["kpis"]["citizen_emails_sent"] >= 1

        # 8. Power BI JSON & CSV export endpoints contain actual record & forwarding fields
        j_exp = client.get("/api/v1/export/grievances").json()
        assert j_exp["schema_version"] == "1.1"
        matched = [r for r in j_exp["records"] if r["tracking_id"] == tid]
        assert len(matched) == 1
        assert matched[0]["forwarding_status"] == "ACKNOWLEDGED"
        assert matched[0]["acknowledgement_status"] == "ACKNOWLEDGED"
        assert matched[0]["department_reference"] == "DRN-ACK-77"
        assert matched[0]["citizen_email_status"] == "SENT"

        for csv_path in (
            "/api/v1/export/grievances.csv",
            "/api/v1/export/resolutions.csv",
            "/api/v1/export/forwarding.csv",
        ):
            r = client.get(csv_path)
            assert r.status_code == 200
            assert "text/csv" in r.headers["content-type"]
            assert "tracking_id" in r.text
            if csv_path in ("/api/v1/export/grievances.csv", "/api/v1/export/forwarding.csv"):
                assert tid in r.text
                assert "ACKNOWLEDGED" in r.text
                assert "DRN-ACK-77" in r.text
    finally:
        settings.n8n_webhook_url = orig_webhook_url
        settings.n8n_webhook_secret = orig_webhook_secret
        settings.email_enabled = orig_email_enabled
        settings.smtp_host = orig_smtp_host
        settings.smtp_from_email = orig_smtp_from
