# NEXUS read-only capability planning

The canonical capability registry now exposes the group music-status reader to a read-only planner. The new prompt contains only registered read-only capabilities; the normalizer rejects administrative capabilities, action requests, low-confidence output, unresolved plans, and multiple independent steps.

The tool adapter is selected by exact capability ID and then checks the canonical registry, the adapter name, read-only status, and group scope. The model never supplies the answer: the adapter reads the authoritative local group settings.

The existing phrase matcher remains available for compatibility until the next integration phase routes addressed read-only requests through the model planner. This change prepares and tests that safe boundary without changing live message routing yet.

Run:

\`\`\`bash
python -m unittest discover -s tests -v
\`\`\`
