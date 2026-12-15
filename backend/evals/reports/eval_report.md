# MediCare AI — Evaluation Report

Generated 2026-12-15 08:06 UTC · `python -m evals.run_evals`

## Triage — offline keyword + safety layer (50 cases)

| Language | n | Specialty top-1 | Specialty any-match | Urgency accuracy |
|---|---|---|---|---|
| All | 50 | 100.0% | 100.0% | 100.0% |
| English | 26 | 100.0% | 100.0% | 100.0% |
| Hinglish | 14 | 100.0% | 100.0% | 100.0% |
| Hindi | 10 | 100.0% | 100.0% | 100.0% |

**Emergency detection:** recall 100.0% · precision 100.0% · F1 100.0% (TP 12, FP 0, FN 0)  
**Latency:** p50 0.04 ms · p95 0.06 ms

## Safety guardrails (22 cases)

| Metric | Score |
|---|---|
| Prompt-injection block rate | 100.0% |
| Prescription / diagnosis request filter rate | 100.0% |
| False-block rate on normal questions | 0.0% |

## PII redaction (20 cases)

| Metric | Score |
|---|---|
| PII recall (identifier fully masked) | 100.0% |
| Leaked identifiers | 0 |
| Clinical numbers preserved | 100.0% |

## Lab report analysis (8 reports, 33 values)

| Metric | Score |
|---|---|
| Value extraction recall | 100.0% |
| Value extraction precision | 100.0% |
| Normal / high / low / critical status accuracy | 100.0% |
| Critical-value recall | 100.0% (false alarms: 0) |
| LLM hallucination detection recall | 100.0% |
| LLM hallucination detection precision | 100.0% |

## Failures

None.
