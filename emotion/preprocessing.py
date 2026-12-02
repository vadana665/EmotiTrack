"""Text preprocessing for journal entries before emotion classification.

Preprocessing is deliberately light: transformer tokenizers handle casing and
punctuation well, so we only normalise unicode/whitespace and mask URLs and
email addresses (a small privacy measure; they carry little emotional signal).
"""

from __future__ import annotations

import re
import unicodedata

MIN_TEXT_LENGTH = 3
MAX_TEXT_LENGTH = 10_000

_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_CONTROL_RE = re.compile(r"[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]")
_WHITESPACE_RE = re.compile(r"\s+")


class TextValidationError(ValueError):
    """Raised when text is empty, too short or too long to analyse."""


def normalize_text(text: str) -> str:
    """Normalise unicode, strip control characters and collapse whitespace."""
    text = unicodedata.normalize("NFKC", text)
    text = _CONTROL_RE.sub(" ", text)
    return _WHITESPACE_RE.sub(" ", text).strip()


def mask_identifiers(text: str) -> str:
    """Replace URLs and email addresses with placeholder tokens."""
    text = _URL_RE.sub("[URL]", text)
    return _EMAIL_RE.sub("[EMAIL]", text)


def validate_text(text: str | None, min_length: int = MIN_TEXT_LENGTH, max_length: int = MAX_TEXT_LENGTH) -> str:
    """Validate raw text and return it stripped.

    Raises:
        TextValidationError: if the text is missing, blank, too short or too long.
    """
    if text is None or not str(text).strip():
        raise TextValidationError("Text must not be empty.")
    stripped = str(text).strip()
    if len(stripped) < min_length:
        raise TextValidationError(f"Text must be at least {min_length} characters.")
    if len(stripped) > max_length:
        raise TextValidationError(f"Text must be at most {max_length} characters.")
    return stripped


def preprocess_text(text: str) -> str:
    """Validate and clean text for model input."""
    return mask_identifiers(normalize_text(validate_text(text)))
