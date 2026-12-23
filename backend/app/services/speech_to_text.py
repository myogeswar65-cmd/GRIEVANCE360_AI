"""Simplified Local Speech-to-Text Service using faster-whisper.

Supports ONLY three explicitly selected languages:
- Telugu (te)
- Hindi (hi)
- English (en)

Workflow:
- Citizen explicitly selects `te`, `hi`, or `en` before recording/uploading.
- The selected language code is passed directly to `faster-whisper` (`language=code`,
  `task="transcribe"`). Automatic language detection is NOT run.
- Returns the transcript, selected language, and simple status.
- Never falsely labels a transcript as verified — citizens always review and edit before submitting.
"""

from __future__ import annotations

import logging
import os
import re
import threading
from typing import Any, Optional

from app.config import get_settings
from app.services.audio_preprocessing import preprocess_audio_to_16k_mono
from app.services.speech_metrics import check_native_script

logger = logging.getLogger(__name__)

SUPPORTED_VOICE_LANGUAGES: dict[str, str] = {
    "te": "Telugu",
    "hi": "Hindi",
    "en": "English",
}

# Known Whisper silence/outro hallucination phrases
_HALLUCINATION_PATTERNS = [
    r"\bthank you for watching\b",
    r"\bthanks for watching\b",
    r"\bplease subscribe\b",
    r"\blike and subscribe\b",
    r"सब्सक्राइब",
    r"लाइक और शेयर",
    r"देखने के लिए धन्यवाद",
    r"ఛానెల్.*సబ్‌స్క్రైబ్",
]

_MODEL_LOCK = threading.Lock()
_MODEL_CACHE: dict[str, Any] = {}
_LAST_LOAD_ERROR: Optional[str] = None


def is_faster_whisper_installed() -> bool:
    try:
        import faster_whisper  # noqa: F401

        return True
    except ImportError:
        return False


def normalize_voice_language(language: Optional[str]) -> Optional[str]:
    """Return normalized code (`te`, `hi`, or `en`) or None if unsupported/missing."""
    if not language:
        return None
    code = language.strip().lower().split("-")[0]
    return code if code in SUPPORTED_VOICE_LANGUAGES else None


def _detect_hallucination(text: str, compression_ratio: Optional[float]) -> Optional[str]:
    if not text:
        return None
    if compression_ratio is not None and compression_ratio > 2.3:
        return "Excessive repetition detected in audio."
    lower = text.lower()
    for pat in _HALLUCINATION_PATTERNS:
        if re.search(pat, lower):
            return "Background noise or silence produced a non-speech phrase."
    words = lower.split()
    if len(words) >= 6 and (len(set(words)) / len(words)) < 0.35:
        return "Transcript contains excessive repetition."
    return None


def _load_model(model_name: str) -> Any:
    global _LAST_LOAD_ERROR
    if model_name in _MODEL_CACHE:
        return _MODEL_CACHE[model_name]

    with _MODEL_LOCK:
        if model_name in _MODEL_CACHE:
            return _MODEL_CACHE[model_name]
        try:
            from faster_whisper import WhisperModel

            settings = get_settings()
            logger.info(
                "Loading faster-whisper model '%s' on %s (%s)...",
                model_name,
                settings.whisper_device,
                settings.whisper_compute_type,
            )
            model = WhisperModel(
                model_name,
                device=settings.whisper_device,
                compute_type=settings.whisper_compute_type,
                cpu_threads=min(8, os.cpu_count() or 4),
            )
            _MODEL_CACHE[model_name] = model
            _LAST_LOAD_ERROR = None
            return model
        except Exception as exc:
            _LAST_LOAD_ERROR = str(exc)
            raise


def get_stt_status() -> dict[str, Any]:
    settings = get_settings()
    installed = is_faster_whisper_installed()
    model_name = settings.whisper_model_size
    return {
        "engine": "faster-whisper",
        "installed": installed,
        "model_size": model_name,
        "device": settings.whisper_device,
        "compute_type": settings.whisper_compute_type,
        "model_loaded": model_name in _MODEL_CACHE,
        "mode": "explicit_language_selection",
        "supported_languages": sorted(SUPPORTED_VOICE_LANGUAGES.keys()),
        "supported_language_names": SUPPORTED_VOICE_LANGUAGES,
        "last_error": _LAST_LOAD_ERROR,
        "install_instructions": (
            "python -m pip install faster-whisper" if not installed else None
        ),
    }


