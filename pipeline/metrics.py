"""Metrik verdict. Jawaban yang tidak terbaca (None) selalu dihitung salah."""

from __future__ import annotations

from collections import Counter
from statistics import mean

from pipeline.common import LABELS, Prediction

INVALID = "INVALID"


def _f1(gold: list[str], pred: list[str], label: str) -> float:
    tp = sum(g == p == label for g, p in zip(gold, pred))
    total = gold.count(label) + pred.count(label)
    return 2 * tp / total if total else 0.0


def _accuracy(gold: list[str], pred: list[str]) -> float:
    return mean(g == p for g, p in zip(gold, pred))


def _percentile(values: list[float], q: float) -> float:
    """Persentil nearest-rank."""
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def evaluate(golds: list[dict], predictions: list[Prediction]) -> dict:
    """`golds` berisi label dan slice, urutannya sama dengan `predictions`."""
    if [g["claim_id"] for g in golds] != [p.claim_id for p in predictions]:
        raise ValueError("Urutan gold dan prediksi tidak sama")

    gold = [g["label"] for g in golds]
    pred = [p.label or INVALID for p in predictions]
    latencies = [p.retrieval_s + sum(c.latency_s for c in p.calls) for p in predictions]

    slices = {}
    for name in sorted({s for g in golds for s in g["slice"]}):
        idx = [i for i, g in enumerate(golds) if name in g["slice"]]
        slices[name] = {"n": len(idx), "accuracy": _accuracy([gold[i] for i in idx], [pred[i] for i in idx])}

    per_label = {label: _f1(gold, pred, label) for label in LABELS}
    metrics = {
        "n": len(gold),
        "macro_f1": mean(per_label.values()),
        "accuracy": _accuracy(gold, pred),
        "f1_per_label": per_label,
        # Verdict tegas (SUPPORTED/REFUTED) yang salah, dibagi semua klaim.
        "false_confident_rate": mean(p in LABELS[:2] and p != g for g, p in zip(gold, pred)),
        "invalid_rate": mean(p == INVALID for p in pred),
        "format_error_rate": mean(not p.format_ok for p in predictions),
        "predicted": dict(Counter(pred)),
        "confusion": {g: dict(Counter(p for gg, p in zip(gold, pred) if gg == g)) for g in LABELS},
        "slices": slices,
        "latency_mean_s": mean(latencies),
        "latency_p95_s": _percentile(latencies, 0.95),
        "prompt_tokens": sum(c.prompt_tokens for p in predictions for c in p.calls),
        "output_tokens": sum(c.output_tokens for p in predictions for c in p.calls),
    }
    if any(p.evidence for p in predictions):
        metrics |= _evidence_metrics(golds, predictions)
    return metrics


def _evidence_metrics(golds: list[dict], predictions: list[Prediction]) -> dict:
    """Hanya untuk B yang mencari bukti. Recall bukti dihitung terpisah di evaluation/eval_retrieval.py."""
    firm = [p for p in predictions if p.label in LABELS[:2]]
    return {
        "retrieval_mean_s": mean(p.retrieval_s for p in predictions),
        # SUPPORTED/REFUTED tanpa menunjuk satu pun bukti.
        "uncited_verdict_rate": mean(not any(e["cited"] for e in p.evidence) for p in firm) if firm else 0.0,
        # Bukti yang terbit setelah tanggal acuan. Harus selalu 0.
        "as_of_violations": sum(e["valid_from"][:10] > g["as_of"] for g, p in zip(golds, predictions)
                                for e in p.evidence),
    }
