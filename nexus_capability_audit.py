"""Read-only audit of NEXUS capabilities and the bot's live Telegram rights.

This module reports four separate facts: Telegram API support, a local executor,
NEXUS planner/tool wiring, and the bot's current rights in one chat. It never
performs administrative actions.
"""
from __future__ import annotations

from typing import Any, Mapping

from nexus_brain import admin_capability_specs
from nexus_tools import registered_tool_specs


# Telegram Bot API methods are documented capabilities, not proof that this
# project implements or can currently execute them.
_ACTION_API = {
    "mute": ("restrictChatMember", ("can_restrict_members",)),
    "unmute": ("restrictChatMember", ("can_restrict_members",)),
    "ban": ("banChatMember", ("can_restrict_members",)),
    "delete_last": ("deleteMessage", ("can_delete_messages",)),
    "emergency_on": (None, ()),
    "emergency_off": (None, ()),
}
_API_ONLY = {
    "set_chat_permissions": {
        "api_method": "setChatPermissions",
        "required_rights": ("can_restrict_members",),
        "note": "مدعوم من Bot API لكنه غير مربوط بمنفّذ داخل المشروع.",
    },
    "slow_mode": {
        "api_method": None,
        "required_rights": (),
        "note": "لا توجد طريقة لضبط Slow Mode الأصلي عبر Telegram Bot API.",
    },
}

_RIGHT_LABELS = {
    "can_restrict_members": "تقييد الأعضاء وحظرهم",
    "can_delete_messages": "حذف رسائل الآخرين",
    "can_pin_messages": "تثبيت الرسائل",
    "can_change_info": "تغيير معلومات المجموعة",
    "can_invite_users": "دعوة الأعضاء",
    "can_promote_members": "ترقية المشرفين",
}


def _has_right(member: Any, right: str) -> bool:
    status = getattr(member, "status", None)
    if status in ("creator", "owner"):
        return True
    if status != "administrator":
        return False
    return bool(getattr(member, right, False))


def evaluate_capability_status(
    capability: Mapping[str, Any],
    *,
    api_supported: bool,
    executor_present: bool,
    planner_wired: bool,
    bot_member: Any | None,
    required_rights: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Pure status evaluator; unknown live membership is never treated as allowed."""
    live_known = bot_member is not None
    rights = {
        right: (_has_right(bot_member, right) if live_known else None)
        for right in required_rights
    }
    rights_ok = all(value is True for value in rights.values()) if live_known else None
    return {
        "api_supported": bool(api_supported),
        "executor_present": bool(executor_present),
        "planner_wired": bool(planner_wired),
        "live_rights_known": live_known,
        "required_rights": rights,
        "live_rights_ok": rights_ok,
        "executable_now": bool((api_supported or capability.get("api_required") is False) and executor_present and planner_wired and rights_ok is True),
    }


def build_static_capability_registry() -> list[dict[str, Any]]:
    """Build an audit view from the actual NEXUS planner and tool registries."""
    planner = admin_capability_specs()
    tools = registered_tool_specs()
    tool_names = {tool.name for tool in tools}
    rows: list[dict[str, Any]] = []

    for action, spec in planner.items():
        api_method, required_rights = _ACTION_API.get(action, (None, ()))
        # Emergency mode changes the bot's own group settings, not Telegram API state.
        api_supported = api_method is not None
        rows.append({
            "id": action,
            "description": spec["description"],
            "api_method": api_method,
            "api_supported": api_supported,
            "api_required": api_method is not None,
            "executor_present": True,
            "planner_wired": True,
            "tool_wired": False,
            "required_rights": list(required_rights),
            "risk": spec["risk"],
            "source": "nexus_brain.admin_capability_specs",
        })

    for item in _API_ONLY.values():
        rows.append({
            "id": "set_chat_permissions" if item["api_method"] == "setChatPermissions" else "slow_mode",
            "description": item["note"],
            "api_method": item["api_method"],
            "api_supported": item["api_method"] is not None,
            "api_required": True,
            "executor_present": False,
            "planner_wired": False,
            "tool_wired": False,
            "required_rights": list(item["required_rights"]),
            "risk": "high",
            "source": "Telegram Bot API reference boundary",
        })

    for tool in tools:
        rows.append({
            "id": tool.name,
            "description": tool.description,
            "api_method": None,
            "api_supported": False,
            "api_required": False,
            "executor_present": True,
            "planner_wired": False,
            "tool_wired": bool(tool.read_only and tool.name in tool_names),
            "required_rights": [],
            "risk": "read_only",
            "source": "nexus_tools registry",
        })
    return rows


async def build_live_capability_report(bot: Any, chat_id: int | str) -> dict[str, Any]:
    """Read the bot's membership and rights for a chat; makes no state changes."""
    bot_user = await bot.get_me()
    bot_member = await bot.get_chat_member(chat_id=chat_id, user_id=bot_user.id)
    status = getattr(bot_member, "status", "unknown")
    rows = build_static_capability_registry()
    for row in rows:
        row["status"] = evaluate_capability_status(
            row,
            api_supported=row["api_supported"],
            executor_present=row["executor_present"],
            planner_wired=row["planner_wired"] or row["tool_wired"],
            bot_member=bot_member,
            required_rights=tuple(row["required_rights"]),
        )
    visible_rights = {
        right: _has_right(bot_member, right)
        for right in _RIGHT_LABELS
    }
    return {
        "chat_id": str(chat_id),
        "bot_id": bot_user.id,
        "bot_status": status,
        "is_administrator": status == "administrator",
        "is_creator": status in ("creator", "owner"),
        "rights": {
            right: {"label": _RIGHT_LABELS[right], "enabled": enabled}
            for right, enabled in visible_rights.items()
        },
        "capabilities": rows,
        "read_only": True,
    }
