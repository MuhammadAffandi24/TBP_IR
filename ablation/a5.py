"""Ablation A5: B6 (agen dengan tool + guard) vs B6 tanpa tool calling (b6_notools = alur tetap B5).

    python -m ablation.a5 --split dev
    python -m ablation.a5 --split test

Yang dilaporkan (definisi lengkap: pipeline/b6/README.md, bagian A5):
- kualitas: macro-F1 + slice, selisih B6 - tanpa tool dengan selang 95% (paired bootstrap) dan p
  (approximate randomization), seperti evaluation/compare_runs.py. Juga B6 - B5.
- ketepatan tool: JSON tool call terbaca, argumen lolos guard, tool yang dipilih sesuai jenis klaim,
  kolom riwayat yang tepat, entitas ditemukan, dan bukti relevan (qrels) ikut terambil.
- keamanan: status guard per panggilan (ok/invalid/unsafe/budget), fallback ke pencarian teks klaim,
  bukti di luar as_of yang dibuang, as_of_violations.
- cek temporal: berapa jawaban bertentangan dengan garis waktu, dan macro-F1 jika timeline_guard
  aktif/mati (dihitung ulang dari trace; dipakai untuk memutuskan timeline_guard di dev).
- biaya: panggilan LLM, token, latensi (ablation.cost.summarize).
Jika run b6_notools belum ada, pembanding tanpa tool memakai run B5 (alurnya identik, lihat README).
Hasil: runs/ablation/a5/{split}.json
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from statistics import mean

from ablation.cost import summarize
from evaluation.compare_runs import bootstrap_difference, load_runs, macro_f1, randomization_test
from evaluation.eval_retrieval import load_qrels
from pipeline.common import LABELS

ROOT = Path(__file__).resolve().parents[1]
CLAIMS = ROOT / "benchmark/claims"
OUT = ROOT / "runs/ablation/a5"
VERDICT = LABELS[:2]
ABSTAIN = LABELS[2]
# Jenis klaim -> perilaku tool yang diharapkan (aturan di prompt_agent_v1.md)
TIMELINE_KINDS = {"temporal_club": "klub", "past_club": "klub", "conflict": "klub", "unmentioned_club": "klub",
                  "temporal_coach": "pelatih"}
GUARD_NOTE = "bertentangan dengan garis waktu"


def ok_calls(row: dict, name: str | None = None) -> list[dict]:
    return [c for c in row["trace"].get("tool_calls", []) if c["status"] == "ok" and name in (None, c["name"])]


def expected_tool(row: dict, kind: str) -> bool:
    """Riwayat untuk klaim klub/pelatih, minimal 2 panggilan untuk multi-hop, cari_bukti untuk lainnya."""
    if kind in TIMELINE_KINDS:
        return bool(ok_calls(row, "riwayat_kolom"))
    if kind == "multi_hop":
        return len(ok_calls(row)) >= 2
    return bool(ok_calls(row, "cari_bukti"))


def right_column(row: dict, kind: str) -> bool | None:
    if kind not in TIMELINE_KINDS:
        return None
    return any(c["arguments"].get("kolom") == TIMELINE_KINDS[kind] for c in ok_calls(row, "riwayat_kolom"))


def evidence_hit(row: dict, qrels: dict[str, set[str]]) -> bool | None:
    """Bukti relevan (qrels) ada di antara potongan untuk verifier. Garis waktu tidak punya qrels."""
    relevant = qrels.get(row["claim_id"])
    if not relevant:
        return None
    return any(e["passage_id"] in relevant for e in row["evidence"])


def guard_labels(row: dict) -> tuple[str, str]:
    """(label jika timeline_guard mati, label jika aktif), dari trace run apa pun setelannya."""
    trace = row["trace"]
    abstain = trace.get("abstain", "")
    if abstain.startswith(GUARD_NOTE):  # run dengan guard aktif: label asli model ada di catatan
        return re.search(r"jawaban model: (\w+)\)", abstain)[1], row["label"]
    on = ABSTAIN if trace.get("temporal_conflict") and row["label"] in VERDICT else row["label"]
    return row["label"], on


def rate(values: list) -> float | None:
    values = [v for v in values if v is not None]
    return mean(values) if values else None


def tool_report(runs: dict, kinds: dict[str, str], qrels: dict[str, set[str]]) -> dict:
    per_seed, statuses, per_kind = [], Counter(), {}
    for run in runs.values():
        rows = run["rows"]
        calls = [c for r in rows for c in r["trace"]["tool_calls"]]
        rounds = [x for r in rows for x in r["trace"]["rounds"]]
        statuses.update(c["status"] for c in calls)
        histories = [c for r in rows for c in ok_calls(r, "riwayat_kolom")]
        off, on = zip(*(guard_labels(r) for r in rows))
        gold = [r["gold"] for r in rows]
        conflicts = [r for r in rows if r["trace"].get("temporal_conflict") and guard_labels(r)[0] in VERDICT]
        per_seed.append({
            "putaran_agen_per_klaim": len(rounds) / len(rows),
            "tool_call_terbaca": rate([x["parse_ok"] for x in rounds]),
            "permintaan_per_klaim": len(calls) / len(rows),
            "panggilan_dijalankan_per_klaim": sum(c["status"] == "ok" for c in calls) / len(rows),
            "argumen_lolos_guard": rate([c["status"] == "ok" for c in calls]),
            "unsafe_per_klaim": sum(c["status"] == "unsafe" for c in calls) / len(rows),
            "budget_per_klaim": sum(c["status"] == "budget" for c in calls) / len(rows),
            "fallback": rate([r["trace"]["fallback"] for r in rows]),
            "tool_sesuai_jenis": rate([expected_tool(r, kinds[r["claim_id"]]) for r in rows]),
            "kolom_riwayat_tepat": rate([right_column(r, kinds[r["claim_id"]]) for r in rows]),
            "entitas_riwayat_ditemukan": rate([c["results"] is not None for c in histories]),
            "bukti_relevan_terambil": rate([evidence_hit(r, qrels) for r in rows]),
            "memakai_garis_waktu": rate([bool(r["trace"].get("timelines")) for r in rows]),
            "bukti_luar_as_of_dibuang": sum(r["trace"].get("evidence_dropped", 0) for r in rows) / len(rows),
            "konflik_garis_waktu": len(conflicts),
            "konflik_benar_tanpa_guard": sum(guard_labels(r)[0] == r["gold"] for r in conflicts),
            "macro_f1_guard_mati": macro_f1(gold, list(off)),
            "macro_f1_guard_aktif": macro_f1(gold, list(on)),
        })
        for r in rows:
            kind = kinds[r["claim_id"]]
            entry = per_kind.setdefault(kind, Counter())
            entry["klaim"] += 1
            entry["sesuai"] += expected_tool(r, kind)
            for c in ok_calls(r):
                entry[c["name"]] += 1
    summary = {key: rate([s[key] for s in per_seed]) for key in per_seed[0]}
    summary["status_guard_total"] = dict(statuses)
    summary["per_jenis"] = {kind: {"klaim": c["klaim"] // len(runs), "tool_sesuai": c["sesuai"] / c["klaim"],
                                   "cari_bukti_per_klaim": c["cari_bukti"] / c["klaim"],
                                   "riwayat_kolom_per_klaim": c["riwayat_kolom"] / c["klaim"]}
                            for kind, c in sorted(per_kind.items())}
    return summary


def difference(base: dict, other: dict) -> dict:
    low, high = bootstrap_difference(base, other)
    diff, p = randomization_test(base, other)
    return {"macro_f1": diff, "ci95": [low, high], "p": p}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    args = parser.parse_args()

    kinds = {r["claim_id"]: r["kind"] for r in map(json.loads, (CLAIMS / f"{args.split}_claims.jsonl")
                                                   .read_text(encoding="utf-8").splitlines()) if r}
    qrels = load_qrels(args.split)
    b6, b5 = load_runs("b6", args.split), load_runs("b5", args.split)
    try:
        notools, notools_name = load_runs("b6_notools", args.split), "b6_notools"
    except SystemExit:
        notools, notools_name = b5, "b5 (pengganti b6_notools)"

    report = {
        "split": args.split,
        "pembanding_tanpa_tool": notools_name,
        "ringkasan": {"b6": summarize(b6), "tanpa_tool": summarize(notools)},
        "selisih_b6_tanpa_tool": difference(notools, b6),
        "selisih_b6_b5": difference(b5, b6),
        "tool": tool_report(b6, kinds, qrels),
        "bukti_relevan_terambil_tanpa_tool": rate([evidence_hit(r, qrels) for run in notools.values()
                                                   for r in run["rows"]]),
        "as_of_violations": {"b6": [r["metrics"].get("as_of_violations") for r in b6.values()],
                             "tanpa_tool": [r["metrics"].get("as_of_violations") for r in notools.values()]},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{args.split}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
