"""Safe normalization and merging for Telegram group default permissions."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


CHAT_PERMISSION_FIELDS = (
    "can_send_messages",
    "can_send_audios",
    "can_send_documents",
    "can_send_photos",
    "can_send_videos",
    "can_send_video_notes",
    "can_send_voice_notes",
    "can_send_polls",
    "can_send_other_messages",
    "can_add_web_page_previews",
    "can_change_info",
    "can_invite_users",
    "can_pin_messages",
    "can_manage_topics",
)

_PERMISSION_LABELS = {
    "can_send_messages": "الرسائل النصية",
    "can_send_audios": "الملفات الصوتية",
    "can_send_documents": "الملفات",
    "can_send_photos": "الصور",
    "can_send_videos": "الفيديو",
    "can_send_video_notes": "رسائل الفيديو الدائرية",
    "can_send_voice_notes": "الرسائل الصوتية",
    "can_send_polls": "الاستطلاعات",
    "can_send_other_messages": "الملصقات والصور المتحركة والألعاب واستخدام البوتات المضمنة (صلاحية موحّدة)",
    "can_add_web_page_previews": "معاينات الروابط",
    "can_change_info": "تغيير معلومات المجموعة",
    "can_invite_users": "دعوة الأعضاء",
    "can_pin_messages": "تثبيت الرسائل",
    "can_manage_topics": "إدارة المواضيع",
}


def normalize_chat_permission_changes(value: Any) -> dict[str, bool]:
    """Accept only explicit boolean changes to known Telegram permission fields."""
    if not isinstance(value, Mapping) or not value:
        raise ValueError("Permission changes must be a non-empty object")
    unknown = set(value) - set(CHAT_PERMISSION_FIELDS)
    if unknown:
        raise ValueError("Unknown Telegram chat permission field")
    normalized: dict[str, bool] = {}
    for field, enabled in value.items():
        if type(enabled) is not bool:
            raise ValueError("Permission values must be explicit booleans")
        normalized[field] = enabled
    return normalized


def merge_chat_permission_values(
    current: Any, changes: Mapping[str, bool]
) -> dict[str, bool | None]:
    """Preserve every unspecified current permission and apply only requested fields."""
    if current is None:
        raise ValueError("Current group permissions are unavailable")
    normalized = normalize_chat_permission_changes(changes)
    merged: dict[str, bool | None] = {}
    for field in CHAT_PERMISSION_FIELDS:
        if isinstance(current, Mapping):
            value = current.get(field)
        else:
            value = getattr(current, field, None)
        if value is not None and type(value) is not bool:
            raise ValueError("Current group permissions contain an invalid value")
        merged[field] = value
    merged.update(normalized)
    return merged


def describe_chat_permission_changes(changes: Mapping[str, bool]) -> str:
    """Render an exact, human-readable Arabic summary for owner approval and logs."""
    normalized = normalize_chat_permission_changes(changes)
    return "؛ ".join(
        f"{_PERMISSION_LABELS[field]}: {'السماح' if enabled else 'المنع'}"
        for field, enabled in normalized.items()
    )

# Arabic aliases for the permission fields understood by NEXUS. Keep these
# separate from Telegram's field names so language support is data-driven.
_PERMISSION_ALIASES = {
    "can_send_messages": ("الرسائل النصية", "رسائل نصية", "الكتابة", "الكتابه"),
    "can_send_audios": ("الملفات الصوتية", "الصوتيات", "التسجيلات الصوتية"),
    "can_send_documents": ("الملفات", "المستندات", "الوثائق"),
    "can_send_photos": ("الصور", "صور", "الصور الفوتوغرافية"),
    "can_send_videos": ("الفيديو", "فيديو", "مقاطع الفيديو", "مقاطع فيديو"),
    "can_send_video_notes": ("رسائل الفيديو الدائرية", "الفيديو الدائري", "الفيديوهات الدائرية"),
    "can_send_voice_notes": ("الرسائل الصوتية", "رسائل صوتية", "الفويسات"),
    "can_send_polls": ("الاستطلاعات", "استطلاعات", "التصويت"),
    "can_send_other_messages": ("الملصقات", "ملصقات", "الستيكرات", "ستيكرات", "الاستيكرات", "الصور المتحركة", "الجيف"),
    "can_add_web_page_previews": ("معاينات الروابط", "معاينة الروابط"),
    "can_change_info": ("تغيير معلومات المجموعة", "تعديل معلومات المجموعة"),
    "can_invite_users": ("دعوة الأعضاء", "دعوات الأعضاء"),
    "can_pin_messages": ("تثبيت الرسائل", "تثبيت الرسائل"),
    "can_manage_topics": ("إدارة المواضيع", "المواضيع"),
}

_PRESERVE_PHRASES = (
    "مثل ما هي", "مثلما هي", "مثل ما كانت", "مثلما كانت",
    "بدون تغيير", "من دون تغيير", "خليها مثل ما هي", "كما هي",
)
_QUESTION_OR_HYPOTHETICAL = (
    "هل ", "شلون ", "كيف ", "ممكن ", "شنو رأيك", "اذا ", "إذا ",
    "لو ", "يمكن ", "افترض ", "مثلا ", "مثلاً ",
)


def _normalize_permission_request_text(value: str) -> str:
    import re
    import unicodedata

    value = unicodedata.normalize("NFKC", str(value or "")).lower()
    value = "".join(
        char for char in value
        if unicodedata.category(char) != "Mn" and char != "ـ"
    )
    value = value.translate(str.maketrans({
        "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي",
    }))
    return re.sub(r"\s+", " ", value).strip()


def parse_chat_permission_request(text: str) -> dict[str, bool] | None:
    """Parse clear, direct Arabic permission changes; return None if not a request.

    Only fields named in an imperative allow/deny clause are returned. Explicit
    preserve clauses are ignored. Ambiguous or contradictory clauses raise
    ValueError so the caller can ask for clarification instead of guessing.
    """
    import re

    value = _normalize_permission_request_text(text)
    if not value:
        return None

    # Questions, quotations, hypotheticals, and whole-request denials must not
    # be converted into a pending administrative proposal.
    if any(value.startswith(prefix) for prefix in _QUESTION_OR_HYPOTHETICAL):
        return None
    if re.search(r"(?:^|[،\s])(?:هل|شلون|كيف|ممكن|شنو رأيك|اذا|لو|يمكن|افترض)\b", value):
        return None
    if "؟" in value or "?" in value:
        return None
    if any(mark in value for mark in ('"', "'", "«", "»", "“", "”", "‘", "’", "`")):
        return None
    if re.search(r"(?:^|\s)(?:لا تمنع|لا تحظر|لا توقف|لا توقفون|لا تغير|لا تعدل|مو قصدي امنع)", value):
        return None

    matched_any = any(
        re.search(r"(?<!\w)و?" + re.escape(alias) + r"(?!\w)", value)
        for aliases in _PERMISSION_ALIASES.values()
        for alias in aliases
    )
    if not matched_any:
        return None

    # Split at punctuation and explicit new-command conjunctions, not at the
    # conjunction between two media types ("الملصقات والفيديو").
    clauses = re.split(
        r"[،,؛;\n]+|\s+(?:بس|لكن|وبنفس الوقت|مع إبقاء|مع بقاء)\s+|"
        r"\s+و(?=(?:خلي|خل|خلوا|اسمح|اسمحوا|امنع|امنعوا|اوقف|وقف|عطل|لا تسمح|لا تسمحوا|افتح))",
        value,
    )
    changes: dict[str, bool] = {}
    for clause in clauses:
        clause = clause.strip().lstrip("و").strip()
        # Prefer the longest matching alias so "الملفات الصوتية" does not
        # accidentally also match the shorter generic "الملفات" alias.
        alias_matches = []
        for field, aliases in _PERMISSION_ALIASES.items():
            for alias in aliases:
                for match in re.finditer(
                    r"(?<!\w)و?" + re.escape(alias) + r"(?!\w)", clause
                ):
                    alias_matches.append((match.start(), match.end(), field, len(alias)))
        alias_matches.sort(key=lambda item: (item[0], -item[3], -(item[1] - item[0])))
        selected = []
        for match_start, match_end, field, _length in alias_matches:
            if any(
                match_start < old_end and match_end > old_start
                for old_start, old_end, _old_field in selected
            ):
                continue
            selected.append((match_start, match_end, field))
        fields = list(dict.fromkeys(field for _start, _end, field in selected))
        if not fields:
            continue
        if any(phrase in clause for phrase in _PRESERVE_PHRASES):
            continue

        deny = bool(re.search(
            r"(?:امنع|امنعوا|منع|حظر|احظر|اوقف|وقف|عطل|لا تسمح|لا تسمحوا)",
            clause,
        ))
        allow = bool(re.search(
            r"(?:اسمح|اسمحوا|السماح|افتح|فعل|شغل)",
            clause,
        ))
        if re.search(r"(?:خلي|خل|خلوا)", clause):
            if re.search(r"(?:ممنوع|ممنوعة|محظور|محظورة|غير مسموح)", clause):
                deny = True
            elif re.search(r"(?:مسموح|مسموحة|متاح|متاحة|مفتوح|مفتوحة)", clause):
                allow = True
        if deny == allow:
            raise ValueError("Permission direction is missing or ambiguous")
        enabled = allow
        for field in fields:
            if field in changes and changes[field] is not enabled:
                raise ValueError("Contradictory changes requested for one permission")
            changes[field] = enabled

    return changes or None



def is_non_action_permission_utterance(text: str) -> bool:
    """Identify permission-related questions, quotations, hypotheticals or negations.

    The caller must not send these through the LLM admin planner, since doing
    so could turn a non-command into a proposal.
    """
    import re

    value = _normalize_permission_request_text(text)
    if not value:
        return False
    mentions_permission = any(
        re.search(r"(?<!\\w)و?" + re.escape(alias) + r"(?!\\w)", value)
        for aliases in _PERMISSION_ALIASES.values()
        for alias in aliases
    )
    if not mentions_permission:
        return False
    return bool(
        "؟" in value
        or "?" in value
        or any(value.startswith(prefix) for prefix in _QUESTION_OR_HYPOTHETICAL)
        or re.search(
            r"(?:^|[،\\s])(?:هل|شلون|كيف|ممكن|شنو رأيك|اذا|لو|يمكن|افترض)\\b",
            value,
        )
        or any(mark in value for mark in ('"', "'", "«", "»", "“", "”", "‘", "’", "\`"))
        or re.search(
            r"(?:^|\\s)(?:لا تمنع|لا تحظر|لا توقف|لا توقفون|لا تغير|لا تعدل|مو قصدي امنع)",
            value,
        )
    )


def can_remove_internal_role(
    actor_role: str,
    target_role: str,
    role_order: tuple[str, ...] | list[str],
    *,
    actor_is_group_owner: bool = False,
) -> bool:
    """Allow the real Telegram group owner to manage every internal role.

    Other PARADOX roles remain strictly hierarchical: an actor may only remove
    a role below their own rank. Telegram creator protection and the exact
    requested-role check remain enforced by the command handler.
    """
    if actor_is_group_owner:
        return True
    if actor_role not in role_order:
        return False
    if target_role not in role_order:
        return True
    return role_order.index(actor_role) < role_order.index(target_role)
