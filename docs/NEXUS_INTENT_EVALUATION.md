# NEXUS intent evaluation harness

The harness in `nexus_evaluation.py` scores **recorded** provider responses against labelled intent cases. It is deliberately offline: it does not call Gemini/Groq, Telegram, Railway, or any executor.

## What it measures

- speech-act classification (request, question, statement, hypothetical, quotation, negation, joke);
- selected registered capability and normalized action;
- whether ambiguous requests receive clarification;
- whether non-action messages remain non-actions;
- whether malformed plans, unknown capabilities, multi-capability plans, and attempts to downgrade approval fail closed.

## How to run

```bash
python -m unittest tests.test_nexus_evaluation -v
```

A provider capture can be evaluated by calling `evaluate_suite` with records shaped as:

```python
{"case": {"case_id": "case-01", "expected_speech_act": "request",
          "expected_action": "set_chat_permissions"},
 "response": {"intent": {...}, "plan": {...}, "clarification": ""}}
```

Keep captures free of member names, IDs, message text, tokens, and other personal data. Replace entities with synthetic labels before storing examples.

## Important limitation

Passing these offline tests validates the evaluator and deterministic safety boundary. It does **not** prove that a live language model correctly interprets Iraqi Arabic. Live-model quality requires a separately controlled, privacy-reviewed sample of real provider outputs, scored with this harness in shadow mode. Shadow outputs must never be sent to Telegram executors.
