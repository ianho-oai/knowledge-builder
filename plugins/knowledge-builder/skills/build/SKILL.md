---
name: build
description: "Generate a customer-specific, versioned reader pack from eligible questions."
---

# Build a representative section

Read kb_get. Check the approved audience and destination, readiness, unresolved work and source revisions. Call kb_build with the latest revision. The result contains a candidate hash, readable Markdown and a diff. Inspect assumptions, exceptions and citations, then read the candidate back using kb_read. Expand only after one useful question works end to end.

Use the local pack exporter for customer-owned files where explicitly authorized. Native stores can receive the same reader guide via their authorized create/revise actions. Keep private source evidence, decisions and answer keys in the private workspace. Report open required questions as partial, and stop for a draft-only request.

[Tool contracts and record conventions](../knowledge/references/operations.md)

## Write the handoff

Read the report and portable layer from kb_handoff. Write a private UTF-8 JSON object for `--brief` using these keys. Use ordinary words, one thought per bullet and only facts traceable to this run. Keep the whole summary under 400 words where possible.

| Key | What to write |
| --- | --- |
| `focus` | One sentence naming the reader and the questions this covers. |
| `discovery` | One to three short bullets naming the connectors checked, what worked or failed, and what that means for the reader. |
| `findings` | One to three short bullets answering the questions. Lead with the most useful answer. |
| `decided` | Zero to two short bullets for choices actually made. Use an empty list if none. |
| `recommendation` | One sentence naming the specific destination or next discovery step and why it fits. |
| `destination` | Optional short diagram label (up to 72 characters). Name the recommended page, repo, index or database; for split placement, name both routes. |
| `adoption` | One to three short bullets for choices the team still owns. Say who needs to choose or check what before implementation. Clearly mark proposals. |
| `limits` | One or two consequential gaps or verification limits. |

Put scope and freshness limits beside claims that readers may act on. Cite a primary source beside time-sensitive guidance. Reserve decisions already made for choices that change what the team should do. In the report diagram, check that cited sources, local files and the proposed destination match the evidence.

Use strings for destination, focus and recommendation and arrays of strings for the other fields. Each item can have at most 35 words. Distinguish opening a source, testing a lookup, and an independent reader confirming an answer. Keep sensitive operator evidence out of reusable reader files.

For a local pilot with a staging test, export the candidate raw records first with scripts/export_layer.py. Run implement.py on that directory, record the actual lookup and limits, then emit one final handoff. With a native snapshot on another executor, use a separate private scratch folder for staging. Keep scratch exports outside the handoff directory.

For a full discovery, prepare DEPLOYMENT.json using [hosting](../hosting/SKILL.md). Keep the summary to the recommendation, the strongest evidence and the decision the owner must make.

Run `python3 scripts/export_handoff.py RUN_ID PRIVATE_OUTPUT --brief BRIEF.json --deployment DEPLOYMENT.json` against the same store. When the native tool accepts deployment, pass the same object to kb_handoff to carry it in the snapshot. For a native store on another executor, add `--snapshot FILE` with the private structured kb_handoff result. Open summary.md and verify its claims against discovery-report.md, then exercise a representative lookup in raw/. Open every local link in the summary or verify its target exists. For incomplete discovery explain what is missing and what would unblock it. Use the implement skill only after the customer opts in.

Follow [Updates in Codex](../knowledge/references/updates.md) for the final reply.
