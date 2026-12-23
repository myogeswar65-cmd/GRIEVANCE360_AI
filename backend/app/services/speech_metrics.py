"""Exact speech-recognition evaluation metrics (WER, CER, native-script check).

No fabricated scores: every metric is computed deterministically from
independently verified reference transcripts vs. actual model transcriptions.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Optional

# Expected Unicode script ranges for native-script validation
SCRIPT_RANGES: dict[str, str] = {
    "en": r"[A-Za-z]",
    "te": r"[\u0C00-\u0C7F]",
    "hi": r"[\u0900-\u097F]",
    "mr": r"[\u0900-\u097F]",
    "ta": r"[\u0B80-\u0BFF]",
    "kn": r"[\u0C80-\u0CFF]",
    "ml": r"[\u0D00-\u0D7F]",
    "bn": r"[\u0980-\u09FF]",
    "as": r"[\u0980-\u09FF]",
    "gu": r"[\u0A80-\u0AFF]",
    "pa": r"[\u0A00-\u0A7F]",
    "ur": r"[\u0600-\u06FF]",
    "or": r"[\u0B00-\u0B7F]",
}


def normalize_for_eval(text: str) -> str:
    """NFC-normalize, lowercase, strip punctuation (preserving Indic/Urdu combining marks)."""
    if not text:
        return ""
    norm = unicodedata.normalize("NFC", text).lower()
    # Keep Unicode letters (L), combining marks (M), numbers (N), and spaces
    cleaned = "".join(
        ch if (unicodedata.category(ch)[0] in ("L", "M", "N") or ch.isspace()) else " "
        for ch in norm
    )
    return re.sub(r"\s+", " ", cleaned).strip()


def _levenshtein(seq_a: list[str] | str, seq_b: list[str] | str) -> int:
    n, m = len(seq_a), len(seq_b)
    if n == 0:
        return m
    if m == 0:
        return n
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        curr = [i] + [0] * m
        ai = seq_a[i - 1]
        for j in range(1, m + 1):
            cost = 0 if ai == seq_b[j - 1] else 1
            curr[j] = min(
                prev[j] + 1,       # deletion
                curr[j - 1] + 1,   # insertion
                prev[j - 1] + cost # substitution
            )
        prev = curr
    return prev[m]


def compute_wer(reference: str, hypothesis: str) -> Optional[float]:
    """Compute Word Error Rate (0.0 = exact match; can exceed 1.0 if hypothesis inserts extra words)."""
    ref_words = normalize_for_eval(reference).split()
    if not ref_words:
        return None
    hyp_words = normalize_for_eval(hypothesis).split()
    dist = _levenshtein(ref_words, hyp_words)
    return round(dist / len(ref_words), 4)


def compute_cer(reference: str, hypothesis: str) -> Optional[float]:
    """Compute Character Error Rate (ignoring extra whitespace)."""
    ref_chars = normalize_for_eval(reference).replace(" ", "")
    if not ref_chars:
        return None
    hyp_chars = normalize_for_eval(hypothesis).replace(" ", "")
    dist = _levenshtein(ref_chars, hyp_chars)
    return round(dist / len(ref_chars), 4)


def compute_word_diff(reference: str, hypothesis: str) -> dict[str, object]:
    """Return word-level alignment summary: correct, missing, substituted, and inserted words."""
    ref_words = normalize_for_eval(reference).split()
    hyp_words = normalize_for_eval(hypothesis).split()
    n, m = len(ref_words), len(hyp_words)
    if n == 0:
        return {
            "wer": None,
            "cer": None,
            "correct_words": [],
            "missing_words": [],
            "substituted_words": [],
            "inserted_words": hyp_words,
        }

    # Standard Levenshtein DP matrix with backtrace
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = 0 if ref_words[i - 1] == hyp_words[j - 1] else 1
            dp[i][j] = min(
                dp[i - 1][j] + 1,        # deletion
                dp[i][j - 1] + 1,        # insertion
                dp[i - 1][j - 1] + cost, # match or substitution
            )

    correct: list[str] = []
    missing: list[str] = []
    substituted: list[dict[str, str]] = []
    inserted: list[str] = []

    i, j = n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0 and ref_words[i - 1] == hyp_words[j - 1] and dp[i][j] == dp[i - 1][j - 1]:
            correct.append(ref_words[i - 1])
            i -= 1
            j -= 1
        elif i > 0 and j > 0 and dp[i][j] == dp[i - 1][j - 1] + 1:
            substituted.append({"expected": ref_words[i - 1], "actual": hyp_words[j - 1]})
            i -= 1
            j -= 1
        elif i > 0 and dp[i][j] == dp[i - 1][j] + 1:
            missing.append(ref_words[i - 1])
            i -= 1
        else:
            inserted.append(hyp_words[j - 1])
            j -= 1

    correct.reverse()
    missing.reverse()
    substituted.reverse()
    inserted.reverse()
    return {
        "wer": round(dp[n][m] / n, 4),
        "cer": compute_cer(reference, hypothesis),
        "correct_words": correct,
        "missing_words": missing,
        "substituted_words": substituted,
        "inserted_words": inserted,
    }


def check_native_script(expected_lang: str, hypothesis: str) -> Optional[bool]:
    """Check whether the transcribed hypothesis primarily uses the expected native script."""
    if not hypothesis or not hypothesis.strip():
        return False
    pattern = SCRIPT_RANGES.get(expected_lang)
    if not pattern:
        return None
    expected_chars = len(re.findall(pattern, hypothesis))
    all_alpha = len(re.findall(r"[A-Za-z\u0600-\u06FF\u0900-\u0DFF]", hypothesis))
    if all_alpha == 0:
        return False
    return (expected_chars / all_alpha) >= 0.50
