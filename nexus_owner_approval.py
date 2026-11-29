"""Small, dependency-free helpers for group-owner text approvals."""
import unicodedata


def decision_for_text(text):
    """Return 'approve', 'reject', or None for an explicit short owner decision."""
    value = unicodedata.normalize("NFKC", str(text or "")).strip()
    value = value.replace("\u0640", "")
    value = "".join(
        char for char in value
        if unicodedata.category(char) != "Mn"
    )
    value = value.translate(str.maketrans({
        "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    }))
    value = " ".join(value.strip(" \t\r\n.,،!؟؛").split())
    if value == "موافق":
        return "approve"
    if value in ("ارفض", "رفض"):
        return "reject"
    return None


def select_pending(pending_map, reply_to_message_id=None):
    """Select one pending request; require a reply when multiple requests exist."""
    if not isinstance(pending_map, dict) or not pending_map:
        return None

    if reply_to_message_id is not None:
        target_id = str(reply_to_message_id)
        matches = [
            (key, item) for key, item in pending_map.items()
            if isinstance(item, dict)
            and target_id in {
                str(item.get("proposal_message_id", "")),
                str(item.get("source_message_id", "")),
            }
        ]
    else:
        matches = [
            (key, item) for key, item in pending_map.items()
            if isinstance(item, dict)
        ]

    return matches[0] if len(matches) == 1 else None
