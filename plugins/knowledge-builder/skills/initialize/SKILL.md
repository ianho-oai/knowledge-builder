---
name: initialize
description: "Bind a new knowledge project to its actual sources, intended readers and outcome."
---

# Establish the customer boundary

Extract the tenant, title, allowed source boundaries, intended audience, content owner and desired deliverable from the request. Identify the approved destination if sharing is requested. For private research set destination to private local store or an explicitly named authorized area. Confirm the local private ledger is appropriate for this material. Use the host conversation alone if persistent local authoring is disallowed.

Use kb_create with goal map, draft or release and one or more questions. Each needs a stable id, natural-language question, acceptance criterion and required flag. Ask only for missing choices that change the outcome. When a run needs an isolated local ledger, set KB_HOME to an owner-only workspace folder before calling the shipped server.py CLI. Use the native MCP store for the whole run if isolation at that path is unnecessary. Do not probe unrelated runs to find the store. Save the actual id from kb_create and keep using that store. Use schema discovery or server.py describe for preflight. A placeholder run ID cannot test connectivity. Move directly to the next eligible action. Never silently inherit scope from another customer.

[Tool contracts and record conventions](../knowledge/references/operations.md)

For a team hub identify the intended readers, owner, contribution route and usable home. Set contribute_url on kb_create when the team has an approved HTTPS route. A private preview can proceed before choosing a live destination. [Team hubs](../../docs/team-hubs.md)

Use [Updates in Codex](../knowledge/references/updates.md) for the user-facing reply.
