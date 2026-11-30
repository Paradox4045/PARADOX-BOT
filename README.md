# PARADOX 404 / NEXUS

Telegram group-management bot with per-group settings, moderation, role permissions, scheduled tasks, backups, and the NEXUS AI assistant.

## Requirements

- Python 3.13 (CI validates on Python 3.13)
- Telegram bot token from BotFather
- Telegram numeric ID of the primary bot owner
- A Telegram group where the bot has the permissions required by the features you enable

Install and run locally:

```bash
python -m pip install -r requirements.txt
python bot.py
```

## Environment variables

| Variable | Required | Purpose |
|---|---:|---|
| `BOT_TOKEN` | Yes | Telegram bot token. Keep it private. |
| `BOT_OWNER_ID` | Yes | Numeric Telegram ID of the primary bot owner. |
| `DATA_FILE` | Recommended in deployment | Path to the persistent JSON data file. |
| `GEMINI_API_KEY` | Optional | Primary NEXUS AI provider. |
| `GROQ_API_KEY` | Optional | Backup AI provider for chat, owner intent planning, and private recaps. |
| `GEMINI_MODEL` | Optional | Gemini model override. |
| `GROQ_MODEL` | Optional | Groq model override. |
| `JAMENDO_CLIENT_ID` | Optional | Enables external Jamendo music search/download where permitted. |

At least one of `GEMINI_API_KEY` or `GROQ_API_KEY` is needed for AI responses. If both are configured, NEXUS uses the primary provider and starts the backup after a short delay or immediately after primary failure.

Without `JAMENDO_CLIENT_ID`, external Jamendo search is unavailable; this does not prevent the rest of the bot from running.

Never commit real tokens, API keys, or exported group data to Git.

## Railway persistent storage

Attach a Railway Volume mounted at `/data` and set:

```text
DATA_FILE=/data/paradox_data.json
```

The application writes its main JSON state to `DATA_FILE`. Per-group backup files are stored under:

```text
<DATA_FILE directory>/backups/<chat_id>/
```

The application keeps the latest 20 local backups per group. These backups share the same volume as the main data file; they are not an off-site disaster-recovery copy. Export important backups to a separate secure location regularly.

When a persistent data file is missing and the legacy project-local `paradox_data.json` still exists, startup attempts a one-time copy into the configured data path. It does not overwrite an existing persistent file.

## Group controls

- `إيقاف البوت`: stops all bot functions in that group, including moderation, protection, AI, scheduled messages, and callbacks.
- `تشغيل البوت`: the only group command accepted while fully paused; only the group owner or an authorized bot-control user can resume it.
- `تعطيل نيكسوس`: disables NEXUS-only features (AI replies, owner AI planning, recaps, NEXUS profiles/features, and NEXUS games) while keeping core group commands, moderation/protection, welcome messages, music-library commands, scheduled group jobs, and backup jobs available. The separate full-pause control remains available.
- Each group's settings, roles, activity, memories, logs, and scheduled tasks are isolated by Telegram chat ID.

The bot must have the corresponding Telegram administrator permissions for moderation, deleting messages, sending media, and other actions.

## Tests

Run the validation suite:

```bash
python -m compileall -q bot.py tests
python -m unittest discover -s tests -v
```

GitHub Actions runs the same compile and unit-test checks for pushes to `main` and `fix/**`, and for pull requests targeting `main`.

## Feature status and limitations

See [FEATURES_ROADMAP.md](FEATURES_ROADMAP.md) for the implemented feature groups, command reference, and explicitly listed limitations. Some advanced centers are operational first versions rather than autonomous security or investigation systems; the bot does not claim access to Telegram's complete historical message archive and does not automatically ban accounts based on suspicious-account signals.


## Optional NEXUS-BRAIN connection

The bot can connect to the separately hosted NEXUS-BRAIN API when `NEXUS_BRAIN_URL` and `NEXUS_BRAIN_API_TOKEN` are configured. Keep the token in Railway secrets; never commit it. Deploy and verify the brain API, PostgreSQL migrations, and worker before enabling these variables. Without them, the existing local AI path remains active.
