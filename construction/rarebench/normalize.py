"""Deterministic answer checks: one-word format and letter/length constraints.

Nothing here repairs an answer. After trimming surrounding whitespace, a response is either
exactly one ASCII alphabetic word (any case) or it fails with a recorded reason.
"""

import re
from dataclasses import dataclass

ONE_ASCII_WORD = re.compile(r"[A-Za-z]+")

# Constraint keys a question may carry. All are optional.
CONSTRAINT_KEYS = ("starts_with", "ends_with", "length", "min_length", "max_length")


@dataclass
class FormatCheck:
    ok: bool
    normalized: str | None  # lowercase word when ok
    reason: str | None  # failure reason when not ok


def check_format(raw_answer: str) -> FormatCheck:
    text = raw_answer.strip()
    if not text:
        return FormatCheck(False, None, "empty")
    if ONE_ASCII_WORD.fullmatch(text):
        return FormatCheck(True, text.lower(), None)
    return FormatCheck(False, None, _format_failure_reason(text))


def _format_failure_reason(text: str) -> str:
    if re.search(r"\s", text):
        return "multiple_words"
    if "-" in text:
        return "hyphen"
    if re.search(r"\d", text):
        return "digit"
    if any(ch.isalpha() and not ch.isascii() for ch in text):
        return "non_ascii_letter"
    return "punctuation"


def constraint_failures(word: str, constraints: dict) -> list[str]:
    """Names of the constraints `word` (lowercase) violates; empty when it satisfies all."""
    failures = []
    starts_with = constraints.get("starts_with")
    ends_with = constraints.get("ends_with")
    if starts_with and not word.startswith(starts_with.lower()):
        failures.append("starts_with")
    if ends_with and not word.endswith(ends_with.lower()):
        failures.append("ends_with")
    if constraints.get("length") and len(word) != constraints["length"]:
        failures.append("length")
    if constraints.get("min_length") and len(word) < constraints["min_length"]:
        failures.append("min_length")
    if constraints.get("max_length") and len(word) > constraints["max_length"]:
        failures.append("max_length")
    return failures
