---
name: workflow
description: "Coordinate an adaptive knowledge-building run, including clarifications and resumable checkpoints."
---

# Start or resume

Start with initialize for a new run. Resume from the tenant-qualified run ID. Read kb_get on entry and when the next step depends on changed state. Use revisions returned by successful writes for the next batch. Discuss consequential decisions directly in chat.

Evaluate each question separately. Move from preflight to discovery when a search and fetch work for the relevant object type. Continue in-scope leads before interrupting the user. When evidence is sufficient move to catalog and design. Build ready sections while other branches wait. Source-map requests finish at discovery. Individual draft requests finish at a readable candidate. Release requests need fresh-reader evidence and local operator approval. After each stage read its owning skill and stop at the authorized outcome.

A material ambiguity becomes a kb_decisions record with options, consequences, owner and blocked work. Ask one useful question. Provide free text, defer and refer. Re-read before asking again. Use when to queue a conditional follow-up keyed to an earlier decision ID and exact answer; or create new questions as evidence changes. After a correction recheck dependent evidence and active branches. Continue independent work. See ../knowledge/references/decisions.md.

[Tool contracts and record conventions](../knowledge/references/operations.md)

Finish discovery by following build and exporting the five-minute summary, detailed report and raw files. For a source-map-only request export the report with coverage and mark any empty reader layer explicitly. For a full handoff, use hosting before export. Rank the best fit and up to two credible alternatives. Implement it only when the customer opts in.

For an existing run, use refresh for bounded connector changes and changelog for durable handoffs. After the local data exists, use hosting when the user wants a destination. Keep a local result available while the decision is pending.

Use [Updates in Codex](../knowledge/references/updates.md) for the user-facing reply.
