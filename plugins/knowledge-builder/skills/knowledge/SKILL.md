---
name: knowledge
description: "Route knowledge-base requests to the right skill and reopen the correct customer run."
---

# Read the request first

For an explicit sample or demo request, call kb_demo with scenario payments or travel, then kb_panel with the returned id. Label the records as fictional. Continue eligible draft work after the user responds. Starting a real customer run always uses initialize.

For a new or ongoing multi-step build, follow the workflow skill. For a question about existing knowledge use answer. For a progress request use status. For a scoped request select initialize, preflight, discover, catalog, design, build, verify, publish or refresh. Read the selected SKILL.md before acting. Direct calls end at their requested output.

Use kb_runs only to locate a user-identified run. Confirm ambiguous bindings. A new request must never silently select the most recent tenant. When a run exists, use kb_panel with its ID for an interactive view. On hosts without the panel use kb_get. Read references/operations.md for all record and decision operations.

[Tool contracts and record conventions](references/operations.md)

Route team knowledge-base requests to the team hub workflow. Default to a searchable private preview when live sharing is undecided. [Team hubs](../../docs/team-hubs.md)

Route incremental changes to refresh, run handoffs or major decisions to changelog, and placement of a built layer to hosting.
