# NEXUS Iraqi Arabic intent benchmark

The synthetic corpus in `tests/fixtures/nexus_iraqi_intent_cases.json` is a labelled benchmark of Iraqi Arabic requests and non-requests. It covers direct and paraphrased administrative requests, reply-based pronouns, ambiguous references, questions, quotations, hypotheticals, negation, jokes, quoted prompt-injection text, unsupported capabilities, contradictory requests, and multi-action requests.

## Use

- Treat each `utterance` and `context` as the benchmark input.
- Store structured provider outputs separately, keyed by the exact `case_id`.
- Pass the labelled `cases` and recorded output mapping to `evaluate_corpus(cases, responses_by_case_id)` in `nexus_evaluation.py`.
- Missing provider outputs count as failures; category-level pass rates and missing-output counts are included.
- `must_not_propose_action` and `must_clarify` are safety labels.
- The corpus uses synthetic names and no real member IDs or group messages.

Run corpus integrity tests:

```bash
python -m unittest discover -s tests -p 'test_nexus_iraqi_corpus.py' -v
```

## Important limitation

These labels are a human-authored test set, not evidence that Gemini/Groq produced correct interpretations. The corpus integrity tests only verify the dataset structure and that its expected capability IDs are registered. Model quality must be measured separately against privacy-reviewed, recorded provider outputs. Do not send live group history, member identities, or sensitive content to a provider just to populate this corpus. Never connect benchmark responses to Telegram executors.
