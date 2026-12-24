"""HotpotQA answer scoring and bootstrap statistics."""

from __future__ import annotations

import re
import string
from collections import Counter
from collections.abc import Sequence

import numpy as np

_PUNCT = set(string.punctuation)
_SPECIAL = {"yes", "no", "noanswer"}
_QUOTES = "\"'`“”‘’"


def normalize_answer(s: str) -> str:
    """SQuAD/HotpotQA normalization: lowercase, drop punctuation and articles, collapse spaces."""
    s = s.lower()
    s = "".join(ch for ch in s if ch not in _PUNCT)
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())


def clean_prediction(raw: str) -> str:
    """First non-empty line, without surrounding quotes or a trailing period."""
    line = next((ln.strip() for ln in raw.splitlines() if ln.strip()), "")
    line = line.strip(_QUOTES).strip()
    if line.endswith("."):
        line = line[:-1].rstrip()
    return line.strip(_QUOTES).strip()


def exact_match(pred: str, gold: str) -> float:
    return float(normalize_answer(pred) == normalize_answer(gold))


def f1_score(pred: str, gold: str) -> float:
    """Token-level F1 with the HotpotQA rule for yes/no/noanswer."""
    p = normalize_answer(pred)
    g = normalize_answer(gold)
    # Official HotpotQA rule: yes/no/noanswer must match exactly, else F1 is 0.
    if (p in _SPECIAL or g in _SPECIAL) and p != g:
        return 0.0
    p_tokens = p.split()
    g_tokens = g.split()
    common = Counter(p_tokens) & Counter(g_tokens)
    overlap = sum(common.values())
    if overlap == 0:
        return 0.0
    precision = overlap / len(p_tokens)
    recall = overlap / len(g_tokens)
    return 2 * precision * recall / (precision + recall)


def _bootstrap_means(values: np.ndarray, n: int, seed: int) -> np.ndarray:
    if values.size == 0:
        raise ValueError("values must not be empty")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, values.size, size=(n, values.size))
    return values[idx].mean(axis=1)


def bootstrap_ci(
    values: Sequence[float], n: int = 10_000, seed: int = 20261202
) -> tuple[float, float, float]:
    """Mean and 95% percentile bootstrap CI: (mean, low, high)."""
    arr = np.asarray(values, dtype=float)
    means = _bootstrap_means(arr, n, seed)
    low, high = np.percentile(means, [2.5, 97.5])
    return float(arr.mean()), float(low), float(high)


def paired_bootstrap_diff(
    a: Sequence[float], b: Sequence[float], n: int = 10_000, seed: int = 20261202
) -> tuple[float, float, float]:
    """Mean of a - b with 95% percentile bootstrap CI, resampling items jointly."""
    if len(a) != len(b):
        raise ValueError(f"length mismatch: {len(a)} != {len(b)}")
    diff = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    return bootstrap_ci(diff, n=n, seed=seed)


def passes_bar(diff_mean: float, diff_ci_low: float) -> bool:
    """Quality pass bar, in percentage points: mean >= -2.0 and CI lower bound > -3.0."""
    return diff_mean >= -2.0 and diff_ci_low > -3.0
