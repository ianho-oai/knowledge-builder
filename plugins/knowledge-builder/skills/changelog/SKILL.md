---
name: changelog
description: Save consequential Knowledge Builder changes, decisions, trade-offs and handoff checkpoints, or resume from an existing private run.
---

# Resume from the private ledger

Use the saved tenant-qualified run ID. Read kb_get, kb_journal, kb_refresh_state and, for exact receipts, kb_history. Reopen required originals if coverage is old or identity has changed. Compare revisions before continuing. The store belongs to the local executor account. A different executor needs an authorized handoff and access to the same scoped state.

Use kb_checkpoint after a meaningful discovery boundary, change, hosting decision or blocker. Include a concise summary, the next executable action, the accountable owner, and optional trade-offs and receipt references. Preserve the human's exact choices through the decision flow. Avoid raw records, credentials, copied email and unneeded personal data. The canonical journal is in the existing private run store. Keep reader exports free of private journal entries.

Use [Updates in Codex](../knowledge/references/updates.md) for the user-facing reply.
