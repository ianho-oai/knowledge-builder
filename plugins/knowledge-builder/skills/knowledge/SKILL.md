---
name: knowledge
description: "Route knowledge-base requests to the right skill and reopen the correct customer run."
---

# Read the request first

Use [Updates in Codex](references/updates.md) for chat updates, decisions, and results. Read it before giving a run status or output.

For an explicit sample or demo request, call kb_demo with scenario payments or travel, then kb_get with the returned id. Label the records as fictional. Continue eligible draft work after the user responds. Starting a real customer run always uses initialize.

For a new or ongoing multi-step build, follow the workflow skill. For a question about existing knowledge use answer. For a progress request use status. For a scoped request select initialize, preflight, discover, catalog, design, build, verify, publish or refresh. Read the selected SKILL.md before acting. Direct calls end at their requested output.

Use kb_runs only to locate a user-identified run. Confirm ambiguous bindings. A new request must never silently select the most recent tenant. Read kb_get for the identified run. Read references/operations.md for all record and decision operations.

[Tool contracts and record conventions](references/operations.md)

For team discovery follow workflow and finish with summary.md, discovery-report.md and raw/. Recommend a destination. Route an approved follow-up to [implement](../implement/SKILL.md), including when the customer supplies only the exported files.

Route incremental changes to refresh, run handoffs or major decisions to changelog, and placement of a built layer to hosting.
