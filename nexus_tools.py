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


def _protection_status_requested(text: str) -> bool:
    normalized = normalize_tool_text(text)
    protection_terms = (
        "حمايه", "الحمايه", "حماية", "الحماية", "سبام", "اغراق",
        "روابط", "كلمات مسيئه", "البوتات", "هجمات الانضمام",
    )
    inspect_terms = (
        "شغال", "شغاله", "مفعل", "مفعله", "حاله", "وضع", "اعدادات",
        "تاكد", "تحقق", "افحص", "شنو", "شلون",
    )
    return any(term in normalized for term in protection_terms) and any(
        term in normalized for term in inspect_terms
    )


def _read_protection_status(context: Mapping[str, Any]) -> str:
    settings = context.get("group_settings")
    if not isinstance(settings, Mapping):
        raise ValueError("Group settings are unavailable")
    locks = settings.get("locks", {})
    if not isinstance(locks, Mapping):
        locks = {}
    flags = (
        ("الحماية العامة", settings.get("protection_enabled", True)),
        ("حماية الكلمات المسيئة", settings.get("bad_words_enabled", True)),
        ("مراقبة دخول البوتات", settings.get("bot_join_monitor", True)),
        ("حماية هجمات الانضمام", settings.get("raid_protection_enabled", True)),
        ("منع الإغراق والتكرار", locks.get("spam", True)),
        ("منع الروابط", locks.get("links", True)),
    )
    lines = ["حالة الحماية الحالية بهذه المجموعة:"]
    for label, enabled in flags:
        lines.append(f"{'🟢 مفعّل' if bool(enabled) else '🔴 متوقف'} — {label}")
    if not bool(settings.get("protection_enabled", True)):
        lines.append("تنبيه: الحماية العامة متوقفة، لذلك لا تعتبر بقية المفاتيح دليلاً على عمل الحماية فعلياً.")
    return "\n".join(lines)


def _interaction_status_requested(text: str) -> bool:
    normalized = normalize_tool_text(text)
    feature_terms = (
        "ترحيب", "الترحيب", "نيكسوس", "ذكاء اصطناعي",
        "الذكاء الاصطناعي", "التفاعل الاجتماعي", "اجتماعي",
    )
    inspect_terms = (
        "شغال", "شغاله", "مفعل", "مفعله", "حاله", "وضع", "اعدادات",
        "تاكد", "تحقق", "افحص", "شنو", "شلون",
    )
    return any(term in normalized for term in feature_terms) and any(
        term in normalized for term in inspect_terms
    )


def _read_interaction_status(context: Mapping[str, Any]) -> str:
    settings = context.get("group_settings")
    if not isinstance(settings, Mapping):
        raise ValueError("Group settings are unavailable")
    flags = (
        ("الترحيب بالأعضاء", settings.get("welcome", True)),
        ("نيكسوس بالمجموعة", settings.get("nexus_enabled", True)),
        ("ذكاء نيكسوس", settings.get("nexus_ai_enabled", True)),
        ("التفاعل الاجتماعي لنيكسوس", settings.get("nexus_social_enabled", True)),
    )
    lines = ["حالة التفاعل ونيكسوس الحالية بهذه المجموعة:"]
    for label, enabled in flags:
        lines.append(f"{'🟢 مفعّل' if bool(enabled) else '🔴 متوقف'} — {label}")
    if not bool(settings.get("nexus_enabled", True)):
        lines.append("تنبيه: نيكسوس متوقف بالكامل بهذه المجموعة؛ تفعيل ميزاته الفرعية وحده لا يشغّلها.")
    return "\n".join(lines)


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


def registered_admin_action_tool_ids() -> set[str]:
    """Return action IDs that have a planner-facing tool adapter."""
    return {spec.action for spec in registered_admin_action_tool_specs()}


def get_admin_action_tool(action: str) -> AdminActionToolSpec | None:
    """Resolve one registered action adapter without executing it."""
    return next(
        (spec for spec in registered_admin_action_tool_specs() if spec.action == str(action)),
        None,
    )


class NexusToolEngine:
    """Small registry: intent matching is separate from trusted execution."""

    def __init__(self) -> None:
        self._tools: list[ToolSpec] = []

    def register(self, tool: ToolSpec) -> None:
        if any(existing.name == tool.name for existing in self._tools):
            raise ValueError(f"Duplicate NEXUS tool: {tool.name}")
        self._tools.append(tool)

    def dispatch(
        self, text: str, *, group_id: int | str, group_settings: Mapping[str, Any]
    ) -> ToolResult | None:
        # Group-scoped settings must never be inferred in a private chat.
        try:
            if int(group_id) >= 0:
                return None
        except (TypeError, ValueError):
            return None

        for tool in self._tools:
            if not tool.matches(text):
                continue
            if not tool.read_only:
                return None
            try:
                reply = tool.execute({"group_settings": group_settings})
            except Exception:
                return ToolResult(
                    tool=tool.name,
                    reply="ما كدرت أقرأ إعدادات الأغاني هسه؛ ما راح أخمّن حالتها.",
                )
            return ToolResult(tool=tool.name, reply=reply)
        return None


ENGINE = NexusToolEngine()
ENGINE.register(ToolSpec(
    name="group.music.status",
    description="Read the actual music-search setting for the current Telegram group",
    matches=_music_status_requested,
    execute=_read_music_status,
    read_only=True,
))
ENGINE.register(ToolSpec(
    name="group.protection.status",
    description="Read actual group protection, anti-spam, link, bad-word, bot-join and raid-protection settings",
    matches=_protection_status_requested,
    execute=_read_protection_status,
    read_only=True,
))
ENGINE.register(ToolSpec(
    name="group.interaction.status",
    description="Read actual welcome, NEXUS, NEXUS AI and NEXUS social-interaction settings",
    matches=_interaction_status_requested,
    execute=_read_interaction_status,
    read_only=True,
))


def dispatch_read_only_tool(
    text: str, *, group_id: int | str, group_settings: Mapping[str, Any]
) -> ToolResult | None:
    return ENGINE.dispatch(
        text, group_id=group_id, group_settings=group_settings
    )


def registered_tool_specs() -> tuple[ToolSpec, ...]:
    """Expose registered read-only tool metadata without mutable registry state."""
    return tuple(ENGINE._tools)


def dispatch_read_only_tool_by_id(
    capability_id: str, *, group_id: int | str,
    group_settings: Mapping[str, Any],
) -> ToolResult | None:
    """Dispatch only the exact read-only capability selected by validated cognition."""
    from nexus_cognition import get_capability

    try:
        if int(group_id) >= 0:
            return None
    except (TypeError, ValueError):
        return None
    capability = get_capability(str(capability_id))
    if (
        capability is None
        or capability.category != "read_only"
        or capability.approval_required
        or not capability.executor_present
        or not capability.adapter
    ):
        return None
    tool = next(
        (item for item in ENGINE._tools
         if item.name == capability.capability_id and item.read_only),
        None,
    )
    if tool is None or capability.adapter != f"nexus_tools.{tool.name}":
        return None
    try:
        reply = tool.execute({"group_settings": group_settings})
    except Exception:
        return ToolResult(
            tool=tool.name,
            reply="ما كدرت أقرأ إعدادات المجموعة هسه؛ ما راح أخمّن حالتها.",
        )
    return ToolResult(tool=tool.name, reply=reply)
