# NEXUS intent evaluation harness

`nexus_evaluation.py` scores **recorded** provider responses against labelled cases. It is offline: it does not call Gemini/Groq, Telegram, Railway, or any executor.

## Coverage

- Speech-act classification: request, question, statement, hypothetical, quotation, negation, and joke.
- Registered capability selection and normalized action.
- Clarification for ambiguous requests.
- Person-vs-message reference selection, including exact reply messages and the prior message in a trusted reply chain.
- Reply-chain direction: distinguish the author of the directly referenced reply from the author of the message it replies to; ambiguous direction must be clarified.
- Non-action messages remaining non-actions, even if a response contains a hallucinated plan.
- Fail-closed handling for unknown capabilities, multi-capability plans, malformed responses, and attempts to downgrade approval.

## Run

```bash
python -m unittest discover -s tests -p 'test_nexus_evaluation.py' -v
```

Use `evaluate_suite` with records shaped as `{"case": {...}, "response": {...}}`. Store only synthetic or privacy-reviewed captures; replace member names, IDs, message text, tokens, and other personal data before saving examples.

## Limitation

Passing offline tests validates the evaluator and deterministic safety boundary. It does **not** prove that a live model correctly interprets Iraqi Arabic. Live-model quality requires a separately controlled, privacy-reviewed sample of provider outputs scored in shadow mode. Shadow outputs must never be sent to Telegram executors.
