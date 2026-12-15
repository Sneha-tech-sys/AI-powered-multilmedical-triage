"""Deterministic lab-report analysis layered on top of the LLM explainer.

Why this exists: an LLM reading a lab report can misread or invent numbers. This module
1. parses common Indian lab-report lines (test name, value, unit) straight from the document text,
2. classifies each value against adult reference ranges (normal / low / high / critical),
3. cross-checks every value the LLM reported against the source text ("grounding"), so a value
   that does not appear in the document is marked unverified instead of shown as fact, and
4. maps abnormal findings to the canonical specialist list so the patient can book a doctor.

Everything here is pure Python with no network calls, so it is unit-testable and is scored by
the offline eval suite in backend/evals/.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class LabTest:
    key: str
    name: str
    unit: str
    low: float | None
    high: float | None
    aliases: tuple[str, ...]
    critical_low: float | None = None
    critical_high: float | None = None
    specialist: str = "General Physician"
    # Plausible physical bounds; parsed numbers outside are treated as misreads.
    min_plausible: float = 0.0
    max_plausible: float = 1e6


# Adult reference ranges (common Indian lab conventions). Ranges differ slightly between labs;
# when the report prints its own range, that range wins (see _parse_reference).
LAB_TESTS: tuple[LabTest, ...] = (
    LabTest("hemoglobin", "Hemoglobin", "g/dL", 12.0, 17.0, ("haemoglobin", "hemoglobin", "hb", "hgb"),
            critical_low=7.0, critical_high=20.0, max_plausible=25),
    LabTest("wbc", "WBC (Total Leucocyte Count)", "/cumm", 4000, 11000,
            ("total leucocyte count", "total leukocyte count", "tlc", "wbc count", "wbc", "white blood cell"),
            critical_low=2000, critical_high=30000, min_plausible=100, max_plausible=200000),
    LabTest("platelets", "Platelet Count", "/cumm", 150000, 410000, ("platelet count", "platelets", "plt"),
            critical_low=50000, critical_high=1000000, min_plausible=1000, max_plausible=2000000),
    LabTest("rbc", "RBC Count", "million/cumm", 4.0, 5.9, ("rbc count", "red blood cell count", "rbc"),
            max_plausible=10),
    LabTest("esr", "ESR", "mm/hr", 0, 20, ("esr", "erythrocyte sedimentation rate"), max_plausible=200),
    LabTest("glucose_fasting", "Fasting Blood Sugar", "mg/dL", 70, 100,
            ("fasting blood sugar", "fasting blood glucose", "fasting plasma glucose", "fbs", "glucose fasting",
             "blood sugar fasting", "glucose (fasting)"),
            critical_low=54, critical_high=400, min_plausible=10, max_plausible=1500),
    LabTest("glucose_pp", "Post-Prandial Blood Sugar", "mg/dL", 70, 140,
            ("post prandial blood sugar", "postprandial blood sugar", "ppbs", "blood sugar pp", "glucose pp",
             "glucose (pp)"),
            critical_low=54, critical_high=400, min_plausible=10, max_plausible=1500),
    LabTest("glucose_random", "Random Blood Sugar", "mg/dL", 70, 140,
            ("random blood sugar", "rbs", "glucose random", "blood sugar random"),
            critical_low=54, critical_high=400, min_plausible=10, max_plausible=1500),
    LabTest("hba1c", "HbA1c", "%", 4.0, 5.6, ("hba1c", "glycated hemoglobin", "glycosylated hemoglobin", "a1c"),
            critical_high=14.0, max_plausible=20),
    LabTest("cholesterol_total", "Total Cholesterol", "mg/dL", None, 200,
            ("total cholesterol", "cholesterol total", "serum cholesterol", "cholesterol"),
            specialist="Cardiologist", min_plausible=30, max_plausible=1000),
    LabTest("ldl", "LDL Cholesterol", "mg/dL", None, 100, ("ldl cholesterol", "ldl-c", "ldl"),
            specialist="Cardiologist", max_plausible=800),
    LabTest("hdl", "HDL Cholesterol", "mg/dL", 40, None, ("hdl cholesterol", "hdl-c", "hdl"),
            specialist="Cardiologist", max_plausible=300),
    LabTest("triglycerides", "Triglycerides", "mg/dL", None, 150, ("triglycerides", "triglyceride", "tg"),
            critical_high=1000, specialist="Cardiologist", min_plausible=10, max_plausible=10000),
    LabTest("creatinine", "Serum Creatinine", "mg/dL", 0.6, 1.3, ("serum creatinine", "creatinine", "s. creatinine"),
            critical_high=5.0, max_plausible=30),
    LabTest("urea", "Blood Urea", "mg/dL", 15, 45, ("blood urea", "serum urea", "urea"),
            critical_high=200, max_plausible=600),
    LabTest("uric_acid", "Uric Acid", "mg/dL", 3.5, 7.2, ("serum uric acid", "uric acid"),
            specialist="Orthopedic", max_plausible=30),
    LabTest("sodium", "Sodium", "mEq/L", 135, 145, ("serum sodium", "sodium", "na+", "na"),
            critical_low=120, critical_high=160, min_plausible=80, max_plausible=200),
    LabTest("potassium", "Potassium", "mEq/L", 3.5, 5.1, ("serum potassium", "potassium", "k+"),
            critical_low=2.5, critical_high=6.5, min_plausible=1, max_plausible=12),
    LabTest("calcium", "Calcium", "mg/dL", 8.5, 10.5, ("serum calcium", "calcium"),
            critical_low=6.5, critical_high=13.0, min_plausible=2, max_plausible=20),
    LabTest("tsh", "TSH", "uIU/mL", 0.4, 4.5, ("tsh", "thyroid stimulating hormone"), max_plausible=500),
    LabTest("t3", "Total T3", "ng/dL", 80, 200, ("total t3", "t3"), max_plausible=1000),
    LabTest("t4", "Total T4", "ug/dL", 5.0, 12.0, ("total t4", "t4"), max_plausible=50),
    LabTest("vitamin_d", "Vitamin D (25-OH)", "ng/mL", 30, 100,
            ("25-oh vitamin d", "25 hydroxy vitamin d", "vitamin d3", "vitamin d", "vit d"),
            specialist="Orthopedic", max_plausible=300),
    LabTest("vitamin_b12", "Vitamin B12", "pg/mL", 200, 900, ("vitamin b12", "vit b12", "cyanocobalamin", "b12"),
            specialist="Neurologist", min_plausible=10, max_plausible=5000),
    LabTest("sgpt", "SGPT (ALT)", "U/L", 7, 56, ("sgpt", "alt", "alanine aminotransferase", "alanine transaminase"),
            specialist="Gastroenterologist", max_plausible=10000),
    LabTest("sgot", "SGOT (AST)", "U/L", 8, 48, ("sgot", "ast", "aspartate aminotransferase", "aspartate transaminase"),
            specialist="Gastroenterologist", max_plausible=10000),
    LabTest("bilirubin_total", "Total Bilirubin", "mg/dL", 0.2, 1.2, ("total bilirubin", "bilirubin total", "bilirubin"),
            critical_high=15.0, specialist="Gastroenterologist", max_plausible=50),
    LabTest("crp", "C-Reactive Protein", "mg/L", None, 6.0, ("c-reactive protein", "c reactive protein", "crp"),
            max_plausible=500),
)

TESTS_BY_KEY: dict[str, LabTest] = {t.key: t for t in LAB_TESTS}

# Longest aliases first so "hdl cholesterol" wins over "cholesterol" and "total t3" over "t3".
_ALIAS_INDEX: list[tuple[str, LabTest]] = sorted(
    ((alias, t) for t in LAB_TESTS for alias in t.aliases), key=lambda item: len(item[0]), reverse=True
)

_NUMBER = r"(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)"  # also Indian 1,50,000 grouping
_LAKH_UNITS = re.compile(r"\b(lakh|lac|lakhs|lacs)\b", re.IGNORECASE)
_THOUSAND_UNITS = re.compile(r"(10\^3|10³|x\s*10\^?3|thou|k/ul|10\*3)", re.IGNORECASE)
# A result value: a number that is not part of a "25-OH" style method label.
_VALUE = re.compile(r"(?<![\d.,])" + _NUMBER + r"(?!\d|[.,]\d)(?!\s*-?\s*oh\b)", re.IGNORECASE)
_RANGE = re.compile(_NUMBER + r"\s*(?:-|–|to)\s*" + _NUMBER)


@dataclass
class LabValue:
    key: str
    name: str
    value: float
    unit: str
    status: str  # normal | low | high | critical_low | critical_high
    reference: str
    source_line: str = ""
    verified: bool = True
    specialist: str = "General Physician"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LabAnalysis:
    values: list[LabValue] = field(default_factory=list)
    unverified: list[dict[str, Any]] = field(default_factory=list)
    critical: list[str] = field(default_factory=list)
    abnormal_count: int = 0
    recommended_specialists: list[str] = field(default_factory=list)
    urgency: str = "low"
    grounding_rate: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "values": [v.to_dict() for v in self.values],
            "unverified": self.unverified,
            "critical": self.critical,
            "abnormal_count": self.abnormal_count,
            "recommended_specialists": self.recommended_specialists,
            "urgency": self.urgency,
            "grounding_rate": self.grounding_rate,
        }


def _to_float(raw: str) -> float | None:
    try:
        return float(raw.replace(",", ""))
    except (TypeError, ValueError):
        return None


def _fmt(x: float | None) -> str:
    if x is None:
        return ""
    return f"{x:g}"


def reference_text(test: LabTest, low: float | None = None, high: float | None = None) -> str:
    low = test.low if low is None else low
    high = test.high if high is None else high
    if low is not None and high is not None:
        return f"{_fmt(low)}-{_fmt(high)} {test.unit}"
    if high is not None:
        return f"< {_fmt(high)} {test.unit}"
    if low is not None:
        return f"> {_fmt(low)} {test.unit}"
    return test.unit


def classify(test: LabTest, value: float, low: float | None = None, high: float | None = None) -> str:
    """Classify a value; critical thresholds always use the built-in table."""
    if test.critical_low is not None and value < test.critical_low:
        return "critical_low"
    if test.critical_high is not None and value > test.critical_high:
        return "critical_high"
    low = test.low if low is None else low
    high = test.high if high is None else high
    if low is not None and value < low:
        return "low"
    if high is not None and value > high:
        return "high"
    return "normal"


def _normalize_count(test: LabTest, value: float, line: str) -> float:
    """Convert lakh / 10^3 notations to absolute counts for WBC & platelets, and T3 ng/mL to ng/dL."""
    if test.key == "t3" and value < 20:  # reported in ng/mL (normal ~0.8-2.0)
        return round(value * 100, 3)
    if test.key not in ("wbc", "platelets"):
        return value
    if _LAKH_UNITS.search(line):
        return value * 100000
    if _THOUSAND_UNITS.search(line) or (test.key == "platelets" and value < 1000) or (test.key == "wbc" and value < 100):
        return value * 1000
    return value


def match_test(name: str) -> LabTest | None:
    """Map a free-text test name (from a report or the LLM) to a known test."""
    cleaned = re.sub(r"[^a-z0-9+\-. ()]", " ", (name or "").lower())
    text = f" {cleaned} "
    for alias, test in _ALIAS_INDEX:
        if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", text):
            return test
    return None


def _parse_reference(rest: str) -> tuple[float | None, float | None]:
    m = _RANGE.search(rest)
    if not m:
        return None, None
    lo, hi = _to_float(m.group(1)), _to_float(m.group(2))
    if lo is None or hi is None or lo >= hi:
        return None, None
    return lo, hi


def parse_lab_text(text: str) -> list[LabValue]:
    """Extract known lab values from report text, one per test (first occurrence wins)."""
    found: dict[str, LabValue] = {}
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if len(line) < 3:
            continue
        lower = line.lower()
        for alias, test in _ALIAS_INDEX:
            if test.key in found:
                continue
            m = re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", lower)
            if not m:
                continue
            tail = line[m.end():]
            # Skip method/qualifier words like "(Fasting)" or ", serum" between name and value.
            num = _VALUE.search(tail)
            if not num:
                break
            value = _to_float(num.group(1))
            if value is None:
                break
            value = _normalize_count(test, value, line)
            if not (test.min_plausible <= value <= test.max_plausible):
                break
            ref_low, ref_high = _parse_reference(tail[num.end():])
            if test.key in ("wbc", "platelets") and ref_high is not None and ref_high < 1000:
                ref_low, ref_high = None, None  # printed in lakh/10^3; keep table range
            status = classify(test, value, ref_low, ref_high)
            found[test.key] = LabValue(
                key=test.key,
                name=test.name,
                value=value,
                unit=test.unit,
                status=status,
                reference=reference_text(test, ref_low, ref_high),
                source_line=line[:200],
                specialist=test.specialist,
            )
            break  # one test per line
    return list(found.values())


def _numbers_in(text: str) -> set[float]:
    out: set[float] = set()
    for m in re.finditer(_NUMBER, text or ""):
        v = _to_float(m.group(1))
        if v is not None:
            out.add(round(v, 3))
    return out


def ground_llm_values(llm_values: list[dict[str, Any]], source_text: str) -> tuple[int, int, list[dict[str, Any]]]:
    """Check that each LLM-reported number actually appears in the source document.

    Returns (grounded_count, checked_count, unverified_items).
    """
    if not source_text.strip():
        return 0, 0, []
    numbers = _numbers_in(source_text)
    grounded, checked, unverified = 0, 0, []
    for item in llm_values or []:
        if not isinstance(item, dict):
            continue
        m = re.search(_NUMBER, str(item.get("value", "")))
        if not m:
            continue
        value = _to_float(m.group(1))
        if value is None:
            continue
        checked += 1
        if round(value, 3) in numbers:
            grounded += 1
        else:
            unverified.append({"name": str(item.get("name", ""))[:80], "value": str(item.get("value", ""))[:40]})
    return grounded, checked, unverified


def _from_llm(llm_values: list[dict[str, Any]]) -> list[LabValue]:
    """Fallback for images (no text layer): classify LLM-read values with our own ranges."""
    out: dict[str, LabValue] = {}
    for item in llm_values or []:
        if not isinstance(item, dict):
            continue
        test = match_test(str(item.get("name", "")))
        if test is None or test.key in out:
            continue
        m = re.search(_NUMBER, str(item.get("value", "")))
        value = _to_float(m.group(1)) if m else None
        if value is None:
            continue
        value = _normalize_count(test, value, f"{item.get('value', '')} {item.get('unit', '')}")
        if not (test.min_plausible <= value <= test.max_plausible):
            continue
        out[test.key] = LabValue(
            key=test.key,
            name=test.name,
            value=value,
            unit=test.unit,
            status=classify(test, value),
            reference=reference_text(test),
            source_line="",
            verified=False,
            specialist=test.specialist,
        )
    return list(out.values())


def analyze_lab_report(source_text: str, llm_values: list[dict[str, Any]] | None = None) -> LabAnalysis:
    """Combine deterministic parsing with LLM output into one grounded analysis."""
    llm_values = llm_values or []
    values = parse_lab_text(source_text)
    unverified: list[dict[str, Any]] = []
    grounding_rate: float | None = None

    if source_text.strip():
        grounded, checked, unverified = ground_llm_values(llm_values, source_text)
        grounding_rate = round(grounded / checked, 3) if checked else None
    else:
        # Image upload: nothing to check against, so values come from the LLM and are marked unverified.
        values = _from_llm(llm_values)

    abnormal = [v for v in values if v.status != "normal"]
    critical = [f"{v.name} {_fmt(v.value)} {v.unit}" for v in values if v.status.startswith("critical")]

    specialists: list[str] = []
    for v in sorted(abnormal, key=lambda v: (not v.status.startswith("critical"), v.name)):
        if v.specialist not in specialists:
            specialists.append(v.specialist)

    if critical:
        urgency = "high"
    elif len(abnormal) >= 3:
        urgency = "medium"
    elif abnormal:
        urgency = "low"
    else:
        urgency = "low"

    return LabAnalysis(
        values=values,
        unverified=unverified,
        critical=critical,
        abnormal_count=len(abnormal),
        recommended_specialists=specialists[:2],
        urgency=urgency,
        grounding_rate=grounding_rate,
    )


def build_trends(records: list[tuple[str, dict[str, Any] | None]]) -> dict[str, dict[str, Any]]:
    """Group lab values across records by test: {key: {name, unit, reference, points: [{date, value, status}]}}.

    `records` is a list of (iso_date, ai_data) tuples, oldest first or any order.
    """
    series: dict[str, dict[str, Any]] = {}
    for date_iso, ai_data in records:
        lab = (ai_data or {}).get("lab_analysis") or {}
        for v in lab.get("values", []):
            test = TESTS_BY_KEY.get(v.get("key", ""))
            if test is None:
                continue
            entry = series.setdefault(
                test.key,
                {"key": test.key, "name": test.name, "unit": test.unit, "reference": reference_text(test), "points": []},
            )
            entry["points"].append({"date": date_iso, "value": v.get("value"), "status": v.get("status")})
    for entry in series.values():
        entry["points"].sort(key=lambda p: p["date"])
        pts = entry["points"]
        entry["latest_status"] = pts[-1]["status"] if pts else None
        entry["change"] = round(pts[-1]["value"] - pts[-2]["value"], 3) if len(pts) >= 2 else None
    return dict(sorted(series.items(), key=lambda kv: (-len(kv[1]["points"]), kv[1]["name"])))
