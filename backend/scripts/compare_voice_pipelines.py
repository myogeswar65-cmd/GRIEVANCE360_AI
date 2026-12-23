"""Real-audio accuracy & decoding-parameter benchmark for the 3-language pipeline (te, hi, en).

Single evaluation:
    python backend/scripts/compare_voice_pipelines.py path/to/te.webm --language te \
        --expected "మా ప్రాంతంలో డ్రైనేజీ లీక్ అవుతోంది."

5-configuration decoding sweep on the exact same recording:
    python backend/scripts/compare_voice_pipelines.py path/to/te.webm --language te \
        --expected "మా ప్రాంతంలో డ్రైనేజీ లీక్ అవుతోంది." --sweep --out sweep_te.json

Compares:
  A_baseline_vad400        beam=5, temp=[0.0..1.0], no_repeat=0, vad=True (400ms)
  B_baseline_no_vad        beam=5, temp=[0.0..1.0], no_repeat=0, vad=False
  C_improved_vad700        beam=5, best_of=5, patience=1.0, temp=[0.0, 0.2], no_repeat=3, vad=True (700ms, pad=400ms)
  D_improved_no_vad        beam=5, best_of=5, patience=1.0, temp=[0.0, 0.2], no_repeat=3, vad=False
  E_beam8_temp0_vad700     beam=8, patience=1.0, temp=[0.0], no_repeat=3, vad=True (700ms, pad=400ms)

Never fabricates accuracy — WER/CER and word diffs are only computed when --expected is provided.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Optional

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.services.audio_preprocessing import preprocess_audio_to_16k_mono
from app.services.speech_metrics import check_native_script, compute_word_diff
from app.services.speech_to_text import _load_model, transcribe_audio_bytes

SWEEP_CONFIGS: list[tuple[str, dict[str, Any]]] = [
    (
        "A_baseline_vad400",
        {
            "beam_size": 5,
            "best_of": 5,
            "temperature": [0.0, 0.2, 0.4, 0.6, 0.8, 1.0],
            "no_repeat_ngram_size": 0,
            "condition_on_previous_text": False,
            "vad_filter": True,
            "vad_parameters": {"min_silence_duration_ms": 400},
        },
    ),
    (
        "B_baseline_no_vad",
        {
            "beam_size": 5,
            "best_of": 5,
            "temperature": [0.0, 0.2, 0.4, 0.6, 0.8, 1.0],
            "no_repeat_ngram_size": 0,
            "condition_on_previous_text": False,
            "vad_filter": False,
        },
    ),
    (
        "C_improved_vad700",
        {
            "beam_size": 5,
            "best_of": 5,
            "patience": 1.0,
            "temperature": [0.0, 0.2],
            "no_repeat_ngram_size": 3,
            "condition_on_previous_text": False,
            "vad_filter": True,
            "vad_parameters": {"min_silence_duration_ms": 700, "speech_pad_ms": 400},
        },
    ),
    (
        "D_improved_no_vad",
        {
            "beam_size": 5,
            "best_of": 5,
            "patience": 1.0,
            "temperature": [0.0, 0.2],
            "no_repeat_ngram_size": 3,
            "condition_on_previous_text": False,
            "vad_filter": False,
        },
    ),
    (
        "E_beam8_temp0_vad700",
        {
            "beam_size": 8,
            "patience": 1.0,
            "temperature": 0.0,
            "no_repeat_ngram_size": 3,
            "condition_on_previous_text": False,
            "vad_filter": True,
            "vad_parameters": {"min_silence_duration_ms": 700, "speech_pad_ms": 400},
        },
    ),
]


def run_sweep(audio_path: Path, language: str, expected: Optional[str]) -> dict[str, Any]:
    audio_bytes = audio_path.read_bytes()
    pcm, diag = preprocess_audio_to_16k_mono(audio_bytes, audio_path.name)
    settings = get_settings()
    model = _load_model(settings.whisper_model_size)

    rows = []
    for label, opts in SWEEP_CONFIGS:
        t0 = time.perf_counter()
        segs_iter, info = model.transcribe(pcm, language=language, task="transcribe", **opts)
        segs = list(segs_iter)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        transcript = " ".join(s.text.strip() for s in segs if s.text and s.text.strip()).strip()
        avg_lp = (
            round(sum(float(s.avg_logprob) for s in segs) / len(segs), 3) if segs else None
        )
        max_ns = round(max(float(s.no_speech_prob) for s in segs), 3) if segs else None
        row: dict[str, Any] = {
            "config": label,
            "language_arg": language,
            "transcript": transcript,
            "segment_count": len(segs),
            "duration_after_vad": round(float(getattr(info, "duration_after_vad", 0.0) or 0.0), 2),
            "avg_logprob": avg_lp,
            "max_no_speech_prob": max_ns,
            "native_script_match": check_native_script(language, transcript) if transcript else None,
            "processing_ms": elapsed_ms,
        }
        if expected:
            row["accuracy"] = compute_word_diff(expected, transcript)
        rows.append(row)

    return {
        "mode": "decoding_parameter_sweep",
        "model": settings.whisper_model_size,
        "audio_file": audio_path.name,
        "language": language,
        "expected_transcript": expected,
        "audio_diagnostics": diag,
        "configs": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate GRIEVANCE360 3-language STT (te, hi, en) on real audio.")
    parser.add_argument("audio_path", type=Path, help="Path to audio file (.webm, .wav, .mp3, .ogg, .m4a)")
    parser.add_argument("--language", required=True, choices=["te", "hi", "en"], help="Selected spoken language")
    parser.add_argument("--expected", type=str, default=None, help="Verified reference transcript for WER/CER & word diff")
    parser.add_argument("--sweep", action="store_true", help="Compare 5 Whisper decoding configs on the same file")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output path")
    args = parser.parse_args()
    os.environ.setdefault("ENABLE_DEV_SEED", "false")

    if args.sweep:
        result = run_sweep(args.audio_path, args.language, args.expected)
    else:
        t0 = time.perf_counter()
        result = transcribe_audio_bytes(
            audio_bytes=args.audio_path.read_bytes(),
            filename=args.audio_path.name,
            language=args.language,
        )
        result["processing_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
        result["native_script_match"] = (
            check_native_script(args.language, result.get("transcript") or "")
            if result.get("transcript")
            else None
        )
        if args.expected:
            result["accuracy"] = compute_word_diff(args.expected, result.get("transcript") or "")

    rendered = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        args.out.write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
