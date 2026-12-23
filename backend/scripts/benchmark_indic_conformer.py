"""Isolated benchmark comparing Faster-Whisper Small vs IndicConformer INT8 (sherpa-onnx).

Does NOT modify `speech_to_text.py`, production ASR routing, frontend, DB, n8n, or Power BI.

Verify runtime load (NOT speech accuracy):
    python backend/scripts/benchmark_indic_conformer.py --verify-load

Single real recording:
    python backend/scripts/benchmark_indic_conformer.py path/to/te.webm \
        --language te --expected "మా ప్రాంతంలో డ్రైనేజీ లీక్ అవుతోంది."

Multi-recording manifest JSON:
    python backend/scripts/benchmark_indic_conformer.py --manifest samples.json --out benchmark_report.json
    # samples.json:
    # [{"path": "te1.webm", "language": "te", "condition": "normal", "expected": "..."}]
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Optional

import numpy as np
import psutil

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.services.audio_preprocessing import preprocess_audio_to_16k_mono
from app.services.speech_metrics import check_native_script, compute_word_diff
from app.services.speech_to_text import _load_model, _run_transcribe

MODELS_DIR = BACKEND_DIR / "models" / "indic_conformer"
INDIC_FILES: dict[str, tuple[Path, Path]] = {
    "te": (MODELS_DIR / "te" / "model.int8.onnx", MODELS_DIR / "te" / "tokens.txt"),
    "hi": (MODELS_DIR / "hi" / "model.int8.onnx", MODELS_DIR / "hi" / "tokens.txt"),
}


def _rss_mb() -> float:
    return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 1)


def _load_sherpa_recognizer(language: str, num_threads: int) -> tuple[Any, float, float]:
    import sherpa_onnx

    model_path, tokens_path = INDIC_FILES[language]
    if not model_path.exists() or not tokens_path.exists():
        raise FileNotFoundError(
            f"Missing IndicConformer files for '{language}': {model_path}, {tokens_path}"
        )
    gc.collect()
    ram_before = _rss_mb()
    t0 = time.perf_counter()
    recognizer = sherpa_onnx.OfflineRecognizer.from_nemo_ctc(
        model=str(model_path),
        tokens=str(tokens_path),
        num_threads=num_threads,
        decoding_method="greedy_search",
    )
    load_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    ram_after = _rss_mb()
    return recognizer, load_ms, round(ram_after - ram_before, 1)


def _transcribe_indic_conformer(recognizer: Any, pcm: np.ndarray) -> tuple[str, float, float]:
    t0 = time.perf_counter()
    stream = recognizer.create_stream()
    stream.accept_waveform(16000, pcm.astype(np.float32))
    recognizer.decode_stream(stream)
    text = (stream.result.text or "").strip()
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    peak_ram_mb = _rss_mb()
    return text, latency_ms, peak_ram_mb


def _loanword_stats(transcript: str, expected: Optional[str]) -> dict[str, Any]:
    import re

    latin_in_hyp = re.findall(r"[A-Za-z]+", transcript or "")
    latin_in_ref = re.findall(r"[A-Za-z]+", expected or "")
    return {
        "latin_tokens_in_output": latin_in_hyp,
        "latin_tokens_in_reference": latin_in_ref,
        "code_mixed_latin_preserved": (
            all(tok.lower() in [w.lower() for w in latin_in_hyp] for tok in latin_in_ref)
            if latin_in_ref
            else None
        ),
    }


def verify_runtime_load(num_threads: int) -> dict[str, Any]:
    """Smoke-test model loading and zero-PCM execution on Windows 11 (NOT accuracy)."""
    import sherpa_onnx

    report: dict[str, Any] = {
        "mode": "runtime_load_smoke_test_NOT_accuracy",
        "sherpa_onnx_version": getattr(sherpa_onnx, "__version__", "unknown"),
        "num_threads": num_threads,
        "initial_rss_mb": _rss_mb(),
        "models": {},
    }
    dummy_pcm = np.zeros(16000, dtype=np.float32)  # 1 second silence
    for lang in ("te", "hi"):
        rec, load_ms, ram_delta_mb = _load_sherpa_recognizer(lang, num_threads)
        text, warm_ms, peak_mb = _transcribe_indic_conformer(rec, dummy_pcm)
        report["models"][lang] = {
            "model_file": str(INDIC_FILES[lang][0].relative_to(BACKEND_DIR)),
            "tokens_file": str(INDIC_FILES[lang][1].relative_to(BACKEND_DIR)),
            "cold_load_ms": load_ms,
            "load_ram_delta_mb": ram_delta_mb,
            "silence_1s_inference_ms": warm_ms,
            "rss_after_inference_mb": peak_mb,
            "silence_output": text,
            "status": "OK",
        }
        del rec
        gc.collect()
    return report


def run_benchmark_items(
    items: list[dict[str, Any]],
    num_threads: int,
) -> dict[str, Any]:
    settings = get_settings()
    whisper_model_name = settings.whisper_model_size

    # Pre-decode identical 16 kHz mono PCM for every sample
    decoded: list[dict[str, Any]] = []
    for item in items:
        p = Path(item["path"])
        audio_bytes = p.read_bytes()
        pcm, diag = preprocess_audio_to_16k_mono(audio_bytes, p.name)
        decoded.append(
            {
                "path": str(p),
                "filename": p.name,
                "language": item["language"].strip().lower(),
                "condition": item.get("condition", "unspecified"),
                "expected": item.get("expected"),
                "pcm": pcm,
                "audio_diagnostics": diag,
            }
        )

    cold_loads: dict[str, dict[str, float]] = {}

    # 1. Measure Faster-Whisper Small
    gc.collect()
    w_ram_before = _rss_mb()
    t_w0 = time.perf_counter()
    _load_model(whisper_model_name)
    w_load_ms = round((time.perf_counter() - t_w0) * 1000.0, 2)
    cold_loads["faster_whisper_small"] = {
        "cold_load_ms": w_load_ms,
        "load_ram_delta_mb": round(_rss_mb() - w_ram_before, 1),
    }

    whisper_results: list[dict[str, Any]] = []
    for entry in decoded:
        t0 = time.perf_counter()
        res = _run_transcribe(whisper_model_name, entry["pcm"], language=entry["language"], use_vad=True)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        dur = max(float(entry["audio_diagnostics"]["duration_seconds"]), 0.01)
        transcript = res["transcript"]
        whisper_results.append(
            {
                "engine": f"faster-whisper ({whisper_model_name})",
                "transcript": transcript,
                "latency_ms": latency_ms,
                "rtf": round((latency_ms / 1000.0) / dur, 3),
                "rss_mb": _rss_mb(),
                "avg_logprob": res["avg_logprob"],
                "native_script_match": check_native_script(entry["language"], transcript) if transcript else None,
                "loanwords": _loanword_stats(transcript, entry["expected"]),
                "accuracy": compute_word_diff(entry["expected"], transcript) if entry["expected"] else None,
            }
        )

    # 2. Measure IndicConformer INT8 (te / hi only)
    indic_recognizers: dict[str, Any] = {}
    indic_results: list[Optional[dict[str, Any]]] = []
    for entry in decoded:
        lang = entry["language"]
        if lang not in INDIC_FILES:
            indic_results.append(None)
            continue
        if lang not in indic_recognizers:
            rec, load_ms, ram_delta = _load_sherpa_recognizer(lang, num_threads)
            indic_recognizers[lang] = rec
            cold_loads[f"indic_conformer_{lang}_int8"] = {
                "cold_load_ms": load_ms,
                "load_ram_delta_mb": ram_delta,
            }
        transcript, latency_ms, rss_mb = _transcribe_indic_conformer(
            indic_recognizers[lang], entry["pcm"]
        )
        dur = max(float(entry["audio_diagnostics"]["duration_seconds"]), 0.01)
        indic_results.append(
            {
                "engine": f"indic-conformer-{lang}-int8 (sherpa-onnx)",
                "transcript": transcript,
                "latency_ms": latency_ms,
                "rtf": round((latency_ms / 1000.0) / dur, 3),
                "rss_mb": rss_mb,
                "native_script_match": check_native_script(lang, transcript) if transcript else None,
                "loanwords": _loanword_stats(transcript, entry["expected"]),
                "accuracy": compute_word_diff(entry["expected"], transcript) if entry["expected"] else None,
            }
        )

    samples_out = []
    by_lang: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(
        lambda: {"whisper": [], "indic": []}
    )
    for entry, w_res, i_res in zip(decoded, whisper_results, indic_results):
        samples_out.append(
            {
                "audio_file": entry["filename"],
                "language": entry["language"],
                "condition": entry["condition"],
                "expected_transcript": entry["expected"],
                "audio_diagnostics": entry["audio_diagnostics"],
                "faster_whisper_small": w_res,
                "indic_conformer_int8": i_res,
            }
        )
        by_lang[entry["language"]]["whisper"].append(w_res)
        if i_res is not None:
            by_lang[entry["language"]]["indic"].append(i_res)

    def _agg(rows: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
        if not rows:
            return None
        wers = [r["accuracy"]["wer"] for r in rows if r["accuracy"] and r["accuracy"]["wer"] is not None]
        cers = [r["accuracy"]["cer"] for r in rows if r["accuracy"] and r["accuracy"]["cer"] is not None]
        lats = [r["latency_ms"] for r in rows]
        rtfs = [r["rtf"] for r in rows]
        scripts = [r["native_script_match"] for r in rows if r["native_script_match"] is not None]
        return {
            "sample_count": len(rows),
            "avg_wer": round(sum(wers) / len(wers), 4) if wers else None,
            "avg_cer": round(sum(cers) / len(cers), 4) if cers else None,
            "avg_latency_ms": round(sum(lats) / len(lats), 1),
            "avg_rtf": round(sum(rtfs) / len(rtfs), 3),
            "peak_rss_mb": max(r["rss_mb"] for r in rows),
            "native_script_rate": round(sum(1 for s in scripts if s) / len(scripts) * 100.0, 1) if scripts else None,
        }

    summary = {
        lang: {
            "faster_whisper_small": _agg(data["whisper"]),
            "indic_conformer_int8": _agg(data["indic"]),
        }
        for lang, data in by_lang.items()
    }

    return {
        "mode": "real_audio_isolated_benchmark",
        "num_threads": num_threads,
        "cold_loads": cold_loads,
        "per_language_summary": summary,
        "samples": samples_out,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Isolated benchmark: Faster-Whisper Small vs IndicConformer INT8.")
    parser.add_argument("audio_path", nargs="?", type=Path, help="Single audio file path")
    parser.add_argument("--language", choices=["te", "hi", "en"], help="Spoken language code")
    parser.add_argument("--expected", type=str, default=None, help="Manually verified reference transcript")
    parser.add_argument("--manifest", type=Path, default=None, help="JSON manifest of real recordings")
    parser.add_argument("--verify-load", action="store_true", help="Smoke-test loading te & hi models on Windows CPU")
    parser.add_argument("--threads", type=int, default=min(8, os.cpu_count() or 4))
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output file")
    args = parser.parse_args()
    os.environ.setdefault("ENABLE_DEV_SEED", "false")

    if args.verify_load:
        payload = verify_runtime_load(args.threads)
    elif args.manifest is not None:
        payload = run_benchmark_items(json.loads(args.manifest.read_text(encoding="utf-8")), args.threads)
    elif args.audio_path is not None and args.language:
        payload = run_benchmark_items(
            [{"path": str(args.audio_path), "language": args.language, "expected": args.expected}],
            args.threads,
        )
    else:
        parser.error("Provide --verify-load, --manifest, or <audio_path> --language <te|hi|en>.")

    rendered = json.dumps(payload, indent=2, ensure_ascii=False)
    if args.out:
        args.out.write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
