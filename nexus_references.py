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



def build_group_context_window(
    history: Any,
    current_message: Any,
    *,
    max_items: int = 8,
    max_reply_depth: int = 4,
) -> list[dict[str, str]]:
    """Build a compact chronological window and follow trusted reply ancestry.

    Telegram message IDs are used only locally to join records. They are not
    included in the provider-facing output.
    """
    if not isinstance(history, list):
        history = []
    records: list[dict[str, Any]] = []
    by_message_id: dict[int, int] = {}
    for item in history:
        if not isinstance(item, Mapping) or not item.get("text"):
            continue
        try:
            message_id = int(item.get("message_id")) if item.get("message_id") is not None else None
        except (TypeError, ValueError):
            message_id = None
        try:
            parent_id = int(item.get("reply_to_message_id")) if item.get("reply_to_message_id") is not None else None
        except (TypeError, ValueError):
            parent_id = None
        record = {
            "name": str(item.get("name") or "عضو")[:60],
            "text": str(item.get("text") or "")[:300],
            "message_id": message_id,
            "reply_to_message_id": parent_id,
        }
        records.append(record)
        if message_id is not None:
            by_message_id[message_id] = len(records) - 1

    keep_count = max(1, int(max_items))
    selected = set(range(max(0, len(records) - keep_count), len(records)))
    reply = getattr(current_message, "reply_to_message", None)
    try:
        parent_id = int(getattr(reply, "message_id", None)) if reply is not None else None
    except (TypeError, ValueError):
        parent_id = None

    synthetic: list[dict[str, Any]] = []
    if parent_id is not None:
        first_index = by_message_id.get(parent_id)
        if first_index is None:
            sender = getattr(reply, "from_user", None)
            synthetic.append({
                "name": str(getattr(sender, "full_name", "") or "عضو")[:60],
                "text": str(getattr(reply, "text", None) or getattr(reply, "caption", None) or "")[:300],
            })
        else:
            # The immediate reply is already supplied separately as reply_context.
            visited = {parent_id}
            ancestor_id = records[first_index].get("reply_to_message_id")
            for _ in range(max(0, int(max_reply_depth) - 1)):
                if ancestor_id is None or ancestor_id in visited:
                    break
                visited.add(ancestor_id)
                ancestor_index = by_message_id.get(ancestor_id)
                if ancestor_index is None:
                    break
                selected.add(ancestor_index)
                ancestor_id = records[ancestor_index].get("reply_to_message_id")

    ordered = synthetic + [records[index] for index in sorted(selected)]
    return [
        {"name": item["name"], "text": item["text"]}
        for item in ordered if item.get("text")
    ]


def format_group_context_window(records: list[Mapping[str, Any]]) -> str:
    """Render context records without Telegram identifiers or hidden metadata."""
    if not isinstance(records, list):
        return ""
    lines = []
    for item in records:
        if not isinstance(item, Mapping) or not item.get("text"):
            continue
        name = str(item.get("name") or "عضو")[:60]
        text = str(item.get("text") or "")[:300]
        lines.append(f"{name}: {text}")
    return "\n".join(lines)
