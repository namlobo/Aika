from __future__ import annotations

import re
from dataclasses import dataclass

_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)


def normalize_text(text: str) -> str:
    """Lowercase, strip punctuation, and collapse whitespace for fair WER/CER."""
    cleaned = _PUNCT_RE.sub("", text.lower())
    return " ".join(cleaned.split())


def _edit_ops(ref: list[str], hyp: list[str]) -> tuple[int, int, int, int]:
    """Compute Levenshtein distance and (distance, substitutions, insertions, deletions)."""
    n, m = len(ref), len(hyp)
    dp = [[(0, 0, 0, 0) for _ in range(m + 1)] for _ in range(n + 1)]
    for i in range(1, n + 1):
        dp[i][0] = (i, 0, 0, i)
    for j in range(1, m + 1):
        dp[0][j] = (j, 0, j, 0)

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if ref[i - 1] == hyp[j - 1]:
                dp[i][j] = dp[i - 1][j - 1]
            else:
                sub = dp[i - 1][j - 1]
                ins = dp[i][j - 1]
                dele = dp[i - 1][j]
                candidates = [
                    (sub[0] + 1, sub[1] + 1, sub[2], sub[3]),
                    (ins[0] + 1, ins[1], ins[2] + 1, ins[3]),
                    (dele[0] + 1, dele[1], dele[2], dele[3] + 1),
                ]
                dp[i][j] = min(candidates, key=lambda x: x[0])
    return dp[n][m]


@dataclass(frozen=True)
class ErrorMetrics:
    wer: float
    cer: float
    substitutions: int
    insertions: int
    deletions: int
    ref_words: int
    hyp_words: int


def compute_wer_cer(reference: str, hypothesis: str) -> ErrorMetrics:
    """Calculate Word Error Rate (WER) and Character Error Rate (CER)."""
    ref_norm = normalize_text(reference)
    hyp_norm = normalize_text(hypothesis)

    ref_words = ref_norm.split() if ref_norm else []
    hyp_words = hyp_norm.split() if hyp_norm else []

    if not ref_words:
        wer = 0.0 if not hyp_words else 1.0
        w_sub, w_ins, w_del = 0, len(hyp_words), 0
    else:
        w_dist, w_sub, w_ins, w_del = _edit_ops(ref_words, hyp_words)
        wer = round(w_dist / len(ref_words), 4)

    ref_chars = list(ref_norm.replace(" ", ""))
    hyp_chars = list(hyp_norm.replace(" ", ""))
    if not ref_chars:
        cer = 0.0 if not hyp_chars else 1.0
    else:
        c_dist, _, _, _ = _edit_ops(ref_chars, hyp_chars)
        cer = round(c_dist / len(ref_chars), 4)

    return ErrorMetrics(
        wer=wer,
        cer=cer,
        substitutions=w_sub,
        insertions=w_ins,
        deletions=w_del,
        ref_words=len(ref_words),
        hyp_words=len(hyp_words),
    )
