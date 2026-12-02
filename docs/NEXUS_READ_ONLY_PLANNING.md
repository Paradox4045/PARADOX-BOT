# NEXUS read-only capability planning

The canonical capability registry exposes read-only adapters for the group's music-search setting, protection configuration, and interaction features. The interaction reader reports welcome, the group-level NEXUS switch, NEXUS AI, and NEXUS social interaction. It warns explicitly when the master NEXUS switch is disabled. The protection reader reports the master protection switch, bad-word filter, bot-join monitor, raid-join protection, anti-spam lock, and link lock from the current group's authoritative local settings. It warns explicitly when the master protection switch is off. The new prompt contains only registered read-only capabilities; the normalizer rejects administrative capabilities, action requests, low-confidence output, unresolved plans, and multiple independent steps.

All read-only adapters are selected by exact capability ID and then checked against the canonical registry, adapter identity, read-only status, and group scope. The model never supplies the answer: the adapter reads the authoritative local group settings.

The existing phrase matcher remains available for compatibility until the next integration phase routes addressed read-only requests through the model planner. This change prepares and tests that safe boundary without changing live message routing yet.

Run:

```bash
python -m unittest discover -s tests -v
```
