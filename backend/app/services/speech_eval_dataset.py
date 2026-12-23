"""Separate 13-language speech evaluation blueprint & model comparison matrix.

IMPORTANT: This manifest defines structured recording scenarios for REAL human
voice evaluation. It does NOT contain fabricated WER/CER numbers or claim any
language is evaluated before real recorded audio is actually tested.
"""

from __future__ import annotations

from typing import Any

# Factual comparison of local/offline multilingual STT alternatives for Indian languages
MODEL_COMPARISON_MATRIX: list[dict[str, Any]] = [
    {
        "model": "faster-whisper small (CTranslate2 int8) [CURRENT DEFAULT]",
        "indian_language_support": "12/13 (Odia `or` NOT supported in tokenizer)",
        "relative_accuracy": "Good on EN/HI; moderate on TA/TE/BN/MR/UR/GU; weaker on AS/PA/KN/ML",
        "ram_cpu_requirements": "~2–3 GB RAM, CPU int8 (runs smoothly on 8+ cores, no GPU needed)",
        "speed_short_clip_cpu": "~2–6 sec for 5–10s clip",
        "offline_capable": True,
        "disk_size": "~466 MB",
        "deployment_complexity": "Low (already installed & cached locally)",
        "paid_api": False,
        "status": "ACTIVE_DEFAULT",
    },
    {
        "model": "faster-whisper medium (CTranslate2 int8)",
        "indian_language_support": "12/13 (Odia `or` NOT supported)",
        "relative_accuracy": "Noticeably stronger on TA/TE/KN/ML/MR/BN/PA/AS than small",
        "ram_cpu_requirements": "~5 GB RAM, CPU int8",
        "speed_short_clip_cpu": "~8–20 sec for 5–10s clip",
        "offline_capable": True,
        "disk_size": "~1.5 GB",
        "deployment_complexity": "Low (same library; configure WHISPER_FALLBACK_MODEL_SIZE=medium once downloaded)",
        "paid_api": False,
        "status": "OPTIONAL_LOCAL_FALLBACK",
    },
    {
        "model": "faster-whisper large-v3-turbo / large-v3",
        "indian_language_support": "12/13 (Odia `or` NOT supported in standard Whisper)",
        "relative_accuracy": "Highest Whisper Indic accuracy & code-mixing resilience",
        "ram_cpu_requirements": "6–10 GB RAM (GPU strongly recommended; slow on CPU)",
        "speed_short_clip_cpu": "~25–60+ sec on CPU (~1–3s on GPU)",
        "offline_capable": True,
        "disk_size": "~1.6–3.1 GB",
        "deployment_complexity": "Medium (best on CUDA GPU)",
        "paid_api": False,
        "status": "RECOMMENDED_IF_GPU_AVAILABLE",
    },
    {
        "model": "AI4Bharat IndicConformer / IndicWhisper (specialized Indic ASR)",
        "indian_language_support": "Up to 22 scheduled Indian languages including Odia (`or`)",
        "relative_accuracy": "Strongest on regional Indian accents, Telugu/Tamil/Kannada/Malayalam & Odia",
        "ram_cpu_requirements": "4–8 GB RAM (PyTorch/ONNX runtime required)",
        "speed_short_clip_cpu": "Moderate on CPU (faster with ONNX/GPU)",
        "offline_capable": True,
        "disk_size": "~0.5–1.5 GB per model pack",
        "deployment_complexity": "High (separate PyTorch/NeMo or ONNX pipeline; not installed here)",
        "paid_api": False,
        "status": "FUTURE_ODIA_AND_INDIC_UPGRADE",
    },
]

# Practical capability tier audit for each of our 13 platform languages on faster-whisper small
LANGUAGE_CAPABILITY_AUDIT: list[dict[str, Any]] = [
    {"code": "en", "name": "English", "whisper_tokenizer_support": True, "expected_tier_on_small": "strong", "native_script_note": "Latin script; strong across Indian English accents."},
    {"code": "hi", "name": "Hindi", "whisper_tokenizer_support": True, "expected_tier_on_small": "strong", "native_script_note": "Devanagari script; strongest Indic language in Whisper small."},
    {"code": "ta", "name": "Tamil", "whisper_tokenizer_support": True, "expected_tier_on_small": "moderate", "native_script_note": "Tamil script; may confuse colloquial/fast speech or code-mixing with English."},
    {"code": "te", "name": "Telugu", "whisper_tokenizer_support": True, "expected_tier_on_small": "moderate", "native_script_note": "Telugu script; benefits from clear audio & 16kHz normalization; regional dialects harder."},
    {"code": "bn", "name": "Bengali", "whisper_tokenizer_support": True, "expected_tier_on_small": "moderate", "native_script_note": "Bengali-Assamese script; occasional confusion with Assamese on short clips."},
    {"code": "mr", "name": "Marathi", "whisper_tokenizer_support": True, "expected_tier_on_small": "moderate", "native_script_note": "Devanagari script; may be labeled as Hindi (`hi`) on short/ambiguous phrases."},
    {"code": "ur", "name": "Urdu", "whisper_tokenizer_support": True, "expected_tier_on_small": "moderate", "native_script_note": "Nastaliq/Arabic script; acoustically close to Hindi — Whisper sometimes outputs Devanagari."},
    {"code": "gu", "name": "Gujarati", "whisper_tokenizer_support": True, "expected_tier_on_small": "moderate_low", "native_script_note": "Gujarati script; accuracy degrades faster with background noise."},
    {"code": "kn", "name": "Kannada", "whisper_tokenizer_support": True, "expected_tier_on_small": "moderate_low", "native_script_note": "Kannada script; medium/IndicWhisper recommended if WER is high."},
    {"code": "ml", "name": "Malayalam", "whisper_tokenizer_support": True, "expected_tier_on_small": "moderate_low", "native_script_note": "Malayalam script; agglutinative morphology raises WER on small."},
    {"code": "pa", "name": "Punjabi", "whisper_tokenizer_support": True, "expected_tier_on_small": "low", "native_script_note": "Gurmukhi script; low resource in Whisper small — verify real recordings carefully."},
    {"code": "as", "name": "Assamese", "whisper_tokenizer_support": True, "expected_tier_on_small": "low", "native_script_note": "Bengali-Assamese script; often misdetected as Bengali (`bn`)."},
    {"code": "or", "name": "Odia", "whisper_tokenizer_support": False, "expected_tier_on_small": "unsupported", "native_script_note": "UNSUPPORTED: `or` is NOT in Whisper's 100-language tokenizer. Use typed input or integrate AI4Bharat IndicConformer/IndicWhisper."},
]

