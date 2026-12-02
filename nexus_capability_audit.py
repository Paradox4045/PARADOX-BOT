"""Read-only audit of NEXUS capabilities and the bot's live Telegram rights.

This module reports Telegram API support, local executors, planner/tool wiring,
and the bot's current rights. It never performs administrative actions.
"""
from __future__ import annotations

from typing import Any, Mapping

from nexus_brain import admin_capability_specs, capability_audit_metadata
from nexus_tools import (
    registered_tool_specs,
    registered_admin_action_tool_specs,
)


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
    tool_wired: bool = False,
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
        "tool_wired": bool(tool_wired),
        "live_rights_known": live_known,
        "required_rights": rights,
        "live_rights_ok": rights_ok,
        "executable_now": bool(
            (api_supported or capability.get("api_required") is False)
            and executor_present
            and (planner_wired or tool_wired)
            and rights_ok is True
        ),
    }


def build_static_capability_registry() -> list[dict[str, Any]]:
    """Build the audit view directly from the canonical capability registry."""
    from nexus_cognition import capability_audit_rows

    rows = capability_audit_rows()
    runtime_tools = {tool.name: tool for tool in registered_tool_specs()}
    for row in rows:
        tool_name = row.get("tool_name")
        if tool_name == row["id"] and row.get("category") == "read_only":
            tool = runtime_tools.get(tool_name)
            row["tool_wired"] = bool(tool is not None and tool.read_only)
            row["description"] = tool.description if tool is not None else row["description"]
            row["source"] = "shared capability registry + read-only tool adapter"
        else:
            row["source"] = "shared capability registry + bot approval executor"
    return rows

