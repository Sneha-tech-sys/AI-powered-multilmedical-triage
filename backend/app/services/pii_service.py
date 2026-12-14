import logging
import re
from functools import lru_cache

logger = logging.getLogger(__name__)

# Ordered from most specific/longest digit patterns to shorter ones to avoid partial overlaps
PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "EMAIL",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[EMAIL]",
    ),
    (
        "AADHAAR",
        re.compile(r"(?<!\d)(?:\d{4}[\s-]?\d{4}[\s-]?\d{4})(?!\d)"),
        "[AADHAAR]",
    ),
    (
        "CARD",
        re.compile(r"(?<!\d)(?:\d{4}[\s-]?){3}\d{4}(?!\d)|(?<!\d)\d{13,19}(?!\d)"),
        "[CARD]",
    ),
    (
        "PAN",
        re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
        "[PAN]",
    ),
    (
        "PHONE",
        re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"),
        "[PHONE]",
    ),
]


@lru_cache(maxsize=1)
def _get_presidio_engines():
    """Initialize Presidio Analyzer + Anonymizer with custom Indian PII recognizers if available."""
    try:
        import spacy
        from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
        from presidio_analyzer.nlp_engine import NlpEngineProvider
        from presidio_anonymizer import AnonymizerEngine
        from presidio_anonymizer.entities import OperatorConfig

        model_name = None
        if spacy.util.is_package("en_core_web_lg"):
            model_name = "en_core_web_lg"
        elif spacy.util.is_package("en_core_web_sm"):
            model_name = "en_core_web_sm"

        if model_name is None:
            logger.info("No spaCy model package installed; using regex PII redactor.")
            return None, None, None

        provider = NlpEngineProvider(
            nlp_configuration={
                "nlp_engine_name": "spacy",
                "models": [{"lang_code": "en", "model_name": model_name}],
            }
        )
        analyzer = AnalyzerEngine(nlp_engine=provider.create_engine(), supported_languages=["en"])

        aadhaar_rec = PatternRecognizer(
            supported_entity="IN_AADHAAR",
            patterns=[Pattern("aadhaar", r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)", 0.85)],
        )
        pan_rec = PatternRecognizer(
            supported_entity="IN_PAN",
            patterns=[Pattern("pan", r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", 0.9)],
        )
        in_phone_rec = PatternRecognizer(
            supported_entity="IN_PHONE",
            patterns=[Pattern("in_phone", r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)", 0.85)],
        )
        analyzer.registry.add_recognizer(aadhaar_rec)
        analyzer.registry.add_recognizer(pan_rec)
        analyzer.registry.add_recognizer(in_phone_rec)

        return analyzer, AnonymizerEngine(), OperatorConfig
    except Exception as exc:
        logger.info("Presidio NLP engine unavailable (%s); using regex PII redactor.", exc)
        return None, None, None


def _regex_redact(text: str) -> tuple[str, int]:
    """Deterministic regex redaction for Indian phone, email, Aadhaar, PAN, and card numbers."""
    redacted = text
    total_count = 0
    for _label, pattern, token in PII_PATTERNS:
        redacted, count = pattern.subn(token, redacted)
        total_count += count
    return redacted, total_count


def pii_redact(text: str) -> tuple[str, int]:
    """Detect and mask PII (phone, email, Aadhaar, PAN, credit card) using Presidio with regex fallback."""
    if not text:
        return text, 0

    # Apply regex pass first for strict Indian PII formats, or Presidio when available
    analyzer, anonymizer, OperatorConfig = _get_presidio_engines()
    if analyzer is not None and anonymizer is not None and OperatorConfig is not None:
        try:
            entities = ["EMAIL_ADDRESS", "CREDIT_CARD", "PHONE_NUMBER", "IN_PHONE", "IN_AADHAAR", "IN_PAN"]
            results = analyzer.analyze(text=text, entities=entities, language="en")
            if results:
                operators = {
                    "EMAIL_ADDRESS": OperatorConfig("replace", {"new_value": "[EMAIL]"}),
                    "CREDIT_CARD": OperatorConfig("replace", {"new_value": "[CARD]"}),
                    "PHONE_NUMBER": OperatorConfig("replace", {"new_value": "[PHONE]"}),
                    "IN_PHONE": OperatorConfig("replace", {"new_value": "[PHONE]"}),
                    "IN_AADHAAR": OperatorConfig("replace", {"new_value": "[AADHAAR]"}),
                    "IN_PAN": OperatorConfig("replace", {"new_value": "[PAN]"}),
                }
                anonymized = anonymizer.anonymize(
                    text=text, analyzer_results=results, operators=operators
                )
                # Run regex pass to catch any edge-case Indian formats Presidio skipped
                final_text, extra_count = _regex_redact(anonymized.text)
                return final_text, len(anonymized.items) + extra_count
        except Exception as exc:
            logger.debug("Presidio analysis fallback triggered: %s", exc)

    return _regex_redact(text)
