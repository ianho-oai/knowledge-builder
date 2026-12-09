---
name: initialize
description: "Bind a new knowledge project to its actual sources, intended readers and outcome."
---

# Establish the customer boundary

Extract the tenant, title, allowed source boundaries, intended audience, content owner and desired deliverable from the request. Identify the approved destination if sharing is requested. For private research set destination to private local store or an explicitly named authorized area. Confirm the local private ledger is appropriate for this material. Use the host conversation alone if persistent local authoring is disallowed.

Use kb_create with goal map, draft or release and one or more questions. Each needs a stable id, natural-language question, acceptance criterion and required flag. Ask only for missing choices that change the outcome. Read back kb_get and give the user the run ID and next action. Never silently inherit scope from another customer.

[Tool contracts and record conventions](../knowledge/references/operations.md)

For a team hub identify the intended readers, owner, contribution route and usable home. Set contribute_url on kb_create when the team has an approved HTTPS route. A private preview can proceed before choosing a live destination. [Team hubs](../../docs/team-hubs.md)
