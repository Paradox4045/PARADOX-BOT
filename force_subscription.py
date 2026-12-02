"""Helpers for validating Telegram channel membership."""


def is_channel_member(member):
    """Return whether a Telegram ChatMember represents an active member.

    Telegram can represent a restricted member separately from a normal
    member. In that case, is_member is the authoritative membership flag.
    """
    status = getattr(member, "status", None)
    if status in ("creator", "administrator", "member"):
        return True
    return status == "restricted" and bool(getattr(member, "is_member", False))
