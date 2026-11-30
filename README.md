# PARADOX-BOT

## Optional NEXUS-BRAIN connection

The bot can send addressed NEXUS chat requests to the independent durable
NEXUS-BRAIN inbox instead of calling its local Gemini/Groq path.

Configure these environment variables on the bot service:

- `NEXUS_BRAIN_URL`: base URL of the deployed NEXUS-BRAIN API (without /v1).
- `NEXUS_BRAIN_API_TOKEN`: the same bearer token configured as
  `NEXUS_API_TOKEN` on NEXUS-BRAIN. Store it only in the hosting provider's
  secret/environment-variable settings; never commit it.

When both values are present:
- Telegram's actual update ID, sender ID, chat ID, and message text are sent to
  the durable inbox. The bot does not invent identity from message text.
- NEXUS-BRAIN processes the update in its separate worker. The bot polls for
  the result in a background task and replies in the originating chat/topic.
- The bot includes a short recent context excerpt from that same group only.
- Explicit “remember” requests use the brain memory API. Other eligible messages
  are sent to the brain's conservative selective-memory gate in the background.
- “شنو تتذكر عني” reads the authenticated member's global and current-group
  personal memories. “امسح ذاكرتي” requests deletion of that member's saved memories
  and conversation turns across groups.
- “تذكر للمجموعة ...” stores group-owned shared memory only after the bot verifies
  the sender is a group administrator. “ذاكرة المجموعة” and “العقل الجماعي” read
  facts for the current chat only. “امسح ذاكرة المجموعة” deletes shared facts only
  after administrator verification. Legacy local group facts are migrated in batches
  of at most 10 only when their original author is still a current Telegram/internal
  group administrator; unverifiable authors are not migrated. These shared facts are separate from members'
  personal memories and are included in AI context only for their originating group.
- The bot reports failure rather than claiming a memory operation succeeded if the
  brain cannot confirm it.
- A local per-group delivery ledger prevents routine duplicate replies after
  a Telegram update is replayed.
- If inbox submission fails, the existing local Gemini/Groq path remains as a
  fallback. Existing moderation, command handling, and owner approval checks
  remain in the bot.

NEXUS-BRAIN and its worker must be deployed and migrated before enabling these
variables. This change does not deploy either service or change Railway settings.

Telegram's sendMessage API does not provide an idempotency key, so no adapter can
guarantee exactly-once delivery across a crash in the narrow interval after
Telegram accepts a message but before the bot persists its delivery record.
