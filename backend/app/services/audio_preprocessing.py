"""Battle-tested audio decoding & non-destructive diagnostics for faster-whisper.

Root-cause fix:
Previously, a custom `av.AudioResampler(format="flt", layout="mono")` + aggressive
+18 dB peak normalization amplified stereo downmix and quiet background hiss/noise,
degrading Whisper's language detection and VAD accuracy on real browser recordings.

This module now delegates decoding directly to `faster_whisper.audio.decode_audio()`
(which uses `s16`, `_ignore_invalid_frames`, and `_group_frames` specifically for
resilient browser WebM/Opus/MP4 decoding) and computes read-only amplitude diagnostics
WITHOUT distorting or over-amplifying the waveform.
"""

from __future__ import annotations

import math
import os
import tempfile
from typing import Any, Optional

import numpy as np

TARGET_SAMPLE_RATE = 16000
SILENCE_RMS_DBFS_THRESHOLD = -55.0
VERY_QUIET_RMS_THRESHOLD = 0.015  # ~ -36.5 dBFS
MAX_GENTLE_GAIN_DB = 6.0  # Gentle cap ONLY for genuinely very quiet mics (never +18 dB)
MAX_GENTLE_GAIN_LINEAR = 10 ** (MAX_GENTLE_GAIN_DB / 20.0)
ALLOWED_AUDIO_EXTENSIONS = {".webm", ".ogg", ".wav", ".mp3", ".m4a", ".mp4", ".aac", ".flac"}


def safe_audio_suffix(filename: str) -> str:
    ext = os.path.splitext(filename or "recording.webm")[1].lower()
    return ext if ext in ALLOWED_AUDIO_EXTENSIONS else ".webm"


def preprocess_audio_to_16k_mono(
    audio_bytes: bytes,
    filename: str = "recording.webm",
) -> tuple[np.ndarray, dict[str, Any]]:
    """Decode audio bytes using faster-whisper's own resilient decoder + safe diagnostics.

    Returns `(pcm_float32, diagnostics_dict)`.
    """
    import av
    from faster_whisper.audio import decode_audio

    suffix = safe_audio_suffix(filename)
    tmp_path: Optional[str] = None
    input_sr = TARGET_SAMPLE_RATE
    input_channels = 1
    codec_name = suffix.lstrip(".") or "unknown"

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        # Read-only container metadata inspection for diagnostics (non-fatal)
        try:
            with av.open(tmp_path, mode="r", metadata_errors="ignore") as container:
                audio_streams = [s for s in container.streams if s.type == "audio"]
                if not audio_streams:
                    raise ValueError("No audio stream found inside uploaded file.")
                stream = audio_streams[0]
                input_sr = int(stream.rate or 0) or TARGET_SAMPLE_RATE
                input_channels = int(stream.channels or 1)
                codec_name = getattr(stream.codec_context, "name", codec_name)
        except ValueError:
            raise
        except Exception:
            pass

        # Use faster-whisper's own proven WebM/Opus/MP4 decoder (handles invalid packets & grouping!)
        pcm = decode_audio(tmp_path, sampling_rate=TARGET_SAMPLE_RATE).astype(np.float32)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

    if pcm.size == 0:
        return np.zeros(0, dtype=np.float32), {
            "codec": codec_name,
            "input_sample_rate": input_sr,
            "input_channels": input_channels,
            "output_sample_rate": TARGET_SAMPLE_RATE,
            "duration_seconds": 0.0,
            "sample_count": 0,
            "peak_amplitude": 0.0,
            "rms_dbfs": -100.0,
            "snr_estimate_db": None,
            "zero_sample_ratio": 1.0,
            "clipping_ratio": 0.0,
            "normalization_applied": False,
            "gain_db": 0.0,
            "is_near_silent": True,
            "decoder": "faster_whisper.audio.decode_audio",
        }

    # Sanitize any rare NaN/Inf values
    if not np.isfinite(pcm).all():
        pcm = np.nan_to_num(pcm, nan=0.0, posinf=1.0, neginf=-1.0)

    duration_sec = round(float(pcm.size) / float(TARGET_SAMPLE_RATE), 2)
    abs_pcm = np.abs(pcm)
    peak = float(np.max(abs_pcm))
    rms = float(np.sqrt(np.mean(np.square(pcm))))
    rms_dbfs = round(20.0 * math.log10(max(rms, 1e-6)), 2)
    zero_sample_ratio = round(float(np.mean(abs_pcm < 1e-5)), 4)
    clipping_ratio = round(float(np.mean(abs_pcm >= 0.99)), 4)

    # Lightweight non-destructive SNR estimate from 50ms frame energies (p90 speech vs p10 noise floor).
    snr_estimate_db: Optional[float] = None
    frame_len = int(TARGET_SAMPLE_RATE * 0.05)  # 800 samples = 50ms
    num_frames = pcm.size // frame_len
    if num_frames >= 4:
        frames = pcm[: num_frames * frame_len].reshape(num_frames, frame_len)
        frame_rms = np.sqrt(np.mean(np.square(frames), axis=1))
        noise_floor = max(float(np.percentile(frame_rms, 10)), 1e-6)
        signal_level = max(float(np.percentile(frame_rms, 90)), 1e-6)
        snr_estimate_db = round(20.0 * math.log10(signal_level / noise_floor), 2)

    is_near_silent = (rms_dbfs < SILENCE_RMS_DBFS_THRESHOLD) or (peak < 0.002)

    # Restored baseline rule: pass decoded float32 PCM untouched (matches faster-whisper file decoding).
    # Keep diagnostics strictly read-only without amplifying noise or modifying speech levels.
    normalization_applied = False
    gain_db = 0.0

    diagnostics = {
        "codec": codec_name,
        "input_sample_rate": input_sr,
        "input_channels": input_channels,
        "output_sample_rate": TARGET_SAMPLE_RATE,
        "duration_seconds": duration_sec,
        "sample_count": int(pcm.size),
        "peak_amplitude": round(peak, 4),
        "rms_dbfs": rms_dbfs,
        "snr_estimate_db": snr_estimate_db,
        "zero_sample_ratio": zero_sample_ratio,
        "clipping_ratio": clipping_ratio,
        "normalization_applied": normalization_applied,
        "gain_db": gain_db,
        "is_near_silent": is_near_silent,
        "decoder": "faster_whisper.audio.decode_audio",
    }
    return pcm, diagnostics
