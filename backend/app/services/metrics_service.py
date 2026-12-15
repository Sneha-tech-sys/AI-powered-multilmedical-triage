from prometheus_client import Counter, Gauge, Histogram

ai_chat_requests_total = Counter(
    "ai_chat_requests_total",
    "Total AI medical triage chat requests processed",
    ["language"],
)

llm_response_latency_seconds = Histogram(
    "llm_response_latency_seconds",
    "Latency of LLM triage completion calls in seconds",
    buckets=(0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 20.0),
)

bookings_total = Counter(
    "bookings_total",
    "Total appointment booking attempts by outcome status",
    ["status"],
)

emergency_flags_total = Counter(
    "emergency_flags_total",
    "Total high-urgency emergency flags triggered during chat triage",
)

pii_redactions_total = Counter(
    "pii_redactions_total",
    "Total PII entities masked before LLM processing",
)

active_chat_sessions = Gauge(
    "active_chat_sessions",
    "Current count of tracked AI triage chat sessions",
)


def record_chat_request(language: str) -> None:
    ai_chat_requests_total.labels(language=(language or "Unknown")).inc()


def observe_llm_latency(seconds: float) -> None:
    llm_response_latency_seconds.observe(max(0.0, float(seconds)))


def record_booking(status: str) -> None:
    bookings_total.labels(status=(status or "unknown")).inc()


def record_emergency_flag() -> None:
    emergency_flags_total.inc()


def record_pii_redaction(count: int) -> None:
    if count > 0:
        pii_redactions_total.inc(count)


def set_active_chat_sessions(count: int) -> None:
    active_chat_sessions.set(max(0, int(count)))


lab_values_parsed_total = Counter(
    "lab_values_parsed_total",
    "Lab values extracted and classified from uploaded reports",
)

lab_values_unverified_total = Counter(
    "lab_values_unverified_total",
    "LLM-reported lab values not found in the source document (possible hallucinations)",
)

lab_critical_reports_total = Counter(
    "lab_critical_reports_total",
    "Uploaded reports containing at least one critical lab value",
)


def record_lab_analysis(parsed: int, unverified: int, critical: bool) -> None:
    lab_values_parsed_total.inc(parsed)
    lab_values_unverified_total.inc(unverified)
    if critical:
        lab_critical_reports_total.inc()
