"""Trusted Telegram reply-reference extraction for NEXUS.

Only Telegram update metadata can supply numeric user/message identifiers.
Provider-facing context deliberately omits identifiers.
"""
from __future__ import annotations

from typing import Any, Mapping


def build_reply_reference(message: Any) -> dict[str, Any]:
    """Extract a bounded, trusted reference from the message being replied to."""
    reply = getattr(message, "reply_to_message", None)
    if reply is None:
        return {}
    sender = getattr(reply, "from_user", None)
    sender_id = getattr(sender, "id", None)
    message_id = getattr(reply, "message_id", None)
    try:
        sender_id = int(sender_id) if sender_id is not None else None
    except (TypeError, ValueError):
        sender_id = None
    try:
        message_id = int(message_id) if message_id is not None else None
    except (TypeError, ValueError):
        message_id = None
    name = str(getattr(sender, "full_name", "") or "").strip()[:100]
    text = str(getattr(reply, "text", None) or getattr(reply, "caption", None) or "")[:500]
    return {
        "kind": "telegram_reply",
        "message_id": message_id,
        "sender_id": sender_id,
        "sender_name": name,
        "sender_is_bot": bool(getattr(sender, "is_bot", False)) if sender else False,
        "text": text,
    }


def format_reply_reference_for_prompt(reference: Mapping[str, Any] | None) -> str:
    """Format only non-identifying reply context for the language model."""
    if not isinstance(reference, Mapping) or not reference:
        return "لا توجد رسالة رد مباشرة؛ لا تستنتج هدفاً من سجل المجموعة وحده."
    name = str(reference.get("sender_name") or "غير معروف")[:100]
    text = str(reference.get("text") or "")[:500]
    return (
        "مرجع تيليجرام موثوق: هذه الرسالة رد مباشر على رسالة "
        f"صاحبها الظاهر باسم {name}. نص الرسالة المشار إليها: {text or '[لا يوجد نص]'}"
        "؛ يمكن استخدام صاحبها كهدف للضمير فقط إذا كان هذا هو المقصود بوضوح."
    )


def resolve_reply_target(
    reference: Mapping[str, Any] | None,
    requested_target: str,
    *,
    requester_id: int | None = None,
) -> tuple[int, str] | None:
    """Resolve only an explicit reply-target marker or an exact replied-sender name.

    A different explicit target name is never replaced by the replied-to sender.
    """
    if not isinstance(reference, Mapping) or not reference:
        return None
    sender_id = reference.get("sender_id")
    sender_name = str(reference.get("sender_name") or "").strip()
    requested = " ".join(str(requested_target or "").casefold().split())
    actual = " ".join(sender_name.casefold().split())
    if (
        type(sender_id) is not int or sender_id <= 0 or not sender_name
        or reference.get("sender_is_bot")
        or (requester_id is not None and sender_id == int(requester_id))
    ):
        return None
    if requested != "reply_target" and requested != actual:
        return None
    return sender_id, sender_name
