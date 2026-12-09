# Knowledge Builder for Codex

Build a source-backed knowledge layer from tools your team already uses. Start from real questions, trace their sources, review the evidence, and export a versioned local layer. Use the saved connector checkpoints and journal to maintain it over time.

## Install

On macOS or Linux with Codex plugins and Python 3.9 or later:

```sh
codex plugin marketplace add ianho-oai/knowledge-builder --ref main
codex plugin add knowledge-builder@knowledge-tools
```

For a local checkout, run `codex plugin marketplace add .` from the repo root.

Open a fresh Codex task, select **Knowledge Builder**, and ask it to build a private draft from named sources. The compact panel shows progress and decisions. An offline walkthrough uses fictional sources through “Start the travel example and open its run panel.”

The plugin uses the connectors visible in the current Codex session. It keeps an owner-private authoring ledger on the local executor and can export Markdown, JSON, SQLite and JSONL. The output can stay local, or you can choose a verified destination and authorize delivery. No external hosting is needed for a local build.

[Plugin guide](plugins/knowledge-builder/README.md) · [Incremental maintenance and data export](plugins/knowledge-builder/docs/maintenance.md)

## Verify

```sh
cd plugins/knowledge-builder
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests
python3 scripts/package.py build --output ./knowledge-builder.zip
python3 scripts/package.py verify --archive ./knowledge-builder.zip
```

For the Codex install smoke check, set `KB_TEST_CODEX` to the full path of a compatible Codex CLI before running the test suite. The browser test uses Playwright and runs against a disposable private store.
