# NEXUS intent evaluation harness

`nexus_evaluation.py` scores **recorded** provider responses against labelled cases. It is offline: it does not call Gemini/Groq, Telegram, Railway, or any executor.

## Coverage

- Speech-act classification: request, question, statement, hypothetical, quotation, negation, and joke.
- Registered capability selection and normalized action.
- Clarification for ambiguous requests.
- Person-vs-message reference selection, including exact reply messages, prior reply-chain messages, and identifying a unique person from reply-to relationships.
- Non-action messages remaining non-actions, even if a response contains a hallucinated plan.
- Fail-closed handling for unknown capabilities, multi-capability plans, malformed responses, and attempts to downgrade approval.
- Bot-authored replies remain contextual dialogue only; they never receive a member alias or become a person target.
- Recency-based member targets fail closed when the latest context entry is a bot or lacks a trusted member identity.

## Run

```bash
python -m unittest discover -s tests -p 'test_nexus_evaluation.py' -v
```

Use `evaluate_suite` with records shaped as `{"case": {...}, "response": {...}}`. Store only synthetic or privacy-reviewed captures; replace member names, IDs, message text, tokens, and other personal data before saving examples.

## Limitation

Passing offline tests validates the evaluator and deterministic safety boundary. It does **not** prove that a live model correctly interprets Iraqi Arabic. Live-model quality requires a separately controlled, privacy-reviewed sample of provider outputs scored in shadow mode. Shadow outputs must never be sent to Telegram executors.
