"""Deterministic parser for explicit Arabic durable-memory corrections."""

import re


_CORRECTION = re.compile(
    r"^(?:صحح|صحّح|صححلي|صحّحلي)\s+"
    r"(?:المعلومة(?:\s+السابقة)?\s*[:：]?\s*)?"
    r"(?P<statement>.+?)[،,]\s*(?:و)?استبدل\s+"
    r"(?P<old_value>.+?)\s+(?:بـ|ب)\s*(?P<new_value>.+?)\s*[.!؟]*$",
    re.IGNORECASE,
)


def parse_memory_correction(message: str) -> dict[str, str] | None:
    """Accept only explicit replace-old-with-new instructions with matching context."""
    match = _CORRECTION.match(" ".join((message or "").split()))
    if not match:
        return None
    statement = match.group("statement").strip()
    old_value = match.group("old_value").strip(" \t.,،")
    new_value = match.group("new_value").strip(" \t.,،.!؟")
    if not statement or not old_value or not new_value:
        return None
    if old_value.casefold() == new_value.casefold():
        return None
    if new_value.casefold() not in statement.casefold():
        return None
    return {"statement": statement, "old_value": old_value, "new_value": new_value}
