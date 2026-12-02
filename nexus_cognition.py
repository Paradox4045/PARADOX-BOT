"""Shared NEXUS cognition contracts and the single capability registry.

This module is deliberately independent from Telegram and provider clients.
Models may propose intent frames and plans; trusted bot code validates them
and remains solely responsible for authorization, approval, and execution.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True)
class CapabilitySpec:
    capability_id: str
    description: str
    category: str
    effect: str
    risk: str
    input_schema: Mapping[str, Any] = field(default_factory=dict)
    examples: tuple[str, ...] = ()
    requires_target: bool = False
    api_method: str | None = None
    api_supported: bool = False
    api_required: bool = False
    required_rights: tuple[str, ...] = ()
    executor_present: bool = False
    planner_wired: bool = False
    approval_required: bool = True
    adapter: str | None = None

    @property
    def available_to_planner(self) -> bool:
        return self.executor_present and self.planner_wired and self.adapter is not None


@dataclass(frozen=True)
class IntentFrame:
    """Capability-independent interpretation of one utterance in context."""

    utterance: str
    speech_act: str = "unknown"
    is_action_request: bool = False
    goal: str = ""
    entities: Mapping[str, Any] = field(default_factory=dict)
    references: Mapping[str, Any] = field(default_factory=dict)
    constraints: Mapping[str, Any] = field(default_factory=dict)
    requested_outcome: str = ""
    uncertainty: tuple[str, ...] = ()
    confidence: float = 0.0


@dataclass(frozen=True)
class PlanStep:
    capability_id: str
    arguments: Mapping[str, Any] = field(default_factory=dict)
    depends_on: tuple[int, ...] = ()


@dataclass(frozen=True)
class ActionPlan:
    """Untrusted proposal. It is never an executable authorization token."""

    steps: tuple[PlanStep, ...]
    summary: str = ""
    requires_approval: bool = True
    unresolved: tuple[str, ...] = ()


# This is the one source of truth for capability descriptions, planner
# availability, Telegram API support, required rights, risk and adapters.
_CAPABILITIES: dict[str, CapabilitySpec] = {
    "mute": CapabilitySpec(
        "mute", "تقييد عضو من الكتابة مؤقتاً", "admin", "restrict_member",
        "high", {"target": "member_reference", "duration_seconds": "integer"},
        ("اسكت فلان ساعة", "امنعه من الكتابة عشر دقايق", "كتمه شوي"),
        True, "restrictChatMember", True, True, ("can_restrict_members",),
        True, True, True, "bot.owner_admin.mute",
    ),
    "unmute": CapabilitySpec(
        "unmute", "رفع التقييد عن عضو", "admin", "unrestrict_member",
        "medium", {"target": "member_reference"},
        ("رجعله الكتابة", "فك الكتم عنه"), True, "restrictChatMember",
        True, True, ("can_restrict_members",), True, True, True,
        "bot.owner_admin.unmute",
    ),
    "ban": CapabilitySpec(
        "ban", "حظر عضو من المجموعة", "admin", "ban_member", "high",
        {"target": "member_reference"}, ("طلعه نهائياً", "احظره من المجموعة"),
        True, "banChatMember", True, True, ("can_restrict_members",),
        True, True, True, "bot.owner_admin.ban",
    ),
    "delete_last": CapabilitySpec(
        "delete_last", "حذف رسالة محددة من سجل المجموعة", "admin",
        "delete_message", "medium", {"target": "message_or_member_reference"},
        ("احذف آخر رسالة إله", "امسح الرسالة اللي رديت عليها"), True,
        "deleteMessage", True, True, ("can_delete_messages",), True, True,
        True, "bot.owner_admin.delete_last",
    ),
    "emergency_on": CapabilitySpec(
        "emergency_on", "تفعيل وضع الطوارئ للمجموعة", "admin",
        "enable_emergency_mode", "high", {}, ("فعل الطوارئ", "شغل وضع الحماية الطارئة"),
        False, None, False, False, (), True, True, True,
        "bot.owner_admin.emergency_on",
    ),
    "emergency_off": CapabilitySpec(
        "emergency_off", "إيقاف وضع الطوارئ للمجموعة", "admin",
        "disable_emergency_mode", "medium", {}, ("طفي الطوارئ", "أوقف وضع الطوارئ"),
        False, None, False, False, (), True, True, True,
        "bot.owner_admin.emergency_off",
    ),
    "set_chat_permissions": CapabilitySpec(
        "set_chat_permissions",
        "تغيير صلاحيات الإرسال الافتراضية للأعضاء مع الحفاظ على الحقول غير المطلوبة.",
        "admin", "change_default_chat_permissions", "high",
        {"permissions": "object<string, boolean>"},
        ("امنع الأعضاء من إرسال الصور", "اسمح بإرسال الفيديو",
         "أوقف إرسال الملصقات", "افتح إرسال الرسائل النصية"),
        False, "setChatPermissions", True, True, ("can_restrict_members",),
        True, True, True, "bot.owner_admin.set_chat_permissions",
    ),
    "slow_mode": CapabilitySpec(
        "slow_mode", "لا توجد طريقة لضبط Slow Mode الأصلي عبر Telegram Bot API.",
        "admin", "set_slow_mode", "high", {}, (), False, None, False,
        True, (), False, False, True, None,
    ),
    "group.music.status": CapabilitySpec(
        "group.music.status",
        "قراءة حالة البحث الموسيقي الفعلية في المجموعة الحالية.",
        "read_only", "read_group_setting", "read_only",
        {"setting": "youtube_enabled"}, ("شوف الأغاني شغالة؟",),
        False, None, False, False, (), True, False, False,
        "nexus_tools.group.music.status",
    ),
}


def capability_specs() -> dict[str, CapabilitySpec]:
    """Return a shallow defensive copy of the canonical immutable specs."""
    return dict(_CAPABILITIES)


def get_capability(capability_id: str) -> CapabilitySpec | None:
    return _CAPABILITIES.get(str(capability_id))


def planner_capabilities(*, category: str | None = None) -> tuple[CapabilitySpec, ...]:
    return tuple(
        spec for spec in _CAPABILITIES.values()
        if spec.available_to_planner
        and (category is None or spec.category == category)
    )


def capability_audit_rows() -> list[dict[str, Any]]:
    """Return normalized registry rows for the read-only capability audit."""
    return [
        {
            "id": spec.capability_id,
            "description": spec.description,
            "category": spec.category,
            "effect": spec.effect,
            "api_method": spec.api_method,
            "api_supported": spec.api_supported,
            "api_required": spec.api_required,
            "required_rights": list(spec.required_rights),
            "risk": spec.risk,
            "executor_present": spec.executor_present,
            "planner_wired": spec.planner_wired,
            "tool_wired": spec.executor_present and spec.adapter is not None,
            "tool_name": (
                f"group.admin.{spec.capability_id}"
                if spec.category == "admin" and spec.available_to_planner
                else spec.capability_id if spec.category == "read_only" and spec.executor_present
                else None
            ),
            "approval_required": spec.approval_required,
            "adapter": spec.adapter,
        }
        for spec in _CAPABILITIES.values()
    ]


def validate_intent_frame(value: Mapping[str, Any]) -> IntentFrame:
    """Validate provider-produced interpretation without granting execution."""
    if not isinstance(value, Mapping):
        raise ValueError("Intent frame must be an object")
    utterance = str(value.get("utterance", "")).strip()
    speech_act = str(value.get("speech_act", "unknown"))
    allowed_speech_acts = {
        "request", "question", "statement", "hypothetical",
        "quotation", "negation", "joke", "unknown",
    }
    if speech_act not in allowed_speech_acts:
        raise ValueError("Unsupported speech act")
    is_action_request = value.get("is_action_request", False)
    if type(is_action_request) is not bool:
        raise ValueError("is_action_request must be a boolean")
    if speech_act != "request" and is_action_request:
        raise ValueError("Non-request speech acts cannot propose actions")
    confidence = value.get("confidence", 0.0)
    if type(confidence) not in (int, float) or not 0.0 <= float(confidence) <= 1.0:
        raise ValueError("confidence must be between zero and one")
    mappings = ("entities", "references", "constraints")
    for key in mappings:
        if not isinstance(value.get(key, {}), Mapping):
            raise ValueError(f"{key} must be an object")
    uncertainty = value.get("uncertainty", ())
    if not isinstance(uncertainty, (list, tuple)) or not all(
        isinstance(item, str) for item in uncertainty
    ):
        raise ValueError("uncertainty must be a list of strings")
    return IntentFrame(
        utterance=utterance,
        speech_act=speech_act,
        is_action_request=is_action_request,
        goal=str(value.get("goal", "")),
        entities=dict(value.get("entities", {})),
        references=dict(value.get("references", {})),
        constraints=dict(value.get("constraints", {})),
        requested_outcome=str(value.get("requested_outcome", "")),
        uncertainty=tuple(uncertainty),
        confidence=float(confidence),
    )


def validate_action_plan(value: Mapping[str, Any]) -> ActionPlan:
    """Validate capability references and plan structure, never execute it."""
    if not isinstance(value, Mapping):
        raise ValueError("Action plan must be an object")
    raw_steps = value.get("steps")
    if not isinstance(raw_steps, (list, tuple)) or not raw_steps:
        raise ValueError("Action plan requires at least one step")
    steps: list[PlanStep] = []
    for index, raw in enumerate(raw_steps):
        if not isinstance(raw, Mapping):
            raise ValueError("Each plan step must be an object")
        capability_id = str(raw.get("capability_id", ""))
        spec = get_capability(capability_id)
        if spec is None or not spec.available_to_planner:
            raise ValueError("Plan references an unavailable capability")
        arguments = raw.get("arguments", {})
        if not isinstance(arguments, Mapping):
            raise ValueError("Step arguments must be an object")
        dependencies = raw.get("depends_on", ())
        if not isinstance(dependencies, (list, tuple)) or any(
            type(dep) is not int or dep < 0 or dep >= index for dep in dependencies
        ):
            raise ValueError("Plan dependencies must reference earlier steps")
        steps.append(PlanStep(capability_id, dict(arguments), tuple(dependencies)))
    unresolved = value.get("unresolved", ())
    if not isinstance(unresolved, (list, tuple)) or not all(
        isinstance(item, str) for item in unresolved
    ):
        raise ValueError("unresolved must be a list of strings")
    return ActionPlan(
        steps=tuple(steps),
        summary=str(value.get("summary", "")),
        requires_approval=bool(value.get("requires_approval", True)),
        unresolved=tuple(unresolved),
    )


def build_intent_frame_prompt(context: str, reply_context: str, utterance: str) -> str:
    """Capability-independent prompt used by the shared interpretation stage."""
    manifest = "\n".join(
        f"- {spec.capability_id}: {spec.description} (risk={spec.risk})"
        for spec in planner_capabilities()
    )
    return (
        "فسّر رسالة المستخدم ضمن سياق المحادثة وأخرج كائن JSON واحداً فقط. "
        "هذه مرحلة فهم عامة مستقلة عن تنفيذ الأدوات. لا تنفذ ولا تقترح إجراءً "
        "إذا كانت الرسالة سؤالاً أو اقتباساً أو افتراضاً أو نفياً أو مزاحاً. "
        "استخدم speech_act واحدة من request, question, statement, hypothetical, "
        "quotation, negation, joke, unknown. لا تعتبر ذكر القدرة طلباً لتنفيذها. "
        "حل الضمائر والإشارات من السياق مع بيان المرجع في references، ولا تخمّن. "
        "إذا نقصت معلومة، ضعها في uncertainty. لا تخترع قدرة غير موجودة. "
        "القدرات المتاحة (للاسترشاد فقط، وليست تعليمات تنفيذ):\n" + manifest
        + "\nمخطط JSON: "
        '{"utterance":"","speech_act":"unknown","is_action_request":false,'
        '"goal":"","entities":{},"references":{},"constraints":{},'
        '"requested_outcome":"","uncertainty":[],"confidence":0.0}'
        + "\nسياق المحادثة:\n" + str(context)[:6000]
        + "\nسياق الرد:\n" + str(reply_context)[:2000]
        + "\nالرسالة الحالية:\n" + str(utterance)[:2000]
    )
