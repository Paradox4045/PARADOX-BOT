# PARADOX 404 / NEXUS — Feature Centers and Operational Commands

This document records the agreed grouping and the current first operational release.
All new feature data is scoped to the group's `chat_id`.

## Existing main menu policy

Keep the existing eight main-menu sections exactly as they are. No new top-level sections.

## Feature grouping

1. **مركز الحماية والأمان:** مركز العمليات، الدفاع التكيفي، كشف مؤشرات الحسابات المشبوهة، التراجع عن بعض العقوبات القابلة للعكس، والأرشيف الجنائي.
2. **نظام السمعة والتقييم:** نقاط، مستويات، وترتيب أعضاء. النقطة الأساسية تُمنح كل عشر رسائل مسجلة، مع نقاط إضافية للفوز بتحدي اليوم.
3. **مركز الإحصائيات والتقارير:** لوحة مراقبة المجموعة والتقرير اليومي المبني على الأحداث والسجلات المتاحة.
4. **الذكاء الاصطناعي:** المحقق الذكي، العقل الجماعي، التنبؤ بالمشاكل، المدير التنفيذي، تحليل نمط المشاركة، وملخص المحادثات الخاص الموجود مسبقاً.
5. **مركز التفاعل والفعاليات:** تحدي حساب يومي، إضافة إلى ألعاب NEXUS الحالية.
6. **مركز الإعلانات:** جدولة إعلان مرة واحدة أو بشكل متكرر.

## Operational group commands

| Feature | Command |
|---|---|
| Investigator search | `المحقق كلمة أو اسم أو معرّف` |
| Group reputation board | `السمعة` |
| Personal reputation points | `نقاط سمعتي` |
| Group dashboard | `لوحة المجموعة` |
| Daily report now | `التقرير اليومي` |
| Enable daily report (owner) | `تشغيل التقرير اليومي` |
| Disable daily report (owner) | `إيقاف التقرير اليومي` |
| Review suspicious-account signals | `فحص الوهميين` |
| Adaptive defence / risk estimate | `الدفاع التكيفي` |
| Participation-style summary | `تحليل نشاطي` |
| Collective memory view | `العقل الجماعي` |
| Executive overview | `المدير التنفيذي` |
| Operations center | `مركز العمليات` |
| Evidence archive | `الأرشيف الجنائي` |
| Recommendations | `اقتراحات نيكسوس` |
| Undo latest reversible moderation action | `تراجع` |
| Daily challenge | `تحدي اليوم` |
| One-time ad | `إعلان جدولة 2h نص الإعلان` |
| Repeating ad (minimum 1h) | `إعلان متكرر 24h نص الإعلان` |

## Scope, safety and limitations

- All reputation, challenge, events, scheduled messages and feature records are stored per group.
- Existing commands, role hierarchy, protection rules, backup/restore, music search and private recap remain in place.
- Owner-only operations remain owner-only; review and reporting commands require group administration.
- Suspicious-account signals use only limited observable hints (for example, missing username or public profile photo). They are review leads, not proof of a fake account, and never trigger automatic bans.
- Adaptive defence currently calculates a transparent risk indicator and recommends review; it does not silently change protection settings or punish members.
- Investigator searches recorded events, reports and admin logs; it does not claim access to Telegram's complete historical message archive.
- The participation analysis describes group activity only; it is not a psychological/personality diagnosis.
- Undo supports recorded warnings, mutes and bans when Telegram permits reversal. Deleted messages cannot be restored by Telegram.
- Daily reports summarize recorded bot data; they do not fabricate missing history.
- Repeating ads are sent on a fixed interval and can be stopped by removing the scheduled item using the existing cancellation command.
- Challenge mode currently provides a daily arithmetic challenge and a first-correct-answer reward; broader contest formats remain future expansion work.

## Implementation status

This branch adds the first operational engines and text commands for the grouped features. It is not a claim that every advanced concept is complete: deeper AI investigation, adaptive policy automation, richer contest formats, advanced personality modelling, and full ad editing controls remain follow-up engineering work. Test the branch build and Telegram behaviour before considering it production-ready.

## NEXUS expansion release — newly added operational features

- **Achievements:** `إنجازاتي` derives group-local badges from recorded messages, reputation points and challenge wins. `إنجازات المجموعة` is admin-only.
- **Member appeals:** `استئناف سبب الاعتراض` records one pending appeal per member and group. Admins review with `الاستئنافات`, `قبول استئناف رقم`, or `رفض استئناف رقم`. A decision is recorded only; it never silently reverses a sanction.
- **Group reminders:** the group owner can schedule `تذكير 2h نص التذكير`, list them with `التذكيرات`, and cancel by the existing scheduled-message cancellation command.
- **Emergency mode:** the group owner can use `تفعيل وضع الطوارئ` / `إيقاف وضع الطوارئ`. During emergency mode, non-admin links and forwarded messages are blocked even if normal link/forward locks or general protection are disabled. Existing admin and protection-exemption bypasses remain intact.
- All new records are stored under the current group's `chat_id`; legacy group data is retained.
