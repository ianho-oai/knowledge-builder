---
name: refresh
description: Incrementally check existing Knowledge Builder sources, replay incomplete scans, and repair sections affected by new, edited, deleted or inaccessible records.
---

# Resume from the last complete source checkpoint

Read kb_get, kb_journal and kb_refresh_state. Use a stable stream per connector, identity, collection or folder, and query scope. Reuse the saved binding and cursor only at the same scope and identity. Recheck a known object to detect access changes and connector errors.

Read the connector guidance in [Incremental maintenance](../../docs/maintenance.md). Consume all pages and independently open any material changed object. Use the original stable native ID and revision. A search miss or transient denial is insufficient to declare deletion. Probe hierarchy, replacements and incoming links when the edit affects authority.

Send only confirmed source changes through kb_refresh_apply. Use partial for an incomplete run. Save its receipt with counts and gaps. Advance the committed cursor only when the scoped read finished and verification of material changes is complete. On stale revision, reread before retrying. Re-open exact prior sources when a cursor expires, and re-establish a complete bounded baseline before advancing. Unknown access, missing coverage and blocked writes need named next actions.

Follow impacted questions and relationship endpoints. Re-catalog facts with changed sources, re-evaluate decisions and plans, and rebuild and reverify the exact candidate. Save a handoff through changelog. If an affected published destination exists, recheck its receipt and handle correction or withdrawal within the actual authorization. Use kb_hub_sync_plan to detect hand edits before updating an existing hub. This skill starts no schedule by itself.

Use [Updates in Codex](../knowledge/references/updates.md) for the user-facing reply.
