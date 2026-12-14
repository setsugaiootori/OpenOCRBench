#!/usr/bin/env python3
"""
Deterministic OCR evaluation scorer for OpenOCRBench.
Computes normalized Character Accuracy (100 * (1 - CER)) and Table Key-Cell Recall.
"""

from __future__ import annotations

import re
import unicodedata


def _levenshtein_distance(a: str, b: str) -> int:
    try:
        from rapidfuzz.distance import Levenshtein
        return int(Levenshtein.distance(a, b))
    except ImportError:
        pass
    # Pure Python Myers/DP fallback if rapidfuzz not present
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[-1]


def normalize_for_cer(text: str) -> str:
    """Normalize Markdown/HTML OCR output to canonical text for fair cross-engine CER."""
    if not text:
        return ""
    s = unicodedata.normalize("NFKC", text)
    # Strip DeepSeek grounding tags like <|ref|>...<|/ref|><|det|>[[...]]<|/det|>
    s = re.sub(r"<\|det\|>.*?<\|/det\|>", " ", s, flags=re.S)
    s = re.sub(r"<\|/?(?:ref|grounding|image)\|>", " ", s)
    # Strip HTML tags (e.g., <table>, <tr>, <td>, <sup>, <br/>)
    s = re.sub(r"<[^>]+>", " ", s)
    # Strip markdown image links ![alt](url)
    s = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", s)
    # Strip markdown table separator rows like | :--- | ---: |
    s = re.sub(r"(?m)^\s*\|?[\s:\-|]+\|?\s*$", " ", s)
    # Strip LaTeX formatting macros while keeping math identifiers
    s = re.sub(r"\\(?:quad|qquad|text|mathrm|mathbf|mathit|left|right|big|Big|displaystyle|cdot|times)\b", " ", s)
    s = s.replace("\\lambda", "lambda").replace("\\max", "max").replace("\\Sigma", "sigma")
    # Strip pure markdown syntax characters
    s = re.sub(r"[#*_`|~$\\{}^]", " ", s)
    # Normalize dashes/quotes
    s = s.replace("—", "-").replace("–", "-").replace("“", '"').replace("”", '"').replace("’", "'")
    # Lowercase ASCII
    s = s.lower()
    # Collapse whitespace
    s = re.sub(r"\s+", " ", s).strip()
    # Remove spaces between CJK characters for fair CJK spacing invariance
    s = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", s)
    return s


def compute_char_accuracy(pred_md: str, gt_md: str) -> dict:
    norm_pred = normalize_for_cer(pred_md)
    norm_gt = normalize_for_cer(gt_md)
    if not norm_gt:
        return {"charAccuracyPct": 0.0, "cer": 1.0, "predChars": len(norm_pred), "gtChars": 0}
    if not norm_pred:
        return {"charAccuracyPct": 0.0, "cer": 1.0, "predChars": 0, "gtChars": len(norm_gt)}
    dist = _levenshtein_distance(norm_pred, norm_gt)
    cer = dist / max(len(norm_gt), 1)
    acc = max(0.0, min(100.0, 100.0 * (1.0 - cer)))
    return {
        "charAccuracyPct": round(acc, 2),
        "cer": round(cer, 4),
        "predChars": len(norm_pred),
        "gtChars": len(norm_gt),
    }


def compute_key_cell_recall(pred_md: str, key_cells: list[str]) -> dict:
    """Measure recall of critical table/document numeric and ID tokens."""
    if not key_cells:
        return {"matched": 0, "total": 0, "recallPct": 100.0, "missing": []}
    norm_pred_raw = unicodedata.normalize("NFKC", pred_md or "").lower()
    # Version without spaces inside numbers/currencies for spacing resilience (e.g. "$ 2,466.64")
    compact_pred = re.sub(r"\s+", "", norm_pred_raw)
    matched = 0
    missing = []
    for cell in key_cells:
        target = unicodedata.normalize("NFKC", cell).lower()
        target_compact = re.sub(r"\s+", "", target)
        # Also allow optional comma stripping on numbers like 4,826.50 vs 4826.50
        target_nocomma = target_compact.replace(",", "")
        compact_nocomma = compact_pred.replace(",", "")
        if target_compact in compact_pred or target_nocomma in compact_nocomma:
            matched += 1
        else:
            missing.append(cell)
    recall = (matched / len(key_cells)) * 100.0
    return {
        "matched": matched,
        "total": len(key_cells),
        "recallPct": round(recall, 2),
        "missing": missing,
    }
