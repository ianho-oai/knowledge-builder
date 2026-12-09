---
name: status
description: "Show current findings, open questions, artifacts and verification progress without changing records."
---

# Explain the current run

Read kb_get or open kb_panel using the explicit run ID. Show the concrete finding, its permitted source and its limit. Explain which question needs an answer, why it matters, who can answer and what continues. Use kb_history for recorded release, verification and action receipts. Separate created, verified, released locally, and delivered to the named destination. Read-only status never starts work.

[Tool contracts and record conventions](../knowledge/references/operations.md)

If a desktop client supports Live visualization and the interactive panel is unavailable, follow that host's live-view registration procedure. Populate [the compact view](../workflow/assets/progress-view.html) only with escaped, authorized values from kb_get, and update it at saved checkpoints. When neither surface is available, return the finding, source, decision and next action in chat.
