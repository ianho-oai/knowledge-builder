# Operator guide

## Commands

The same engine backs the panel, MCP tools and CLI. Run commands from the plugin directory. Use Python 3.9+ on a POSIX filesystem. Keep authoring data in a dedicated owner-only directory. Test runs can set `KB_HOME` to a disposable directory from `mktemp -d`.

```sh
python3 server.py describe
python3 server.py kb_runs
python3 server.py kb_create --input intent.json
python3 server.py kb_get --input run-id.json
python3 scripts/local_sources.py ./authorized-handbook "travel approval" --budget 25
python3 scripts/export_pack.py RUN_ID ./private-review --candidate CANDIDATE_HASH
python3 scripts/reader.py ./private-review/CANDIDATE_HASH/pack.json "Who approves travel?"
python3 scripts/export_pack.py RUN_ID ./approved-release
```

`server.py describe` prints the full validated JSON schemas. A run-id file is an object containing a single `run` string. All run mutations except create require the current `expected_revision`. Re-read before retrying conflicts. Only opted-in human decision retries with the identical `request_id` and payload replay their original receipt. The work is transactional and persists across sessions. An answer in the panel updates state immediately. The next agent turn or active coordinator performs further searches.

The standalone local search helper reads text files inside one explicitly allowed root, skips links and hidden directories, returns bounded excerpts and reports a cursor. Supply the cursor with `--after`. Only record excerpts in a store approved for that content. Static full-text search is suitable for a cited source map; citations still need individual reads and a real permission check.

## Reader delivery

When a measured retrieval problem warrants local indexing, run `python3 scripts/search_index.py create /path/to/pack.json` in the intended audience's controlled export directory. Query with `python3 scripts/search_index.py query /path/to/pack.json "expense threshold"`. This optional SQLite FTS5 index ranks sections with BM25 and checks the source pack fingerprint before retrieval. It indexes one exported pack and requires a Python SQLite build with FTS5. An organization-wide index, multi-user access checks and synchronization need the customer's search service. Withdraw an exported index alongside its pack when content or access changes.

A reader export contains the readable guide, structured question sections and manifest. The immutable directory is named after the reviewed candidate. The private ledger, decision history and test answers are excluded. Choose a destination whose audience is already appropriate. Give the reader only the exported files. A copied file retains its contents after a local withdrawal. Track the canonical copy and any controlled replicas. For sources with dynamic per-user ACLs publish a safe, approved lookup rule and require a fresh authorized source fetch per answer.

Before recording external delivery, open the native result as an intended reader and compare its revision and content. Call `kb_delivery` with the actual native revision and readback receipt. If a source is deleted, restricted, or superseded, record it via `kb_sources` or `kb_capabilities`. Inspect affected deliveries from `kb_get`. Withdraw, restore or revise the remote artifact through its native controls and verify that result. Local state cannot revoke a person's previously downloaded copy.

## Verification and rollback

Create cases before building, bind them to questions, and hold the expectations privately. A verifier with a fresh reader context executes the guide with the reader's identity, records actual result evidence and receipt, and calls `kb_verify`. The engine checks the contract and the reported results. Verifier names are attestations by the local operator. A separately authenticated reviewer or external policy gate is required when independent identity enforcement matters.

After verification, the operator approves the exact revision in the panel (or runs `kb_approve_release` interactively with the expected revision, candidate and destination). The workflow consumes the approval ID when calling `kb_publish`. `kb_read` without a candidate reads only the active release. For rollback, choose a still-valid previously published revision, obtain a fresh approval, call `kb_rollback`, and read back the active release. A superseded or inaccessible source requires rebuilding and re-verifying.

## Installed surface and data boundary

Local stdio, customer-operated source tools, the private ledger and a file export are implemented. Search, pagination, object-type access, edits, publication and deletion on remote connectors depend on the host installation and are checked at runtime. If the customer prohibits private local persistence, perform the authorized session-only discovery and explain that durable panel/resume needs a permitted store. Graphs, enterprise indexes and scheduled refresh are optional customer infrastructure.

Schema version 1 is the first store format. Stop on an unknown schema. For backup stop this server and other writers and copy the private store directory with owner-only permissions. To use a new customer boundary set a new KB_HOME before starting the server. Remove or retire a store only under the customer's retention policy.
