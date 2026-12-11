# Knowledge Builder for Codex

Knowledge Builder helps a team decide what knowledge to keep in its existing tools, what to curate, and what to index. It starts with real questions, checks the connected sources, and produces a private handoff before anything is hosted.

## Install

On macOS or Linux with Codex plugins and Python 3.9 or later:

```sh
codex plugin marketplace add ianho-oai/knowledge-builder --ref main
codex plugin add knowledge-builder@knowledge-tools
```

For a local checkout, run `codex plugin marketplace add .` from the repo root.

Open a fresh Codex chat, select **Knowledge Builder**, and try: “Find how new teammates locate our onboarding guides. Show me what you checked, which sources to trust, and where we should maintain the result.”

## What you get

- **A five-minute summary** with the main findings, a rough architecture diagram, and decisions for the team.
- **A discovery report and deployment guide** explaining connector coverage, evidence gaps, and the trade-offs between viable destinations.
- **A portable raw bundle** with a cited reader guide, JSON, SQLite, JSONL search records, and checksums. Keep it local or ask the plugin to stage a wiki document, database, or search index. Hosting or writing to a team destination is a separate decision.

[Plugin guide](plugins/knowledge-builder/README.md) · [Incremental maintenance and data export](plugins/knowledge-builder/docs/maintenance.md)

## Verify

```sh
cd plugins/knowledge-builder
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests
python3 scripts/package.py build --output ./knowledge-builder.zip
python3 scripts/package.py verify --archive ./knowledge-builder.zip
```

For the Codex install smoke check, set `KB_TEST_CODEX` to the full path of a compatible Codex CLI before running the test suite.
