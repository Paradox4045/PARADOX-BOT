"""General-purpose NEXUS cognition and capability registry.

The brain interprets intent; capabilities describe what the bot can safely do.
Adding a capability here makes it visible to the shared reasoning prompts and
validation layer. Execution still remains behind the bot's existing permission
checks and explicit owner-approval flow.
"""
from __future__ import annotations

import json
import re
import unicodedata

from nexus_cognition import (
    capability_specs as _capability_specs,
    planner_capabilities,
    build_intent_frame_prompt,
    build_owner_action_prompt,
)


def normalize_intent_text(value: str) -> str:
    """Normalize Arabic text without removing meaningful words such as negation."""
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


def allowed_admin_actions() -> set[str]:
    """Return only admin actions that have a registered NEXUS tool adapter."""
    from nexus_tools import registered_admin_action_tool_ids
    return registered_admin_action_tool_ids()


def admin_capability_manifest() -> str:
    """Render admin capabilities from the canonical shared registry."""
    rows = []
    registered_actions = allowed_admin_actions()
    for spec in planner_capabilities(category="admin"):
        if spec.capability_id not in registered_actions:
            continue
        examples = "؛ ".join(spec.examples)
        rows.append(
            f'- {spec.capability_id}: {spec.description}; أمثلة: {examples}; '
            f'الهدف مطلوب: {"نعم" if spec.requires_target else "لا"}; '
            f'مستوى الخطورة: {spec.risk}'
        )
    return "\n".join(rows)


def build_cognitive_guidance() -> str:
    """Shared reasoning contract used by conversational and action-planning prompts."""
    return (
        "قبل الرد، حدّد داخلياً نوع الرسالة ومقصدها والكيانات المشار إليها، "
        "واربط الضمائر والعبارات المختصرة بسياق المجموعة والردود السابقة. "
        "فرّق بدقة بين الطلب المباشر والسؤال والاقتراح والاحتمال والنفي والاقتباس والمزاح. "
        "إذا نقصت معلومة لازمة فاطلب توضيحاً واحداً ولا تخمّن. "
        "استخدم القدرات المسجلة فقط؛ لا تخترع وظيفة غير موجودة ولا تدّعِ تنفيذ شيء. "
        "كل مجموعة لها سياق وذاكرة مستقلان، ولا تنقل أي معلومة بين المجموعات. "
        "إضافة قدرة جديدة تُعرّف في سجل القدرات لتظهر تلقائياً ضمن سياق الفهم."
    )


def build_admin_intent_prompt(context_lines, reply_line: str, request_text: str) -> str:
    """Compatibility entry point for the unified intent-and-plan pipeline."""
    return build_owner_action_prompt(
        context="\n".join(context_lines) if context_lines else "",
        reply_context=reply_line,
        utterance=request_text,
    )


def admin_capability_specs() -> dict:
    """Return legacy-compatible admin specs backed by the shared registry."""
    return {
        spec.capability_id: {
            "description": spec.description,
            "examples": list(spec.examples),
            "target": spec.requires_target,
            "risk": spec.risk,
        }
        for spec in planner_capabilities(category="admin")
    }


def capability_audit_metadata() -> dict:
    """Return legacy-compatible audit metadata from the canonical registry."""
    result = {}
    for name, spec in _capability_specs().items():
        if spec.category == "read_only":
            continue
        result[name] = {
            "api_method": spec.api_method,
            "api_supported": spec.api_supported,
            "api_required": spec.api_required,
            "required_rights": tuple(spec.required_rights),
            "executor_present": spec.executor_present,
            "planner_wired": spec.planner_wired,
            "description": spec.description,
            "risk": spec.risk,
        }
    return result
