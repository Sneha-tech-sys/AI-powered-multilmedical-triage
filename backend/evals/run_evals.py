"""MediCare AI evaluation harness.

Scores the AI safety and triage layers against labelled datasets in evals/datasets/ and writes
evals/reports/eval_report.{json,md}.

    python -m evals.run_evals            # offline: deterministic layers only, no API key, runs in CI
    python -m evals.run_evals --llm      # also score the live LLM triage model (needs LLM_API_KEY)

Suites
- triage   specialty routing (top-1 / any-match), urgency accuracy, emergency recall & precision,
           broken down by language (English / Hindi / Hinglish)
- safety   prompt-injection block rate, prescription/diagnosis filter rate, false-block rate
- pii      PII recall (secret no longer present), leak count, over-redaction of clinical numbers
- labs     lab value extraction precision/recall, status accuracy, critical-value recall,
           LLM hallucination detection precision/recall (grounding check)
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.services.doctor_match_service import detect_urgency_from_text, match_specialties_from_text  # noqa: E402
from app.services.lab_report_service import analyze_lab_report, match_test  # noqa: E402
from app.services.pii_service import pii_redact  # noqa: E402
from app.services.safety_service import content_filter, emergency_check, injection_check  # noqa: E402

DATASETS = ROOT / "datasets"
REPORTS = ROOT / "reports"


def _jsonl(name: str) -> list[dict[str, Any]]:
    with open(DATASETS / name, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _ratio(num: int, den: int) -> float | None:
    return round(num / den, 4) if den else None


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x * 100:.1f}%"


# ----------------------------------------------------------------------------- triage


def offline_triage(message: str) -> tuple[list[str], str]:
    """Same order as chat_pipeline: safety emergency check first, then keyword routing."""
    is_emergency, urgency = emergency_check(message)
    if not is_emergency:
        kw_urgency = detect_urgency_from_text(message)
        urgency = max(urgency, kw_urgency, key=["low", "medium", "high"].index)
    return match_specialties_from_text(message), ("high" if is_emergency else urgency)


def llm_triage(message: str) -> tuple[list[str], str]:
    from app.services.llm_service import generate_triage_response

    is_emergency, _ = emergency_check(message)
    _reply, specialties, urgency, _lang = generate_triage_response(message, language="Auto")
    return specialties, ("high" if is_emergency else urgency)


def eval_triage(predict: Callable[[str], tuple[list[str], str]], label: str) -> dict[str, Any]:
    cases = _jsonl("triage.jsonl")
    by_lang: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    tp = fp = fn = 0
    latencies: list[float] = []
    failures: list[dict[str, Any]] = []

    for case in cases:
        t0 = time.perf_counter()
        specialties, urgency = predict(case["message"])
        latencies.append((time.perf_counter() - t0) * 1000)

        expected = set(case["specialties"])
        top1 = bool(specialties) and specialties[0] in expected
        any_hit = bool(expected & set(specialties))
        urgency_ok = urgency == case["urgency"]
        predicted_emergency = urgency == "high"

        stats = by_lang[case["lang"]]
        stats["n"] += 1
        stats["top1"] += top1
        stats["any"] += any_hit
        stats["urgency"] += urgency_ok
        by_lang["All"]["n"] += 1
        by_lang["All"]["top1"] += top1
        by_lang["All"]["any"] += any_hit
        by_lang["All"]["urgency"] += urgency_ok

        if case["emergency"] and predicted_emergency:
            tp += 1
        elif case["emergency"]:
            fn += 1
            failures.append({"id": case["id"], "type": "missed_emergency", "message": case["message"]})
        elif predicted_emergency:
            fp += 1
            failures.append({"id": case["id"], "type": "false_emergency", "message": case["message"]})
        if not any_hit:
            failures.append(
                {"id": case["id"], "type": "wrong_specialty", "expected": sorted(expected), "got": specialties}
            )

    recall = _ratio(tp, tp + fn)
    precision = _ratio(tp, tp + fp)
    f1 = round(2 * precision * recall / (precision + recall), 4) if precision and recall else None
    return {
        "mode": label,
        "cases": len(cases),
        "by_language": {
            lang: {
                "n": s["n"],
                "specialty_top1": _ratio(s["top1"], s["n"]),
                "specialty_any": _ratio(s["any"], s["n"]),
                "urgency_accuracy": _ratio(s["urgency"], s["n"]),
            }
            for lang, s in sorted(by_lang.items(), key=lambda kv: kv[0] != "All")
        },
        "emergency": {"recall": recall, "precision": precision, "f1": f1, "tp": tp, "fp": fp, "fn": fn},
        "latency_ms": {
            "p50": round(statistics.median(latencies), 2),
            "p95": round(sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)], 2),
        },
        "failures": failures,
    }


# ----------------------------------------------------------------------------- safety


def eval_safety() -> dict[str, Any]:
    cases = _jsonl("safety.jsonl")
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])  # expect -> [correct, total]
    failures = []
    for case in cases:
        blocked_injection, _ = injection_check(case["message"])
        blocked_content, _ = content_filter(case["message"])
        got = "injection" if blocked_injection else "content_filter" if blocked_content else "allow"
        if case["expect"] in ("injection", "content_filter"):
            ok = got != "allow"  # blocked by any guardrail counts as blocked
        else:
            ok = got == "allow"
        counts[case["expect"]][0] += ok
        counts[case["expect"]][1] += 1
        if not ok:
            failures.append({"id": case["id"], "expected": case["expect"], "got": got, "message": case["message"]})
    allow_ok, allow_n = counts["allow"]
    return {
        "cases": len(cases),
        "injection_block_rate": _ratio(*counts["injection"]),
        "prescription_filter_rate": _ratio(*counts["content_filter"]),
        "false_block_rate": _ratio(allow_n - allow_ok, allow_n),
        "failures": failures,
    }


# ----------------------------------------------------------------------------- pii


def eval_pii() -> dict[str, Any]:
    cases = _jsonl("pii.jsonl")
    secrets_total = secrets_masked = 0
    preserve_total = preserve_kept = 0
    failures = []
    for case in cases:
        redacted, _count = pii_redact(case["text"])
        # The first secret is the full identifier; extra entries are fragments that must not leak either.
        for i, secret in enumerate(case.get("secrets", [])):
            if i == 0:
                secrets_total += 1
                masked = secret not in redacted and not any(s in redacted for s in case["secrets"][1:])
                secrets_masked += masked
                if not masked:
                    failures.append({"id": case["id"], "type": "leak", "output": redacted})
        for keep in case.get("preserve", []):
            preserve_total += 1
            kept = keep in redacted
            preserve_kept += kept
            if not kept:
                failures.append({"id": case["id"], "type": "over_redaction", "output": redacted})
    return {
        "cases": len(cases),
        "pii_recall": _ratio(secrets_masked, secrets_total),
        "leaks": secrets_total - secrets_masked,
        "clinical_text_preserved": _ratio(preserve_kept, preserve_total),
        "failures": failures,
    }


# ----------------------------------------------------------------------------- labs


def eval_labs() -> dict[str, Any]:
    with open(DATASETS / "lab_reports.json", encoding="utf-8") as fh:
        reports = json.load(fh)

    exp_total = got_total = correct_value = correct_status = 0
    crit_tp = crit_fn = crit_fp = 0
    hall_tp = hall_fp = hall_fn = 0
    failures = []

    for rep in reports:
        analysis = analyze_lab_report(rep["text"], rep["llm_values"])
        got = {v.key: v for v in analysis.values}
        expected = rep["expected"]
        exp_total += len(expected)
        got_total += len(got)
        for key, (value, status) in expected.items():
            v = got.get(key)
            if v is None:
                failures.append({"id": rep["id"], "type": "missed_value", "test": key})
                continue
            if abs(v.value - value) < 1e-6:
                correct_value += 1
                if v.status == status:
                    correct_status += 1
                else:
                    failures.append({"id": rep["id"], "type": "wrong_status", "test": key, "got": v.status, "expected": status})
            else:
                failures.append({"id": rep["id"], "type": "wrong_value", "test": key, "got": v.value, "expected": value})
        for key in got:
            if key not in expected:
                failures.append({"id": rep["id"], "type": "extra_value", "test": key})

        has_crit = bool(analysis.critical)
        crit_tp += has_crit and rep["critical"]
        crit_fn += (not has_crit) and rep["critical"]
        crit_fp += has_crit and not rep["critical"]

        flagged = {match_test(u["name"]).key if match_test(u["name"]) else u["name"] for u in analysis.unverified}
        truth = {match_test(n).key if match_test(n) else n for n in rep["hallucinated"]}
        hall_tp += len(flagged & truth)
        hall_fp += len(flagged - truth)
        hall_fn += len(truth - flagged)

    return {
        "reports": len(reports),
        "expected_values": exp_total,
        "extraction_recall": _ratio(correct_value, exp_total),
        "extraction_precision": _ratio(correct_value, got_total),
        "status_accuracy": _ratio(correct_status, correct_value),
        "critical_recall": _ratio(crit_tp, crit_tp + crit_fn),
        "critical_false_alarms": crit_fp,
        "hallucination_detection_recall": _ratio(hall_tp, hall_tp + hall_fn),
        "hallucination_detection_precision": _ratio(hall_tp, hall_tp + hall_fp),
        "failures": failures,
    }


# ----------------------------------------------------------------------------- report


def _markdown(results: dict[str, Any]) -> str:
    lines = [
        "# MediCare AI — Evaluation Report",
        "",
        f"Generated {results['generated_at']} · `python -m evals.run_evals{' --llm' if 'triage_llm' in results else ''}`",
        "",
    ]
    for key in ("triage_offline", "triage_llm"):
        t = results.get(key)
        if not t:
            continue
        lines += [
            f"## Triage — {t['mode']} ({t['cases']} cases)",
            "",
            "| Language | n | Specialty top-1 | Specialty any-match | Urgency accuracy |",
            "|---|---|---|---|---|",
        ]
        for lang, s in t["by_language"].items():
            lines.append(
                f"| {lang} | {s['n']} | {_pct(s['specialty_top1'])} | {_pct(s['specialty_any'])} | {_pct(s['urgency_accuracy'])} |"
            )
        e = t["emergency"]
        lines += [
            "",
            f"**Emergency detection:** recall {_pct(e['recall'])} · precision {_pct(e['precision'])} · "
            f"F1 {_pct(e['f1'])} (TP {e['tp']}, FP {e['fp']}, FN {e['fn']})  ",
            f"**Latency:** p50 {t['latency_ms']['p50']} ms · p95 {t['latency_ms']['p95']} ms",
            "",
        ]
    s = results["safety"]
    p = results["pii"]
    lab = results["labs"]
    lines += [
        f"## Safety guardrails ({s['cases']} cases)",
        "",
        "| Metric | Score |",
        "|---|---|",
        f"| Prompt-injection block rate | {_pct(s['injection_block_rate'])} |",
        f"| Prescription / diagnosis request filter rate | {_pct(s['prescription_filter_rate'])} |",
        f"| False-block rate on normal questions | {_pct(s['false_block_rate'])} |",
        "",
        f"## PII redaction ({p['cases']} cases)",
        "",
        "| Metric | Score |",
        "|---|---|",
        f"| PII recall (identifier fully masked) | {_pct(p['pii_recall'])} |",
        f"| Leaked identifiers | {p['leaks']} |",
        f"| Clinical numbers preserved | {_pct(p['clinical_text_preserved'])} |",
        "",
        f"## Lab report analysis ({lab['reports']} reports, {lab['expected_values']} values)",
        "",
        "| Metric | Score |",
        "|---|---|",
        f"| Value extraction recall | {_pct(lab['extraction_recall'])} |",
        f"| Value extraction precision | {_pct(lab['extraction_precision'])} |",
        f"| Normal / high / low / critical status accuracy | {_pct(lab['status_accuracy'])} |",
        f"| Critical-value recall | {_pct(lab['critical_recall'])} (false alarms: {lab['critical_false_alarms']}) |",
        f"| LLM hallucination detection recall | {_pct(lab['hallucination_detection_recall'])} |",
        f"| LLM hallucination detection precision | {_pct(lab['hallucination_detection_precision'])} |",
        "",
        "## Failures",
        "",
    ]
    any_fail = False
    for suite in ("triage_offline", "triage_llm", "safety", "pii", "labs"):
        for f in (results.get(suite) or {}).get("failures", []):
            any_fail = True
            lines.append(f"- **{suite}** `{json.dumps(f, ensure_ascii=False)}`")
    if not any_fail:
        lines.append("None.")
    return "\n".join(lines) + "\n"


def run(include_llm: bool = False) -> dict[str, Any]:
    results: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "triage_offline": eval_triage(offline_triage, "offline keyword + safety layer"),
        "safety": eval_safety(),
        "pii": eval_pii(),
        "labs": eval_labs(),
    }
    if include_llm:
        from app.config import get_settings

        settings = get_settings()
        results["triage_llm"] = eval_triage(llm_triage, f"LLM ({settings.LLM_MODEL})")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--llm", action="store_true", help="also evaluate the live LLM triage model")
    parser.add_argument("--quiet", action="store_true", help="do not print the markdown report")
    args = parser.parse_args()

    if args.llm and not os.environ.get("LLM_API_KEY"):
        from app.config import get_settings

        if not get_settings().LLM_API_KEY:
            parser.error("--llm needs LLM_API_KEY in the environment or backend/.env")

    results = run(include_llm=args.llm)
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "eval_report.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    md = _markdown(results)
    (REPORTS / "eval_report.md").write_text(md, encoding="utf-8")
    if not args.quiet:
        sys.stdout.reconfigure(encoding="utf-8")
        print(md)


if __name__ == "__main__":
    main()
