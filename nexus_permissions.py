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
    "can_send_other_messages": "الملصقات والرسائل الأخرى",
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
