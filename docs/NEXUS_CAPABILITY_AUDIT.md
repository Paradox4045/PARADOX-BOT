# NEXUS capability audit (2026-12-02)

This document records what is verifiably present in the current `main` source.
It is an inventory, not a claim that every feature is available in every group.
No Telegram group settings or permissions are changed by this audit.

Audited base commit: `d11fc1ef4daa7448a434afd0b469e689d6567da1`

## 1. AI owner-command path

The natural-language owner path is implemented in `bot.py`:

1. `nexus_owner_command_brain` accepts group/supergroup messages from the verified internal group owner, requires the NEXUS name and an administrative trigger, and rejects explicit negation before asking the intent model.
2. `_nexus_owner_ai_plan` builds a prompt from `nexus_brain.py`'s capability manifest and validates the returned action against `allowed_admin_actions()`.
3. The bot resolves a concrete target where required and checks the target is not a Telegram administrator/creator.
4. The bot creates a pending proposal. It does not execute the proposed action at planning time.
5. `execute_nexus_owner_action` re-checks the approving owner, group, bot membership/rights and target state before execution.

The AI planner's current action manifest is **not** a complete inventory of all ordinary bot commands. It contains the seven actions below.

| AI action | Existing execution path | Telegram method / permission check | Status |
|---|---|---|---|
| `mute` | `mute_member` / `restrict_member_safely` | `restrictChatMember`; bot must be administrator with `can_restrict_members` (or creator) | Implemented; owner approval required |
| `unmute` | `unmute_member` | `restrictChatMember`; bot must be administrator with `can_restrict_members` (or creator) | Implemented; owner approval required |
| `ban` | owner executor calls `ban_chat_member` | `banChatMember`; bot must be administrator with `can_restrict_members` (or creator) | Implemented; owner approval required |
| `delete_last` | owner executor calls `delete_message` | `deleteMessage`; bot must be administrator with `can_delete_messages` (or creator) | Implemented; owner approval required |
| `emergency_on` | writes `nexus_emergency_mode` in this group's bot data | No Telegram admin right by itself; it is an internal bot setting | Implemented; owner approval required |
| `emergency_off` | writes `nexus_emergency_mode` in this group's bot data | No Telegram admin right by itself; it is an internal bot setting | Implemented; owner approval required |
| `set_chat_permissions` | reads current group defaults, merges only explicitly requested fields, then calls `set_chat_permissions` | Bot must be administrator with `can_restrict_members` (or creator) | Implemented; exact changes require owner approval |

## 2. Other existing moderation code (not currently exposed in the AI action manifest)

`admin_action` contains the ordinary command execution route for mute/unmute/restrict/unrestrict, ban/unban, kick, warn/clearwarn, delete, pin/unpin, info, promote and demote. These command handlers have their own internal role checks and Telegram API calls. Their presence in the command system does **not** mean the NEXUS natural-language planner can currently invoke them.

Other existing code includes message-history tracking, spam/duplicate/link protection, warning state, role permissions and member lookup. These are likewise not automatically callable by the AI planner merely because their functions exist.

## 3. Read-only tool registry

`nexus_tools.py` currently registers one tool:

- `group.music.status`: reads the current group's `youtube_enabled` setting and returns its actual stored value.

The dispatcher explicitly refuses tools whose `read_only` flag is false. This remains the read-only lookup path. Separately, `registered_admin_action_tool_specs()` exposes planner-facing admin adapters; these are approval gates, not executable functions. The Telegram mutation remains in `execute_nexus_owner_action`.

## 4. Verified gaps

- There is no live capability report that combines the registered AI actions, ordinary command handlers, and the bot's current Telegram rights into one authoritative response.
- There is no general action registry connecting every existing moderation executor to the NEXUS planner.
- Planner-facing admin adapters are gates only; the actual Telegram call remains in `execute_nexus_owner_action` after explicit owner approval and fresh permission checks.
- `set_chat_permissions` changes only fields explicitly requested by the owner and preserves every other current group permission.
- Telegram Bot API does not provide a method to set the native Slow Mode delay. Do not advertise native Slow Mode configuration as a bot capability.
- A feature being supported by Telegram's API is not proof that this repository has implemented or wired it.

## 5. Safe next implementation steps

1. Add a read-only capability inspection service in PARADOX-BOT. It should report registered executors from code and query the bot's own `getChatMember` status for the current group.
2. Keep three independent facts in each capability record: API support, local executor wiring, and current group rights.
3. Use one canonical registry to build the AI planner's allowed-action schema and the user-facing capability report, rather than maintaining separate hand-written lists.
4. Initially expose only read-only inspection. Do not execute actions from a capability query.
5. In a later change, connect approved admin actions through the existing owner-approval and permission-checking execution path. Do not bypass that path.

## Audit limitations

This is a source-code audit of the named base commit. It does not query a live Telegram group, prove the bot's current admin status, or establish that a Railway deployment is running this exact commit.


## Read-only live report

The audit branch adds `nexus_capability_audit.py` and the owner-only group command
`/nexuscapabilities`. It calls only `get_me` and `get_chat_member`, then reports:
Telegram API support, executor presence, NEXUS planner/tool wiring, and the bot's
current administrator rights. It does not call any mutating Telegram method and
does not authorize an administrative action. Owner approval and the existing
execution-time permission checks remain mandatory.

The report records `setChatPermissions` as implemented and keeps its
required `can_restrict_members` right distinct from `can_change_info`.
Native Telegram Slow Mode remains unavailable through Bot API.


## Canonical metadata source

API method support, required Telegram administrator rights, and executor/planner
wiring flags are now exposed by `nexus_brain.capability_audit_metadata()`.
The audit and planner-facing tool adapters consume that metadata. Only actions
with an implemented executor and planner wiring are exposed to the model.
