# Knowledge Builder

Build a source-backed knowledge base from the connectors a customer already uses. Start with a real question. The agent follows sources, asks for decisions when an answer changes the work, and turns the evidence into a versioned reader guide. A compact conversation panel shows progress, the next step and any decision that needs your input.

## Build a shared team knowledge hub

Ask “Build a private preview of a searchable onboarding hub for our team. Show where to contribute and how to refresh it.” Open the returned site to search, browse topics, follow original sources and find the owner. The same topic IDs carry forward on updates. The plugin can also generate the page set and update plan for a customer-owned Space or wiki. Live sharing uses the chosen destination’s permissions and requires reader readback. [Team hub workflow](docs/team-hubs.md)

## Install the local Codex plugin

Use a macOS or Linux desktop with Codex plugin support and Python 3.9 or newer on the executor PATH. The local MCP server uses Python's standard library and starts on demand. From the repository root, register the marketplace and install the plugin. If you have the ZIP, run these from the extracted `knowledge-tools` directory.

```sh
codex plugin marketplace add .
codex plugin add knowledge-builder@knowledge-tools
```

Reload plugins or start a fresh Codex conversation. Select **Knowledge Builder** in the plugin picker. In clients supporting conversation panels, open **Knowledge Builder** in the thread side panel. The workflow can also present the panel for a specific run. Manual open offers a run picker. In a text-only client ask “show my run status.”

## First use

To try the panel with fictional data, ask **“@knowledge-builder start the payments example and open its run panel.”** Choose “Configured and recently active” to see the follow-up, or “Configured integrations” to go directly to a draft. The travel example needs no clarification. The examples are created only on request.

> @knowledge-builder Use our engineering wiki and the payments repository to build a draft guide for service owners. Help them identify integrations still configured for v1. Show the sources, ask me about conflicting evidence, and stop at a reviewable draft.

A build produces reviewed raw data before hosting. The local export includes Markdown, normalized JSON, SQLite tables and JSONL records for indexing. Ask “show me the local data and compare where this could live.” Choose a destination and authorize any external writes separately. Ask “update this run since its last complete check” to resume from saved per-connector checkpoints. [Incremental maintenance and export](docs/maintenance.md)

For a simpler request try “map the approved leave policies in this wiki.” To resume, give the saved run ID. To update, ask “recheck the sources of this run and tell me which answers changed.” To publish, start a release-scoped run and select a destination and audience. A team draft produces a searchable private preview.

## What runs where

| Component | Runtime |
| --- | --- |
| Search, fetch, page, revisit originals | The agent calls the customer's authorized, session-visible connectors. Provider guidance covers repositories, wikis, files, mail and existing search engines. |
| Private authoring records | One SQLite store per local OS account and configured directory. Default `~/.local/share/knowledge-builder`. Set `KB_HOME` in the server environment to a dedicated private directory. Use a separate OS account or isolated executor for different trust boundaries. |
| Reader guide | Versioned local candidate or released guide, exportable to a chosen directory. The agent can deliver using the customer's native repo or wiki tools and save a separate reader-readback receipt. |
| Answering | The reader loads the approved guide in their own store and fetches live sources as themselves. The local panel is for the operator with access to the private authoring store. |
| Review and release | Independent verification uses real observed reader results supplied by the evaluator. Explicit operator approval binds the revision, audience and destination before local publication. |

Setup needs no API key, vector database or always-on job. For shared multi-user hosting, authenticate users at the service and enforce tenant, role and source ACLs for every operation. The bundled local server trusts its operating-system account. It is intended for private stdio execution. A customer running unattended refresh must supply its own scheduler, identity and store access.

See [operator guide](docs/operations.md) for pack generation, verification, delivery, withdrawal and supported capabilities. All data in the offline smoke tests is synthetic.
