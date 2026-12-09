# Use the customer's existing tools

Select by required capability, tenant and object type. Native IDs and audience boundaries must survive normalization. Read search results through the actual fetch/open operation. Confirm the content's revision or record observation time. Follow a bounded query page by page. Zero hits from one query do not prove source absence.

| Source family | Trace | Important distinction |
| --- | --- | --- |
| GitHub or another Git host | Search the scoped repo, fetch a file at a commit, trace callers, linked issues and ownership. Save repo/path/commit/anchor. | A declared dependency establishes configuration. Runtime use needs separate evidence. |
| Confluence or other wiki | Search the authorized space, open the current page/version, inspect parent, owner, effective date and linked exceptions. | Page edits, archived versions and policy authority are different signals. |
| SharePoint or Drive | Discover the specific site/drive and object type, search, then fetch a real document or page. Preserve site/drive and item identity. | Reading files alone does not establish support for Site Pages or access by another reader. |
| Email or chat | Search the scoped mailbox/channel and date range, open the relevant message or thread, separate assertion from approved decision. | Sensitive subjects and participant names can be restricted. Keep the shared lookup rule audience-safe. |
| Customer search service | Run a held-out native query, inspect returned originals, record recall, stale records and access behavior. | Search ranking alone does not grant authority or access. |
| Local directory | Use scripts/local_sources.py on an explicitly permitted directory, inspect the original file, record path and digest. | The user running search must have file access; assigning a wider pack audience requires a separate decision. |

**New adapter.** Identify supported search, fetch, pagination, revision, access, deletion and link operations. Probe only what the workflow needs. Record one native example and one missing/denied case. Unknown coverage remains open. Use native credentials through the host.

**Native repo delivery.** Check the agreed repository, directory, branch and readers. Read the current revision. Export the verified guide privately. Apply the minimal diff using the authorized Git tools, preserve human edits, honor the selected branch/PR flow and read the new commit back. An open PR is a proposed change. Record a published receipt only for the authorized release location. On conflict re-read and show the proposed merge.

**Wiki delivery.** Resolve site, space, parent and expected audience. Read the current native page version. Save to a new revision using the native optimistic concurrency control; use a new immutable child and an authorized pointer update when conditional editing is unavailable. Verify the saved version as a reader, then record the receipt. For withdrawal update or remove the controlled publication through native tools and verify. A missing write/readback leaves the delivery pending. Never copy private test answers, draft source snippets or restricted titles into broader destinations.
