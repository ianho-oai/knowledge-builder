---
name: preflight
description: "Check which authorized connectors, object types and destinations actually work."
---

# Test one representative object

Inventory the tools currently exposed in the host and reuse the caller identity. Test search and a fetch of a representative item within scope. Search results alone do not establish read access or exhaustive coverage. Record kb_capabilities separately per provider, boundary, object type and operation. Use operation read or fetch for a successful content read. Track paging, link following and change detection when relevant.

If the host lacks the integration, record unknown or denied with a concrete observation and continue other sources. Test the first authorized real destination write by readback when the workflow reaches delivery. Do not create dummy pages or auto-enable a connector. See ../knowledge/references/adapters.md.

[Tool contracts and record conventions](../knowledge/references/operations.md)
