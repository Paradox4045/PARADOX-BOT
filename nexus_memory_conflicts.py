"""Conservative resolver for equally relevant but conflicting memory records."""

import re
import unicodedata
from datetime import datetime, timezone


_QUESTION_FILLER = {
    "نيكسوس", "شنو", "شن", "ما", "ماذا", "اذكرلي", "تتذكر", "تذكر",
    "عندي", "الي", "إلي", "لي", "قلتلك", "حفظت", "المستخدم",
    "المستخدمه", "المستخدمين", "بذاكرتك", "ذاكرتك", "الدائمه",
    "الدائمة", "ذاكره", "ذاكرة", "المفضله", "المفضلة", "المفضل",
    "هو", "هي", "ان", "أن", "صار", "صارت", "كان", "كانت",
}


def _tokens(value):
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    text = "".join(
        char for char in text
        if not unicodedata.category(char).startswith("M") and char != "ـ"
    )
    text = text.translate(str.maketrans({
        "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
        "ى": "ي", "ؤ": "و", "ئ": "ي",
    }))
    return {
        token for token in re.findall(r"[\w]+", text)
        if len(token) > 1 and token not in _QUESTION_FILLER
    }


def _timestamp_key(record):
    value = record.get("updated_at") or record.get("created_at")
    if isinstance(value, datetime):
        return value.timestamp()
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return 0.0
    return 0.0


def resolve_memory_matches(query, records):
    """Return ('none'|'match'|'conflict', records) without guessing on disagreement."""
    query_tokens = _tokens(query)
    if not query_tokens:
        return "none", []

    deduplicated = {}
    for record in records or []:
        if not isinstance(record, dict):
            continue
        content = str(record.get("content") or record.get("text") or "").strip()
        if not content:
            continue
        normalized = " ".join(sorted(_tokens(content)))
        if not normalized:
            continue
        previous = deduplicated.get(normalized)
        if previous is None or _timestamp_key(record) > _timestamp_key(previous):
            deduplicated[normalized] = record

    ranked = []
    for record in deduplicated.values():
        content = str(record.get("content") or record.get("text") or "").strip()
        fact_tokens = _tokens(content)
        score = len(query_tokens & fact_tokens)
        if score:
            ranked.append((score, record, fact_tokens - query_tokens))

    if not ranked:
        return "none", []

    best_score = max(item[0] for item in ranked)
    best = [item for item in ranked if item[0] == best_score]
    if len(best) == 1:
        return "match", [best[0][1]]

    answer_sets = [item[2] for item in best if item[2]]
    if len(answer_sets) >= 2 and not set.intersection(*answer_sets):
        return "conflict", [item[1] for item in best]

    best.sort(key=lambda item: _timestamp_key(item[1]), reverse=True)
    return "match", [best[0][1]]


def describe_memory_record(record):
    """Render category and update time only when the API supplied them."""
    category = str(record.get("category") or "").strip()
    updated = record.get("updated_at") or record.get("created_at")
    if isinstance(updated, datetime):
        date_text = updated.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    elif isinstance(updated, str) and updated.strip():
        try:
            parsed = datetime.fromisoformat(updated.strip().replace("Z", "+00:00"))
            date_text = parsed.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        except ValueError:
            date_text = updated.strip()[:32]
    elif isinstance(updated, (int, float)) and updated > 0:
        date_text = datetime.fromtimestamp(updated, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    else:
        date_text = "غير متوفر"
    details = []
    if category:
        details.append(f"نوع السجل: {category}")
    details.append(f"آخر تحديث: {date_text}")
    return " | ".join(details)