def _error_response(
    status: str,
    reason: str,
    engine: str,
    language: Optional[str] = None,
    duration_sec: float = 0.0,
) -> dict[str, Any]:
    lang_name = SUPPORTED_VOICE_LANGUAGES.get(language or "")
    return {
        "status": status,
        "is_abstained": True,
        "abstention_reason": reason,
        "transcript": "",
        "language": language,
        "language_name": lang_name,
        "spoken_language": language,
        "spoken_language_name": lang_name,
        "transcription_language": language,
        "duration_seconds": duration_sec,
        "avg_logprob": None,
        "max_no_speech_prob": None,
        "verified": False,
        "language_warning": None,
        "engine": engine,
    }


def _run_transcribe(
    model_name: str,
    audio_pcm: Any,
    language: str,
    use_vad: bool = True,
) -> dict[str, Any]:
    """Run faster-whisper directly with the explicitly selected language code.

    Decoding settings tuned to reduce random word substitutions & repetition loops on
    Telugu, Hindi, and English without distorting the original audio waveform:
    - `beam_size=5`, `best_of=5`, `patience=1.0`: deterministic beam search.
    - `temperature=[0.0, 0.2]`: avoids high-temperature random sampling (0.4–1.0), which
      frequently substitutes wrong words on low-resource Telugu/Hindi segments.
    - `no_repeat_ngram_size=3`: suppresses short looping repetitions cleanly.
    - `condition_on_previous_text=False`: prevents error propagation across segments.
    - `vad_parameters={"min_silence_duration_ms": 700, "speech_pad_ms": 400}`: avoids slicing
      brief mid-sentence pauses inside natural Telugu/Hindi complaints (previous 400ms was
      5x tighter than Silero's 2000ms default).
    """
    model = _load_model(model_name)
    kwargs: dict[str, Any] = {
        "language": language,
        "task": "transcribe",
        "beam_size": 5,
        "best_of": 5,
        "patience": 1.0,
        "temperature": [0.0, 0.2],
        "no_repeat_ngram_size": 3,
        "condition_on_previous_text": False,
        "vad_filter": use_vad,
    }
    if use_vad:
        kwargs["vad_parameters"] = {
            "min_silence_duration_ms": 700,
            "speech_pad_ms": 400,
        }

    segments_iter, info = model.transcribe(audio_pcm, **kwargs)
    segments = list(segments_iter)
    transcript = " ".join(
        seg.text.strip() for seg in segments if seg.text and seg.text.strip()
    ).strip()
    avg_logprob = (
        round(sum(float(getattr(s, "avg_logprob", -1.0)) for s in segments) / len(segments), 3)
        if segments
        else None
    )
    max_no_speech = (
        round(max(float(getattr(s, "no_speech_prob", 0.0)) for s in segments), 3)
        if segments
        else None
    )
    max_compression = (
        round(max(float(getattr(s, "compression_ratio", 0.0)) for s in segments), 3)
        if segments
        else None
    )
    return {
        "transcript": transcript,
        "segment_count": len(segments),
        "avg_logprob": avg_logprob,
        "max_no_speech_prob": max_no_speech,
        "max_compression_ratio": max_compression,
        "duration_after_vad": round(float(getattr(info, "duration_after_vad", 0.0) or 0.0), 2),
        "used_vad": use_vad,
    }