# Structured 13-language speech evaluation blueprint (reference-only slots — NO fabricated transcripts/results!)
SPEECH_EVAL_MANIFEST: list[dict[str, Any]] = [
    {"slot_id": "SP-EN-01", "language": "en", "scenario": "short_complaint", "category": "water_supply", "department": "WATER_SUPPLY", "condition": "quiet", "speaker_note": "Speaker A — Indian English", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-EN-02", "language": "en", "scenario": "long_with_pauses", "category": "railways", "department": "RAILWAYS", "condition": "natural_pauses", "speaker_note": "Speaker B — Multi-sentence train halt issue", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-TE-01", "language": "te", "scenario": "short_complaint", "category": "roads", "department": "ROADS", "condition": "quiet", "speaker_note": "Speaker A — Telangana Telugu accent", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-TE-02", "language": "te", "scenario": "code_mixed", "category": "water_supply", "department": "WATER_SUPPLY", "condition": "background_noise", "speaker_note": "Speaker B — Telugu + English code-mix", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-TE-03", "language": "te", "scenario": "long_with_pauses", "category": "electricity", "department": "ELECTRICITY", "condition": "natural_pauses", "speaker_note": "Speaker C — Coastal Andhra accent", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-HI-01", "language": "hi", "scenario": "short_complaint", "category": "sanitation", "department": "SANITATION", "condition": "quiet", "speaker_note": "Speaker A — Standard Hindi", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-HI-02", "language": "hi", "scenario": "background_noise", "category": "traffic_safety", "department": "TRAFFIC_POLICE", "condition": "street_noise", "speaker_note": "Speaker B — Street noise recording", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-TA-01", "language": "ta", "scenario": "short_complaint", "category": "water_supply", "department": "WATER_SUPPLY", "condition": "quiet", "speaker_note": "Speaker A — Chennai Tamil", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-TA-02", "language": "ta", "scenario": "long_with_pauses", "category": "roads", "department": "ROADS", "condition": "natural_pauses", "speaker_note": "Speaker B — Madurai/regional accent", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-KN-01", "language": "kn", "scenario": "short_complaint", "category": "drainage", "department": "DRAINAGE", "condition": "quiet", "speaker_note": "Speaker A — Bengaluru Kannada", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-ML-01", "language": "ml", "scenario": "short_complaint", "category": "public_health", "department": "PUBLIC_HEALTH", "condition": "quiet", "speaker_note": "Speaker A — Malayalam", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-MR-01", "language": "mr", "scenario": "similar_sounding_hi_mr", "category": "street_lighting", "department": "STREET_LIGHTING", "condition": "quiet", "speaker_note": "Verify Marathi vs Hindi disambiguation", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-BN-01", "language": "bn", "scenario": "similar_sounding_bn_as", "category": "public_transport", "department": "PUBLIC_TRANSPORT", "condition": "quiet", "speaker_note": "Verify Bengali vs Assamese disambiguation", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-GU-01", "language": "gu", "scenario": "short_complaint", "category": "government_services", "department": "GOVT_SERVICES", "condition": "quiet", "speaker_note": "Speaker A — Gujarati", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-PA-01", "language": "pa", "scenario": "short_complaint", "category": "roads", "department": "ROADS", "condition": "quiet", "speaker_note": "Speaker A — Punjabi", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-UR-01", "language": "ur", "scenario": "similar_sounding_hi_ur", "category": "sanitation", "department": "SANITATION", "condition": "quiet", "speaker_note": "Check Nastaliq vs Devanagari script output", "audio_status": "NEEDS_REAL_RECORDING"},
    {"slot_id": "SP-OR-01", "language": "or", "scenario": "unsupported_language_check", "category": "water_supply", "department": "WATER_SUPPLY", "condition": "quiet", "speaker_note": "Expected: UNSUPPORTED by Whisper tokenizer", "audio_status": "UNSUPPORTED_BY_WHISPER"},
    {"slot_id": "SP-AS-01", "language": "as", "scenario": "similar_sounding_bn_as", "category": "public_transport", "department": "PUBLIC_TRANSPORT", "condition": "quiet", "speaker_note": "Verify Assamese vs Bengali detection", "audio_status": "NEEDS_REAL_RECORDING"},
]
