"""Extensible, permission-aware tool registry for NEXUS.

Tools execute inside PARADOX-BOT, where authoritative Telegram/group state and
existing permission checks live. NEXUS-BRAIN remains the reasoning service; it
must never invent tool results or access group state directly.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata
from collections.abc import Callable, Mapping
from typing import Any


@dataclass(frozen=True)
class ToolResult:
    tool: str
    reply: str


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    matches: Callable[[str], bool]
    execute: Callable[[Mapping[str, Any]], str]
    read_only: bool = True


@dataclass(frozen=True)
class AdminActionToolSpec:
    """A planner-facing adapter; execution stays in the bot's approval pipeline."""
    action: str
    name: str
    description: str
    risk: str
    requires_target: bool
    approval_required: bool = True


def normalize_tool_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", str(value or "")).lower()
    value = "".join(
        char for char in value
        if unicodedata.category(char) != "Mn" and char != "ـ"
    )
    value = value.translate(str.maketrans({
        "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
        "ى": "ي", "ؤ": "و", "ئ": "ي",
    }))
    return re.sub(r"\s+", " ", value).strip()


def _music_status_requested(text: str) -> bool:
    normalized = normalize_tool_text(text)
    music_terms = ("اغاني", "اغنيه", "اغنية", "موسيقي", "موسيقى", "يوتيوب", "ميوزك")
    inspect_terms = (
        "شوف", "افحص", "تحقق", "تاكد", "حاله", "حالة", "شغال", "شغاله", "شغالة",
        "مفعل", "مفعله", "مفعلة", "متوقف", "تشتغل", "يشتغل", "فعال", "فعالة",
    )
    return any(term in normalized for term in music_terms) and any(
        term in normalized for term in inspect_terms
    )


def _read_music_status(context: Mapping[str, Any]) -> str:
    settings = context.get("group_settings")
    if not isinstance(settings, Mapping):
        raise ValueError("Group settings are unavailable")
    enabled = bool(settings.get("youtube_enabled", True))
    return (
        "🟢 إي، البحث الموسيقي مفعّل بهذه المجموعة."
        if enabled
        else "🔴 لا، البحث الموسيقي متوقف بهذه المجموعة."
    )


def registered_admin_action_tool_specs() -> tuple[AdminActionToolSpec, ...]:
    """Expose planner gates from the canonical shared capability registry."""
    from nexus_cognition import planner_capabilities

    return tuple(
        AdminActionToolSpec(
            action=spec.capability_id,
            name=f"group.admin.{spec.capability_id}",
            description=spec.description,
            risk=spec.risk,
            requires_target=spec.requires_target,
            approval_required=spec.approval_required,
        )
        for spec in planner_capabilities(category="admin")
    )

