# Incremental maintenance and portable data

The agent reads the original authorized connector. The plugin persists the scoped checkpoint and applies reviewed changes to its private ledger. The same workflow works on a connector that exposes only bounded search and exact-object reads.

| Source | Prefer | Fallback and limits |
| --- | --- | --- |
| Outlook or other mail | A delta or change feed for each authorized mailbox folder when the connector exposes it. Consume every page and keep the final token. | Requery an overlapping time window using the supported received or modified timestamp. Deduplicate by the provider's stable item ID. Moves can appear as a removal and arrival. Verify the destination folder is in scope. |
| Repository | Compare the stored commit or revision against the current resolved ref. Read altered files or approved records at the new revision. | If history diverges, compare a bounded approved path inventory against its prior stable IDs. Distinguish a rename from a deletion and follow links pinned to older revisions. |
| Confluence or other wiki | Provider changes feed if exposed. Save a stable space or project boundary and content version. | Search a bounded last-modified window and fetch exact originals. Recheck known IDs to distinguish moved, archived, denied and unavailable pages. |
| Drive, Pages or documents | Provider change token, revisions or native page sequences in the authorized collection. | Compare a bounded modified-time window and re-open known originals. Record a listing count and page boundaries as coverage, with explicit gaps. |
| Slack or chat | Authorized channel history and an edit/delete feed when available. | Overlap timestamp windows. Reopen known threads for edits, late replies and permissions. A search absence does not prove deletion. |

Pass the saved kb_capabilities record ID as the stream binding. Label a provider-issued continuation as `provider_cursor` and a complete bounded time or revision boundary as `watermark`. Never put authentication headers, credentials or signed download links in the journal. If a native cursor carries access, keep it in the provider's approved storage and store an opaque reference here. Capture complete, partial and blocked coverage. On a partial scan the prior cursor stays committed, and confirmed individual changes can be applied immediately. A complete scan updates source records and its cursor in one transaction. The receipt reports whether the cursor actually changed. An unchanged item does not invalidate a draft just because it was inspected again.

Relationships are private discovery records grounded in both source versions. Capture only relationships that could change lookup or source precedence. A portable build includes endpoint IDs and relation types only where both sources are already part of an eligible topic and the versions match. Reviewer evidence and operator notes stay in the ledger.

## Export and placement

A normal discovery finishes with scripts/export_handoff.py and delivers summary.md and discovery-report.md alongside raw/. A raw-only export can also be requested for a versioned local candidate. Ask kb_data for the reviewed structured rows and kb_host_options for a sizing recommendation. To get a portable directory, run:

```sh
python3 scripts/export_layer.py RUN_ID ./private-data --candidate CANDIDATE_HASH
```

The owner-private revision directory contains Markdown, normalized JSON, relational SQLite, searchable text records in JSONL and a checksum manifest. JSONL is ready to feed an authorized embedding or search process. Each row includes text, source keys, aliases and lookup steps. The JSON and SQLite layers record the verification status at export time. Export needs no embeddings, API calls or vector service. Source bodies stay at their originals. Select a publish destination separately and only after evaluating existing infrastructure, identity, costs and access. New hosting and publication require the user’s explicit authorization. Prior copies may need separate withdrawal when their sources change.

The private ledger contains journal entries, refresh checkpoints, recorded decisions, receipts and revisions. Use the changelog skill to resume rather than starting over.