def transcribe_audio_bytes(
    audio_bytes: bytes,
    filename: str = "recording.webm",
    language: Optional[str] = None,
) -> dict[str, Any]:
    """Transcribe audio directly in the explicitly selected language (`te`, `hi`, or `en`)."""
    settings = get_settings()
    model_name = settings.whisper_model_size
    engine_label = f"faster-whisper ({model_name})"

    lang_code = normalize_voice_language(language)
    if lang_code is None:
        return _error_response(
            status="UNSUPPORTED_LANGUAGE",
            reason="Please select a supported voice language: Telugu (te), Hindi (hi), or English (en).",
            engine=engine_label,
        )

    if not audio_bytes or len(audio_bytes) < 256:
        return _error_response(
            status="UNCLEAR_AUDIO",
            reason="Recording is empty or too short. Please record your complaint again or type it below.",
            engine=engine_label,
            language=lang_code,
        )

    if not is_faster_whisper_installed():
        return _error_response(
            status="STT_ENGINE_UNAVAILABLE",
            reason="Speech-to-text engine (faster-whisper) is not installed on the backend.",
            engine="faster-whisper (not installed)",
            language=lang_code,
        )

    try:
        audio_pcm, diagnostics = preprocess_audio_to_16k_mono(audio_bytes, filename)
    except Exception as exc:
        logger.exception("Audio decoding failed")
        return _error_response(
            status="TRANSCRIPTION_ERROR",
            reason=f"Could not read the audio file ({exc}). Please try WebM, WAV, MP3, Ogg, or M4A.",
            engine=engine_label,
            language=lang_code,
        )

    duration_sec = diagnostics["duration_seconds"]
    if duration_sec > settings.whisper_max_duration_seconds:
        return _error_response(
            status="AUDIO_TOO_LONG",
            reason=f"Recording ({duration_sec:.0f}s) exceeds the {int(settings.whisper_max_duration_seconds)}s limit. Please record a shorter complaint.",
            engine=engine_label,
            language=lang_code,
            duration_sec=duration_sec,
        )

    if diagnostics["is_near_silent"] or duration_sec < 0.25:
        return _error_response(
            status="UNCLEAR_AUDIO",
            reason="Audio appears silent or too quiet. Please speak closer to the microphone or type your complaint.",
            engine=engine_label,
            language=lang_code,
            duration_sec=duration_sec,
        )

    try:
        res = _run_transcribe(model_name, audio_pcm, language=lang_code, use_vad=True)

        # Single simple retry without VAD if VAD filtered out all segments on audible audio
        if res["segment_count"] == 0 and diagnostics["rms_dbfs"] > -42.0:
            res = _run_transcribe(model_name, audio_pcm, language=lang_code, use_vad=False)

        transcript = res["transcript"]
        avg_lp = res["avg_logprob"]
        max_ns = res["max_no_speech_prob"]
        max_cr = res["max_compression_ratio"]

        if not transcript or len(transcript) < 3:
            return _error_response(
                status="UNCLEAR_AUDIO",
                reason="No clear speech was detected. Please speak clearly and try again, or type your complaint.",
                engine=engine_label,
                language=lang_code,
                duration_sec=duration_sec,
            )

        halluc = _detect_hallucination(transcript, max_cr)
        if halluc and (avg_lp is None or avg_lp < -0.35 or (max_ns or 0.0) > 0.35):
            return _error_response(
                status="UNCLEAR_AUDIO",
                reason=f"Could not transcribe clearly ({halluc}). Please re-record or type your complaint.",
                engine=engine_label,
                language=lang_code,
                duration_sec=duration_sec,
            )

        if avg_lp is not None and avg_lp < settings.whisper_min_avg_logprob:
            return _error_response(
                status="UNCLEAR_AUDIO",
                reason="Audio clarity was too low to transcribe reliably. Please re-record closer to the microphone or type your complaint.",
                engine=engine_label,
                language=lang_code,
                duration_sec=duration_sec,
            )

        lang_name = SUPPORTED_VOICE_LANGUAGES[lang_code]
        script_ok = check_native_script(lang_code, transcript)
        warning: Optional[str] = None
        if script_ok is False:
            warning = (
                f"The generated text does not appear to be in {lang_name} script. "
                "Please review and edit the transcript carefully, or re-record in the selected language."
            )
        elif avg_lp is not None and avg_lp < -0.75:
            warning = "Please review and edit the transcript carefully before submitting."

        return {
            "status": "OK",
            "is_abstained": False,
            "abstention_reason": None,
            "transcript": transcript,
            "language": lang_code,
            "language_name": lang_name,
            "spoken_language": lang_code,
            "spoken_language_name": lang_name,
            "transcription_language": lang_code,
            "duration_seconds": duration_sec,
            "avg_logprob": avg_lp,
            "max_no_speech_prob": max_ns,
            "verified": False,
            "language_warning": warning,
            "engine": engine_label,
        }
    except Exception as exc:
        logger.exception("Audio transcription failed")
        return _error_response(
            status="TRANSCRIPTION_ERROR",
            reason=f"Transcription failed ({exc}). Please try again or type your complaint.",
            engine=engine_label,
            language=lang_code,
            duration_sec=duration_sec,
        )
