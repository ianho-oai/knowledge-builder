# Record and tool guide

Use the exposed MCP tools or `python3 server.py describe --schema TOOL_NAME` from the plugin directory. Omit `--schema` for all tools. If a running session still exposes older tools after installation, start a fresh task or use the exact installed CLI with the correct private KB_HOME. Never infer an external tool's parameters from its display name. All writes to an existing run take `run` and `expected_revision`. The receipt returns the next revision. Use stable IDs for questions, primary records, open leads and cases. A failed batch is rolled back. Direct requests stop at their requested result.

1. `kb_create` binds title, tenant, audience, owner, scope, destination, goal and questions. Read `kb_get`. Never invent tenant or audience membership. The local process can access all runs in its OS account's store.
2. `kb_capabilities` records each tested provider operation. `kb_sources` identifies objects by binding and native ID. Reuse stable IDs on refresh. Set a source's state to revoked, deleted, changed or unknown when that is what the evidence shows. A positive current fetch/read binding is required for building.
3. `kb_leads` preserves outstanding work, priorities, cursors and exclusions. `kb_questions` adds or revises acceptance criteria; explain revisions to consequential criteria. A map-only run may finish with documented coverage gaps.
4. `kb_findings` captures evidence-backed statements, ownership, audience dependencies and limits. `kb_plans` captures a reader-ready lookup method per question. `kb_decisions` opens a clarification or ruling. Use its `sources` field when revealing the question depends on a document. Keep each label meaningful to a new reader. See [decisions](decisions.md).
5. `kb_cases` stores held-out evaluation criteria. `kb_build` produces a candidate, readable guide and diff. `kb_read` selects a candidate or current release. `kb_verify` binds per-case results and original receipts to the candidate. Run the actual reader task before recording results.
6. `kb_approve_release` is a local operator CLI action. `kb_publish` consumes the scoped approval ID. `kb_delivery` records a readback-verified external delivery. `kb_withdraw` deactivates a local release. `kb_rollback` restores a still-valid prior revision upon fresh approval. `kb_history` provides chronological verification and release receipts.

For native source and destination procedures read [adapters](adapters.md). For current runtime limitations and standalone commands see [operator guide](../../../docs/operations.md).

Save a baseline with `kb_baselines` using the literal question or query, observed outcome, and original receipt. Include seconds, cost and source IDs when observed. Use `kb_diff` to compare two accessible candidate revisions. Withdrawn or stale content cannot be retrieved from a historical diff.

## Maintenance tools

- `kb_relationships` stores consequential links with both stable source IDs and versions.
- `kb_refresh_state` returns scoped checkpoints and the original identities and bindings that are still eligible for recheck. `kb_refresh_apply` advances the committed cursor only for a complete scan and applies confirmed source changes atomically.
- `kb_self_test` attaches a local lookup and artifact receipt to the candidate. Independent evaluation uses kb_verify.
- `kb_checkpoint` records a major decision, change, blocker or handoff. `kb_journal` returns the latest checkpoint, prior operator entries and refresh state.
- `kb_data` reads the portable candidate rows. `kb_host_options` sizes possible placement from the layer and known destination capabilities. Use the hosting skill for decisions and authorization.
