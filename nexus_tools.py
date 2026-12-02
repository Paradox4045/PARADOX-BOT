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


def dispatch_read_only_tool(
    text: str, *, group_id: int | str, group_settings: Mapping[str, Any]
) -> ToolResult | None:
    return ENGINE.dispatch(
        text, group_id=group_id, group_settings=group_settings
    )



def registered_tool_specs() -> tuple[ToolSpec, ...]:
    """Expose registered tool metadata without exposing mutable registry state."""
    return tuple(ENGINE._tools)
