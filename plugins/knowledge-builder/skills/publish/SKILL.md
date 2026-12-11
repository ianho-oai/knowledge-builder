---
name: publish
description: "Release a verified version to an authorized local or native customer destination."
---

# Confirm the exact release

Use the verified candidate, intended audience, revision and destination from kb_get. The controlling local operator approves this exact version with the local CLI kb_approve_release. Pass its receipt id as authorization to kb_publish. Read back kb_read without a candidate and compare its hash. This promotes the private local release pointer.

When the request includes delivery to a customer repository or wiki, use its bound store instructions in ../knowledge/references/adapters.md. Check permissions, perform the separately authorized native write, read it back as a reader, and save the delivery receipt with kb_delivery. Local release alone does not establish external delivery. For rollback use kb_rollback with a still-valid previously published candidate and new revision-specific operator approval. Verify destination reversals separately.

[Tool contracts and record conventions](../knowledge/references/operations.md)

For a Space or wiki publish the landing and topic pages to the bound parent, record native IDs, and test native search. For a site publish the staged active release to the approved restricted host. Read back the reader entry point before declaring delivery. [Team hubs](../../docs/team-hubs.md)

Use [Updates in Codex](../knowledge/references/updates.md) for the user-facing reply.
