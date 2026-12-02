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
    """Build an audit view from the actual NEXUS planner and tool registries."""
    planner = admin_capability_specs()
    metadata = capability_audit_metadata()
    tools = registered_tool_specs()
    admin_tools = {
        spec.action: spec for spec in registered_admin_action_tool_specs()
    }
    rows: list[dict[str, Any]] = []

    for action, spec in planner.items():
        meta = metadata.get(action, {})
        admin_tool = admin_tools.get(action)
        rows.append({
            "id": action,
            "description": spec["description"],
            "api_method": meta.get("api_method"),
            "api_supported": bool(meta.get("api_supported", False)),
            "api_required": bool(meta.get("api_required", True)),
            "executor_present": bool(meta.get("executor_present", False)),
            "planner_wired": bool(meta.get("planner_wired", False)),
            "tool_wired": admin_tool is not None,
            "tool_name": admin_tool.name if admin_tool else None,
            "approval_required": admin_tool.approval_required if admin_tool else None,
            "required_rights": list(meta.get("required_rights", ())),
            "risk": spec["risk"],
            "source": "NEXUS admin action tool registry + bot approval executor",
        })

    # API capabilities that are known but deliberately not exposed to the planner.
    for capability_id, meta in metadata.items():
        if capability_id in planner:
            continue
        rows.append({
            "id": capability_id,
            "description": meta.get("description", capability_id),
            "api_method": meta.get("api_method"),
            "api_supported": bool(meta.get("api_supported", False)),
            "api_required": bool(meta.get("api_required", True)),
            "executor_present": bool(meta.get("executor_present", False)),
            "planner_wired": bool(meta.get("planner_wired", False)),
            "tool_wired": False,
            "tool_name": None,
            "approval_required": None,
            "required_rights": list(meta.get("required_rights", ())),
            "risk": meta.get("risk", "high"),
            "source": "nexus_brain capability audit metadata",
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
            "tool_wired": bool(tool.read_only),
            "tool_name": tool.name,
            "approval_required": False,
            "required_rights": [],
            "risk": "read_only",
            "source": "nexus_tools read-only registry",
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
            planner_wired=row["planner_wired"],
            tool_wired=row["tool_wired"],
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
