# Knowledge Builder

Discover how a customer’s connected sources answer real questions. The plugin uses the reader’s existing connectors, records evidence in a private local ledger and delivers a portable handoff. Decisions and progress updates happen in chat.

## Install and run

Extract the release ZIP. Run `codex plugin marketplace add ./knowledge-tools` and `codex plugin add knowledge-builder@knowledge-tools`, then open a fresh Codex chat and select Knowledge Builder. Python 3.9+ and a local executor are required.

> Discover how a new teammate finds our onboarding material and reusable demos. Give me the discovery report, raw files and your recommendation for where the team should maintain them.

## What the customer receives

1. **summary.md** is the five-minute read. It explains what was found, what is still open, where the knowledge should live and which choices the team owns. It links to each reusable file by purpose. Both reports include an offline diagram of the cited sources, private processing, raw files and proposed destination.
2. **discovery-report.md** captures the scope, connector checks, search results, decisions, findings, limitations, verification and recommended destination.
3. **deployment.md** compares the available destinations, explains the structure, and gives the owner a staged adoption and verification procedure.
4. **raw/** contains a cited reader guide, normalized JSON, relational SQLite, JSONL search records and a checksum manifest. It can be transferred independently to an authorized audience. The operator report can have a narrower audience.

The default endpoint is a local draft. A subsequent request such as “Use that bundle to build a local search index” invokes the implement skill. It can prepare a wiki document, queryable database or full-text search index from the raw files alone. Live Confluence, repository or hosted delivery uses the customer’s approved destination and identity. An optional reader site is available on request.

## Operating details

Run `python3 scripts/export_handoff.py RUN_ID PRIVATE_OUTPUT` for a consistent export. Keep the local ledger in an owner-only directory. The default is ~/.local/share/knowledge-builder. Set KB_HOME to use an isolated store. See [operations](docs/operations.md), [connector refresh](docs/maintenance.md), and [implementation](skills/implement/SKILL.md).
