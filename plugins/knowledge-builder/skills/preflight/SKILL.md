---
name: preflight
description: "Check which authorized connectors, object types and destinations actually work."
---

# Test one representative object

Inventory the tools currently exposed in the host and reuse the caller identity. Test search and a fetch of a representative item within scope. Search results alone do not establish read access or exhaustive coverage. Record kb_capabilities separately per provider, boundary, object type and operation. Use operation read or fetch for a successful content read. Track paging, link following and change detection when relevant.

Follow a real reader question through the current system. Identify the canonical store, reader entry point, search or database service if any, deployment owner and update route. Read a runbook, repo configuration or destination metadata for evidence. Record existing infrastructure separately from tools exposed to this session. Check read, search, write, identity, and refresh separately when they affect the choice. Mark an unobserved capability unknown. Ask only if its answer changes the design.

If the host lacks the integration, record unknown or denied with a concrete observation and continue other sources. Test the first authorized real destination write by readback when the workflow reaches delivery. Do not create dummy pages or auto-enable a connector. See ../knowledge/references/adapters.md.

[Tool contracts and record conventions](../knowledge/references/operations.md)

Use [Updates in Codex](../knowledge/references/updates.md) for the user-facing reply.
