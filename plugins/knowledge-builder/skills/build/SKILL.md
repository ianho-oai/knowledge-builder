---
name: build
description: "Generate a customer-specific, versioned reader pack from eligible questions."
---

# Build a representative section

Read kb_get. Check the approved audience and destination, readiness, unresolved work and source revisions. Call kb_build with the latest revision. The result contains a candidate hash, readable Markdown and a diff. Inspect assumptions, exceptions and citations, then read the candidate back using kb_read. Expand only after one useful question works end to end.

Use the local pack exporter for customer-owned files where explicitly authorized. Native stores can receive the same reader guide via their authorized create/revise actions. Keep private source evidence, decisions and answer keys in the private workspace. Report open required questions as partial, and stop for a draft-only request.

[Tool contracts and record conventions](../knowledge/references/operations.md)

For a team or shared knowledge-base request, generate a working hub even when the goal is draft. Call kb_hub for the exact candidate and run scripts/team_hub.py in the installed plugin directory with RUN, the selected private output folder and --candidate HASH. Return the index.html link. Open and test search. Markdown is a companion export. When a native destination is selected, prepare the stable native page set as well. [Team hubs](../../docs/team-hubs.md)

After build, inspect kb_data and show the actual local representation. Where an export is authorized, use scripts/export_layer.py for Markdown, JSON, SQLite and JSONL in one private revision directory. Open the result and validate counts, source links and a representative query. Use hosting only after the raw layer exists.
