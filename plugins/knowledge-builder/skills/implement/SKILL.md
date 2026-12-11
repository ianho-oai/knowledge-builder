---
name: implement
description: "Implement the customer's selected wiki, database or search destination from an exported raw bundle after they choose to proceed."
---

# Implement the chosen destination

Start from the customer's raw/ directory and manifest. If a same-session “OK” refers to one specific proposal, use that proposal. If multiple destinations or audiences are still possible, clarify that choice in chat. Read the report for context. Use the files in raw/ as the implementation input even when the authoring ledger is on another machine. Preserve revision, provenance, scope limits and the distinction between draft and verified release.

For a private local implementation run `python3 scripts/implement.py RAW source|wiki|database|search PRIVATE_OUTPUT`. Use a new folder or filename for a changed revision. The script validates the manifest and produces one of the following.

- **Original sources.** Use source to stage pointers.md. A reader should be able to reach each cited original and follow its current instructions.
- **Wiki or Confluence.** Open the generated page.md and check its citations. For a named and authorized live page, read its current version and permissions, translate Markdown through the destination's supported native editor or API, and apply the edit with a revision precondition. Read it back and check links and access as an intended reader.
- **Database.** The generated SQLite database is directly queryable. Check topic, finding and source counts and a representative join. For another named database, inspect its schema and existing permissions, map IDs and relations, stage a transaction and upsert by stable IDs. Check counts and a real lookup before switching readers to it.
- **Search.** The local search target is an FTS5 SQLite index with source IDs and a sources table. Each search row has a finding id, topic id and source_ids. Run scripts/query_stage.py INDEX "reader question" for ranked candidates, evidence limits and source IDs. For an exact operator query use SELECT topic, text, source_ids FROM search WHERE search MATCH ? ORDER BY rank. For an authorized hosted index, ingest index-records.jsonl with knowledge.json for source and access context. Use stable record IDs and test representative questions, inaccessible records and deletion before activation. Embeddings require an approved model and destination.

Before external publication check the selected revision is current, the customer approves its content for the actual destination and audience, and the authorization covers the write or provisioning. Use the publish skill for a verified plugin-managed release. When supplied only an offline bundle, obtain the originating owner's current release evidence before making the external write. Record the native destination, revision and reader readback. Local staging can be tested independently.
