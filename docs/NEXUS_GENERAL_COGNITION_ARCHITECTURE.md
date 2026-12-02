# NEXUS General Cognition Architecture

Status: design baseline
Date: 2026-12-02
Target branch: `feat/nexus-general-cognition-20261202`

## Purpose

Move NEXUS from phrase-triggered, feature-specific interpretation toward one general intent-understanding and capability-planning pipeline. A new capability should be added by registering its contract and trusted adapter, not by adding another collection of keywords, aliases, or special-case prompt instructions.

This design does not promise perfect interpretation of every utterance. It aims to generalize to unseen wording and ask a focused clarification only when the user's intent, target, or required parameters are genuinely ambiguous.

## Current-state findings

The current code has useful foundations, but the paths are not yet one general system:

1. `nexus_brain.py` stores a hand-maintained `_ADMIN_CAPABILITIES` dictionary and builds an admin-only manifest from it.
2. `_CAPABILITY_AUDIT_METADATA` is maintained separately, so capability descriptions, risk, API support, executor status, and planner wiring are not yet one complete contract.
3. `bot.py` still gates owner requests using a keyword regex before invoking the model.
4. `nexus_permissions.py` contains a phrase/alias parser for Arabic permission requests, and `bot.py` routes those requests around the general model planner. This is the clearest source of the word-by-word maintenance burden.
5. The owner planner returns one `action` enum and a feature-specific payload. It is not yet a general multi-intent or multi-step plan.
6. `nexus_tools.py` has a separate read-only dispatcher with hard-coded phrase matching. Admin tool specs are approval gates, while trusted execution remains in `bot.py`.
7. The NEXUS-BRAIN client currently provides inbox and memory operations, while owner administrative planning is still performed by a separate direct provider call in the bot. These responsibilities need a clear boundary; the memory/inbox service must not silently become an authorization or execution service.

## Target architecture

All natural-language requests should pass through the same stages:

1. **Input and context assembly**
   - Capture the current message, reply target, relevant recent turns, group-scoped context, and authorized memories.
   - Preserve provenance: distinguish the current speaker's request from quoted or referenced messages.
   - Keep group and user memory scopes isolated.

2. **General intent understanding**
   - Produce a structured, capability-independent intent frame.
   - Identify speech act (request, question, statement, hypothetical, quotation, negation, joke), goal, entities, references, constraints, time/duration, requested outcome, and uncertainty.
   - Resolve pronouns and elliptical follow-ups against supplied context.
   - Do not use a keyword allow-list as the entry gate for understanding.

3. **Capability discovery**
   - Read one canonical registry of capabilities.
   - Each capability contract describes its purpose, input schema, examples, effects, risk, required authority, confirmation policy, and trusted adapter.
   - Present only capabilities that are implemented and enabled in the current runtime.
   - The model selects from registered capabilities; it cannot invent tools or execution code.

4. **Planning**
   - Convert the intent frame into a typed plan that may contain multiple compatible actions and dependencies.
   - Keep the plan separate from execution.
   - Preserve unspecified values; never infer a destructive or permission-changing value from silence.
   - Detect contradictions and unresolved references before proposing an action.

5. **Policy and authorization gate**
   - Deterministically verify the real Telegram owner/admin identity, current bot rights, target, scope, capability availability, and risk.
   - Treat model output as untrusted proposed data.
   - Require explicit owner approval for high-impact actions and re-check authorization and live rights immediately before execution.
   - Questions, quotations, hypotheticals, and negated requests must not become pending actions.

6. **Trusted execution**
   - Route approved plans through registered adapters.
   - Keep Telegram API calls and authoritative state inside PARADOX-BOT.
   - The reasoning service must never directly mutate Telegram or claim an action succeeded without an execution result.

7. **Result and learning loop**
   - Return actual tool outcomes to the conversational layer.
   - Record anonymized evaluation cases and failure categories where appropriate.
   - Do not automatically turn a single correction into a permanent phrase rule. Improve the general model, schemas, context handling, or capability descriptions instead.

## Canonical capability contract

The long-term registry should replace the parallel hand-maintained lists. Each entry should contain at least:

- stable capability ID and human-readable description;
- natural-language examples as guidance, not a required phrase list;
- typed input schema and validation rules;
- effect classification (read-only, reversible, destructive, permission-changing);
- required Telegram API support and bot rights;
- trusted executor adapter and availability state;
- risk level and approval requirements;
- result contract and safe failure behavior.

The planner schema, capability audit, user-facing capability discovery, and executor routing should all be generated from this registry. A capability without a validated executor must never be offered as executable.

## Intent and plan contracts

The first implementation should introduce versioned typed structures rather than continue expanding a single `action` JSON object.

An intent frame should represent:
- speech act and whether an action is actually requested;
- goal and desired end state;
- entities and context-resolved references;
- explicit constraints and parameters;
- confidence/uncertainty reasons and missing required information.

A plan should represent:
- one or more registered capability IDs;
- validated arguments for each capability;
- dependencies and execution order;
- expected effects and risk;
- whether approval is required;
- a human-readable preview.

The model may propose these structures, but deterministic validators and policy gates remain authoritative.

## Migration strategy

### Phase 0 — Architecture baseline
- Record the current-state findings and target contracts.
- Keep production behavior unchanged.

### Phase 1 — Canonical capability registry
- Consolidate capability descriptions, schemas, risk, API support, rights, adapters, and approval metadata.
- Generate the planner manifest and capability audit from that source.
- Preserve all existing executors and approval checks.

### Phase 2 — General intent frame
- Add one capability-independent intent representation and validation layer.
- Remove the keyword regex as the semantic entry gate only after equivalent safety behavior is covered by policy tests.
- Do not yet remove the legacy parser until the new path passes shadow evaluation.

### Phase 3 — Registry-driven planner and adapters
- Replace feature-specific action JSON with typed plans over registered capabilities.
- Support multiple compatible actions and dependencies.
- Keep all mutations behind the existing approval and execution-time authorization path.

### Phase 4 — Shadow evaluation and gradual cutover
- Run old and new interpretation paths side-by-side without executing the shadow plan.
- Compare intent frames, chosen capabilities, arguments, ambiguity decisions, and safety outcomes.
- Enable the new path only after it meets the acceptance criteria.

### Phase 5 — Remove phrase-specific routing
- Retire the local permission parser and hard-coded read-only phrase matchers only when their behavior is covered by the shared pipeline and registry.
- Retain deterministic validators for security, schemas, permissions, and API limitations.

## Acceptance criteria

The architecture is successful only when:

1. Previously unseen paraphrases can select the same registered capability without adding aliases or regexes.
2. The same intent frame can be used for admin requests, read-only tools, and future capabilities.
3. A new capability can be integrated by registering its contract and trusted adapter, without editing a central prompt or adding phrase-specific routing.
4. Multiple requested changes can be represented in one plan while preserving unmentioned settings.
5. Ambiguous, contradictory, quoted, hypothetical, and negated requests do not execute.
6. Authorization, live Telegram rights, explicit approval, and execution-time re-checks remain enforced outside the model.
7. Evaluation includes held-out paraphrases and adversarial safety cases, not only exact example sentences.
8. Existing command handlers and bot behavior remain intact during migration.

## Non-goals and safety boundaries

- Do not promise that the model will understand every possible sentence perfectly.
- Do not remove deterministic validation or Telegram permission checks in the name of flexibility.
- Do not let a model-generated capability name or arguments directly invoke arbitrary Python functions.
- Do not deploy experimental interpretation changes directly to production.
- Do not change existing menus, commands, or group settings as part of the architecture migration.
