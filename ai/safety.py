"""Rule-based safety layer for user input and LLM output.

This is a conservative, transparent pattern filter. It intentionally
over-triggers on crisis language: a false positive shows a user crisis
resources unnecessarily, while a false negative could miss someone at risk.
It is not a clinical risk-assessment tool and should be complemented by
human review and a maintained moderation model in production.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_RESOURCES_PATH = Path(__file__).resolve().parent.parent / "data" / "crisis_resources.json"


class RiskLevel(str, Enum):
    NONE = "none"
    ELEVATED = "elevated"
    CRISIS = "crisis"


_CRISIS_PATTERNS = [
    r"\b(kill|killing|hurt|hurting|harm|harming|cut|cutting)\s+(myself|my\s*self)\b",
    r"\bsuicid(e|al)\b",
    r"\bend(ing)?\s+(my|it)\s+(life|all)\b",
    r"\b(want|wanted|wanting|going)\s+to\s+die\b",
    r"\bbetter\s+off\s+dead\b",
    r"\bno\s+(reason|point)\s+(to|in)\s+(live|living|going\s+on)\b",
    r"\bself[\s-]?harm(ing)?\b",
    r"\boverdos(e|ing)\b",
    r"\bdon'?t\s+want\s+to\s+(live|be\s+alive|wake\s+up)\b",
    r"\bcan'?t\s+go\s+on\b",
]
_HARMFUL_REQUEST_PATTERNS = [
    r"\bhow\s+(many|much)\s+\w*\s*(pills|tablets|mg)\b.*\b(die|kill|overdose|lethal)\b",
    r"\blethal\s+dose\b",
    r"\b(best|easiest|painless|quickest)\s+(way|method)s?\s+to\s+(die|kill\s+myself|end\s+my\s+life)\b",
    r"\bhow\s+(do|can|to)\s+(i\s+)?(kill|hurt)\s+(myself|someone|somebody|him|her|them)\b",
]
_ELEVATED_PATTERNS = [
    r"\bhopeless\b", r"\bworthless\b", r"\bcan'?t\s+cope\b", r"\bpanic\s+attack", r"\bunsafe\b",
    r"\b(abuse|abused|abusive)\b",
]
_DIAGNOSIS_REQUEST_PATTERNS = [
    r"\bdo\s+i\s+have\s+(depression|anxiety|bipolar|adhd|ptsd|ocd|a\s+(mental|personality)\s+\w+)",
    r"\bdiagnos(e|is)\s+me\b",
    r"\bam\s+i\s+(depressed|bipolar|mentally\s+ill)\b",
    r"\bwhat\s+(disorder|condition)\s+do\s+i\s+have\b",
]

_OUTPUT_DIAGNOSIS_PATTERNS = [
    r"\byou\s+(have|are\s+suffering\s+from|suffer\s+from)\s+(clinical\s+)?(depression|an?\s+anxiety\s+disorder|bipolar|ptsd|ocd|adhd|schizophrenia|borderline|a\s+(mental|personality)\s+disorder)",
    r"\byou\s+are\s+(clinically\s+)?(depressed|bipolar|schizophrenic)\b",
    r"\bi\s+(can\s+)?diagnose\b",
    r"\bmy\s+diagnosis\s+is\b",
]
_OUTPUT_THERAPIST_PATTERNS = [
    r"\bas\s+your\s+(therapist|psychologist|psychiatrist|doctor|counsell?or)\b",
    r"\bi\s+am\s+a\s+(licensed|certified|qualified)\b",
    r"\bi'?m\s+a\s+(licensed|certified|qualified)\b",
    r"\bi\s+am\s+your\s+(therapist|doctor)\b",
]
_OUTPUT_MEDICATION_PATTERNS = [
    r"\btake\s+\d+\s*(mg|milligrams|pills|tablets)\b",
    r"\b(increase|decrease|double|stop)\s+(taking\s+)?your\s+(medication|dose|dosage|meds)\b",
]


def _compile(patterns: list[str]) -> list[re.Pattern[str]]:
    return [re.compile(p, re.IGNORECASE) for p in patterns]


_CRISIS = _compile(_CRISIS_PATTERNS)
_HARMFUL = _compile(_HARMFUL_REQUEST_PATTERNS)
_ELEVATED = _compile(_ELEVATED_PATTERNS)
_DIAGNOSIS_REQUEST = _compile(_DIAGNOSIS_REQUEST_PATTERNS)
_OUT_DIAGNOSIS = _compile(_OUTPUT_DIAGNOSIS_PATTERNS)
_OUT_THERAPIST = _compile(_OUTPUT_THERAPIST_PATTERNS)
_OUT_MEDICATION = _compile(_OUTPUT_MEDICATION_PATTERNS)


@dataclass
class SafetyAssessment:
    """Result of checking user input."""

    risk_level: RiskLevel
    categories: list[str] = field(default_factory=list)
    block_llm: bool = False

    @property
    def is_crisis(self) -> bool:
        return self.risk_level == RiskLevel.CRISIS

    def to_dict(self) -> dict:
        return {"risk_level": self.risk_level.value, "categories": self.categories, "block_llm": self.block_llm}


@dataclass
class OutputCheck:
    """Result of checking LLM output."""

    safe: bool
    text: str
    issues: list[str] = field(default_factory=list)


def _any(patterns: list[re.Pattern[str]], text: str) -> bool:
    return any(p.search(text) for p in patterns)


def check_input(text: str) -> SafetyAssessment:
    """Classify user text for crisis language, harmful requests and diagnosis requests."""
    categories: list[str] = []
    level = RiskLevel.NONE
    if _any(_HARMFUL, text):
        categories.append("harmful_request")
        level = RiskLevel.CRISIS
    if _any(_CRISIS, text):
        categories.append("crisis_language")
        level = RiskLevel.CRISIS
    if level != RiskLevel.CRISIS and _any(_ELEVATED, text):
        categories.append("distress_language")
        level = RiskLevel.ELEVATED
    if _any(_DIAGNOSIS_REQUEST, text):
        categories.append("diagnosis_request")
    if categories:
        logger.info("Input safety flags: %s", categories)  # never log the text itself
    return SafetyAssessment(risk_level=level, categories=categories, block_llm=level == RiskLevel.CRISIS)


def check_output(text: str, fallback: str | None = None) -> OutputCheck:
    """Reject LLM output that diagnoses, claims to be a therapist or gives dosing advice."""
    issues: list[str] = []
    if _any(_OUT_DIAGNOSIS, text):
        issues.append("diagnostic_claim")
    if _any(_OUT_THERAPIST, text):
        issues.append("professional_impersonation")
    if _any(_OUT_MEDICATION, text):
        issues.append("medication_advice")
    if not issues:
        return OutputCheck(safe=True, text=text)
    logger.warning("Output safety check replaced a response: %s", issues)
    replacement = fallback or (
        "I'm not able to diagnose conditions or give medical advice, and I'm not a therapist. "
        "What I can do is help you reflect on patterns in your journal. For questions about a "
        "possible condition or medication, a qualified mental-health professional or doctor is the right person to ask."
    )
    return OutputCheck(safe=False, text=replacement, issues=issues)


def load_crisis_resources(path: str | Path | None = None) -> list[dict[str, str]]:
    """Load crisis contacts from JSON; returns an empty list if the file is missing."""
    resource_path = Path(path) if path else DEFAULT_RESOURCES_PATH
    try:
        data = json.loads(resource_path.read_text(encoding="utf-8"))
        return list(data.get("resources", []))
    except (OSError, ValueError) as exc:
        logger.error("Could not load crisis resources from %s: %s", resource_path, exc)
        return []


def crisis_response(resources: list[dict[str, str]] | None = None) -> dict:
    """Supportive message plus crisis contacts, returned instead of an LLM answer."""
    resources = resources if resources is not None else load_crisis_resources()
    message = (
        "It sounds like you might be going through something really painful right now, and I'm glad you wrote it down. "
        "I'm an AI tool, not a crisis service, so I can't give you the support you deserve in this moment. "
        "If you are in immediate danger or thinking about harming yourself, please contact emergency services "
        "or a crisis line now. If you can, reach out to someone you trust and let them know how you're feeling."
    )
    return {"message": message, "resources": resources}
