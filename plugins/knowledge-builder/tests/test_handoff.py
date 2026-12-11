import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from architecture import figure, insert_figure
from brief import render
from engine import execute
from scripts.demo import seed
from scripts.export_handoff import export, save
from scripts.implement import implement, source_guide
from scripts.query_stage import lookup


class Handoff(unittest.TestCase):
    def test_staged_lookup_flags_missing_sources_without_hiding_intact_hits(self):
        with tempfile.TemporaryDirectory() as tmp:
            index = Path(tmp) / "search.sqlite3"
            with sqlite3.connect(index) as db:
                db.execute("CREATE VIRTUAL TABLE search USING fts5(id UNINDEXED, topic, text, "
                           "aliases, lookup_steps, source_ids UNINDEXED)")
                db.executemany("INSERT INTO search VALUES(?,?,?,?,?,?)", [
                    ("intake", "supplier", "Open the supplier onboarding form.",
                     "", "", '["intake-guide"]'),
                    ("exceptions", "supplier", "Read the supplier onboarding exceptions.",
                     "", "", '["intake-guide", "faq"]'),
                ])
                db.execute("CREATE TABLE sources (id TEXT PRIMARY KEY)")
                db.executemany("INSERT INTO sources VALUES (?)", [("intake-guide",), ("faq",)])
            before = lookup(index, "supplier onboarding")
            self.assertEqual({row["finding_id"] for row in before}, {"intake", "exceptions"})
            self.assertTrue(all("missing_source_ids" not in row for row in before))
            with sqlite3.connect(index) as db:
                db.execute("DELETE FROM sources WHERE id=?", ("faq",))
            expected = [dict(row, missing_source_ids=["faq"]) if row["finding_id"] == "exceptions"
                        else row for row in before]
            self.assertEqual(lookup(index, "supplier onboarding"), expected)

    def test_staged_lookup_requires_corroborating_terms_for_natural_questions(self):
        with tempfile.TemporaryDirectory() as tmp:
            index = Path(tmp) / "search.sqlite3"
            with sqlite3.connect(index) as db:
                # Legacy stage without finding_details; results must still carry source IDs.
                db.execute("CREATE VIRTUAL TABLE search USING fts5(id UNINDEXED, topic, text, "
                           "aliases, lookup_steps, source_ids UNINDEXED)")
                db.executemany("INSERT INTO search VALUES(?,?,?,?,?,?)", [
                    ("fit", "metric-input", "Compare row grain before substituting a table.",
                     "canonical SQL", "", '["quality"]'),
                    ("catalog", "table-catalog", "Find a table in the catalog.",
                     "", "", '["catalog"]'),
                ])
            self.assertEqual(lookup(index, "Where can I find the cafeteria table reservation policy?"), [])
            rows = lookup(index, "Can I substitute a daily aggregate for the canonical metric input if the grain differs?")
            self.assertEqual([(row["finding_id"], row["source_ids"]) for row in rows],
                             [("fit", ["quality"])])
            self.assertEqual({row["finding_id"] for row in lookup(index, "Table, table?")}, {"fit", "catalog"})
            self.assertEqual(lookup(index, "Cafeteria, cafeteria table?"), [])

    def test_reader_bundle_works_without_the_authoring_store(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, KB_HOME=tmp):
            root = Path(tmp)
            rid = seed("travel")["id"]
            view = execute("kb_get",{"run":rid})
            execute("kb_build",{"run":rid,"expected_revision":view["revision"]})
            out = export(rid,root/"exports")
            self.assertEqual(export(rid,root/"exports"),out)
            result = execute("kb_handoff",{"run":rid})
            self.assertIn("## Connectors",result["report"])
            self.assertIn("existing wiki",result["report"])
            with patch.dict(os.environ,KB_HOME=str(root/"unavailable")):
                self.assertEqual(save(result,root/"native-export").name,out.name)
                raw = out/"raw"
                page = implement(raw,"wiki",root/"wiki")
                self.assertIn("line manager",page.read_text())
                pointers = implement(raw,"source",root/"pointers").read_text()
                self.assertIn("Domestic travel policy",pointers)
                self.assertIn("example/domestic-travel.md",pointers)
                self.assertIn(
                    "- Domestic travel policy — example/domestic-travel.md "
                    "(Recorded version: sample-v1; Recorded observation: Fixture generation)",
                    pointers,
                )
                self.assertIn(
                    "- `finding`: International travel and exceptions require a separate policy lookup.",
                    pointers,
                )
                dbpath = implement(raw,"database",root/"database")
                with sqlite3.connect(dbpath) as db:
                    self.assertEqual(db.execute("select count(*) from findings").fetchone(),(1,))
                search = implement(raw,"search",root/"search")
                row = lookup(search,"Who approves a domestic rail booking?")[0]
                self.assertIn("manager",row["statement"])
                self.assertIn("International",row["limits"])
                self.assertEqual(row["source_ids"],["primary"])
                self.assertEqual(lookup(search,"the"),[])
                with sqlite3.connect(search) as db:
                    ids = db.execute("select source_ids from search where search match 'rail'").fetchone()[0]
                    self.assertEqual(db.execute("select count(*) from sources where id=?",(json.loads(ids)[0],)).fetchone(),(1,))
                (raw/"guide.md").write_text("tampered")
                with self.assertRaisesRegex(ValueError,"Checksum"):
                    implement(raw,"wiki",root/"tampered")
                self.assertFalse((root/"unavailable").exists())

    def test_source_preview_keeps_scope_local_and_handles_missing_metadata(self):
        layer = {
            "topics": [{"id": "catalog", "title": "Catalog", "lookup": ["Check the live catalog."]},
                       {"id": "onboarding", "title": "Onboarding", "lookup": ["Use the new guide."]}],
            "sources": [
                {"id": "canvas", "title": "Canvas", "locator": "https://example.com/canvas",
                 "version": "provider did not expose edit revision"},
                {"id": "legacy", "title": "Guide", "locator": "https://example.com/guide"},
            ],
            "findings": [
                {"id": "catalog-route", "topic": "catalog", "source_ids": ["canvas", "legacy"],
                 "limits": "The Canvas is deprecated for onboarding, not for catalog lookup."},
                {"id": "legacy-finding", "topic": "catalog", "source_ids": ["canvas"]},
                {"id": "new-route", "topic": "onboarding", "source_ids": ["legacy"]},
            ],
        }
        catalog, onboarding = source_guide(layer).split("## Onboarding")
        self.assertIn("Check the live catalog.", catalog)
        self.assertIn("- `catalog-route`: The Canvas is deprecated for onboarding, not for catalog lookup.", catalog)
        self.assertIn("https://example.com/canvas (Recorded version: provider did not expose edit revision)", catalog)
        self.assertEqual(catalog.count("https://example.com/canvas"), 1)
        self.assertNotIn("Recorded observation:", catalog)
        self.assertNotIn("deprecated", onboarding)
        self.assertNotIn("Recorded version:", onboarding)
        self.assertIn("- Guide — https://example.com/guide", onboarding)

    def test_editorial_summary_links_and_snapshot_compatibility(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, KB_HOME=tmp):
            root = Path(tmp)
            rid = seed("travel")["id"]
            result = execute("kb_handoff", {"run": rid})
            brief = dict(focus="Find rail guidance.", discovery=["Checked the travel wiki."],
                         findings=["The wiki lists an approval route."], decided=[],
                         limits=["Access was checked for one reader."], recommendation="Keep the wiki.",
                         adoption=["Choose a wiki owner."])
            old = dict(result)
            del old["summary"]
            out = save(old, root / "legacy", brief)
            short = (out / "summary.md").read_text()
            self.assertIn("Find rail guidance.", short)
            for name in ("summary.md", "discovery-report.md"):
                page = (out / name).read_text()
                self.assertEqual(page.count("](architecture.svg)"), 1)
            self.assertEqual(ET.parse(out / "architecture.svg").getroot().tag, "{http://www.w3.org/2000/svg}svg")
            self.assertNotIn("Decisions already made", short)
            for name in ("discovery-report.md", "raw/knowledge.sqlite3", "raw/guide.md",
                         "raw/knowledge.json", "raw/index-records.jsonl", "raw/manifest.json"):
                self.assertIn("(" + name + ")", short)
                self.assertTrue((out / name).is_file())
            self.assertTrue((save(old, root / "fallback") / "summary.md").is_file())
            with self.assertRaisesRegex(ValueError, "35 words"):
                save(result, root / "invalid", {**brief, "focus": "word " * 36})
            with self.assertRaisesRegex(ValueError, "Existing handoff differs"):
                save(old, root / "legacy", {**brief, "focus": "Another focus."})

    def test_repeat_export_refuses_unlisted_handoff_entries(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, KB_HOME=tmp):
            rid = seed("travel")["id"]
            snapshot = execute("kb_handoff", {"run": rid})
            root = Path(tmp) / "exports"
            out = save(snapshot, root)
            shipped = {path: path.read_bytes() for path in out.rglob("*") if path.is_file()}
            for name in ("guide-previous.md", "raw/guide-previous.md", "raw/drafts/old.md"):
                with self.subTest(name=name):
                    stale = out / name
                    stale.parent.mkdir(exist_ok=True)
                    stale.write_text("Superseded reader guidance.")
                    unexpected = "raw/drafts" if name.startswith("raw/drafts/") else name
                    try:
                        with self.assertRaisesRegex(ValueError, "Existing handoff differs") as error:
                            save(snapshot, root)
                        self.assertIn(repr(unexpected), str(error.exception))
                        self.assertEqual(stale.read_text(), "Superseded reader guidance.")
                        self.assertEqual({path: path.read_bytes() for path in shipped}, shipped)
                    finally:
                        stale.unlink()
                        if stale.parent.name == "drafts":
                            stale.parent.rmdir()
            self.assertEqual(save(snapshot, root), out)

    def test_optional_lead_and_operator_receipt_do_not_mark_a_draft_verified(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, KB_HOME=tmp):
            rid = seed("travel")["id"]
            view = execute("kb_get", {"run":rid})
            lead = {"id":"future", "question":view["questions"][0]["id"], "location":"Wiki",
                    "reason":"Check future changes.", "priority":1, "state":"blocked", "blocking":False}
            receipt = execute("kb_leads", {"run":rid,"expected_revision":view["revision"],"items":[lead]})
            built = execute("kb_build", {"run":rid,"expected_revision":receipt["revision"]})
            execute("kb_self_test",{"run":rid,"expected_revision":built["revision"],"candidate":built["candidate"],
                    "test_id":"rail","query":"Who approves the fare?","outcome":"pass",
                    "observation":"The local guide found the owner.","artifact":"checks/rail.txt"})
            result = execute("kb_handoff",{"run":rid})
            self.assertIn("checks/rail.txt",result["report"])
            self.assertNotIn("checks/rail.txt",result["guide"])
            self.assertEqual(result["layer"]["verification"],"unverified")

    def test_diagram_uses_actual_sources_and_separates_proposed_destination(self):
        layer = {"topics": ["ready"], "sources": [{"locator": "https://wiki.example/policy"}]}
        svg, caption = figure(layer, "Confluence / R&D")
        text = " ".join(ET.fromstring(svg).itertext())
        for term in ("wiki.example", "If the team approves", "Confluence / R&D"):
            self.assertIn(term, text)
        page = insert_figure("# Report\n\n## Connectors and coverage\n", caption)
        self.assertEqual(page, insert_figure(page, caption))
        svg, caption = figure({"topics": [], "sources": []}, "Unused index")
        self.assertNotIn("Unused index", svg + caption)
        self.assertIn("empty reader bundle", caption)

    def test_deployment_round_trip_and_legacy_export(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, KB_HOME=tmp):
            root = Path(tmp)
            rid = seed("travel")["id"]
            view = execute("kb_get", {"run":rid})
            execute("kb_build", {"run":rid, "expected_revision":view["revision"]})
            option = {"name":"Travel wiki", "kind":"wiki", "fit":"One known policy.", "tradeoff":"Owner reviews changes.", "requires":"Name a maintainer, confirm edit rights, and test access as a traveler."}
            fallback = {**option, "name":"Original policy", "kind":"source",
                        "requires":"Use only if travelers can open the original."}
            plan = {"environment":[{"surface":"Wiki", "status":"observed","evidence":"Read the rail policy."}],
                    "structure":["Keep the approval route beside the policy."], "options":[option, fallback],
                    "steps":["Check a rail question in the local guide."], "checks":["Private lookup only."],
                    "skills":["hosting"], "tools":["kb_read"], "artifacts":["guide.md"]}
            snapshot = execute("kb_handoff", {"run":rid, "deployment":plan})
            path = save(snapshot,root/"exports")
            self.assertEqual((path/"deployment.md").read_text(), snapshot["deployment_notes"])
            self.assertIn("Travel wiki", (path/"architecture.svg").read_text())
            self.assertIn("](deployment.md)", (path/"summary.md").read_text())
            gate = "- **Before adoption** — " + option["requires"]
            for summary in (snapshot["summary"], (path/"summary.md").read_text()):
                recommendation = summary.split("## Recommendation\n", 1)[1].split("\n## ", 1)[0]
                self.assertIn("**Travel wiki** — One known policy.\n\n" + gate, recommendation)
                self.assertEqual(summary.count(gate), 1)
                self.assertIn("Other options: Original policy.", recommendation)
                self.assertNotIn(fallback["requires"], recommendation)
            self.assertIn(fallback["requires"], (path/"deployment.md").read_text())
            self.assertNotIn(option["requires"], (path/"raw/guide.md").read_text())
            self.assertNotIn("Private lookup only.", (path/"raw/knowledge.json").read_text())
            with self.assertRaisesRegex(ValueError,"distinct"):
                save(snapshot,root/"invalid",deployment={**plan,"options":[option, option]})
            self.assertFalse((root/"invalid").exists())
            old = {k:v for k,v in snapshot.items() if k not in ("deployment","coverage","deployment_notes")}
            self.assertIn("no comparison", (save(old,root/"old")/"deployment.md").read_text())

    def test_deployment_preview_runs_as_printed_outside_handoff(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, KB_HOME=tmp):
            root = Path(tmp)
            rid = seed("travel")["id"]
            view = execute("kb_get", {"run":rid})
            execute("kb_build", {"run":rid, "expected_revision":view["revision"]})
            recorded_step = "Stage search with evidence/check-staged.py."
            approval = "Get the policy owner's approval before editing."
            plan = {"environment":[{"surface":"Wiki", "status":"observed","evidence":"Read the rail policy."}],
                    "structure":["Keep guidance near the policy."],
                    "steps":[recorded_step, approval], "checks":["Private lookup only."],
                    "skills":[], "tools":[], "artifacts":[]}
            reader = root / "fresh reader"
            reader.mkdir(mode=0o700)
            for kind, name in (("wiki", "page.md"), ("source", "pointers.md")):
                with self.subTest(kind=kind):
                    option = {"name":"Travel policy", "kind":kind, "fit":"One known policy.",
                              "tradeoff":"Owner reviews changes.", "requires":approval}
                    snapshot = execute("kb_handoff", {"run":rid, "deployment":{**plan, "options":[option]}})
                    snapshot["summary"] += (
                        "\n[Operator receipt](../../test-evidence.md) · "
                        "[Reader guide](./raw/guide.md) · [Original](https://example.org/policy)\n"
                    )
                    plan_with_evidence = {**snapshot["deployment"],
                                          "checks": [
                                              "See [receipt](<evidence/reader checks.json>).",
                                              "SQLite integrity_check returned ok. See ../../test-evidence.md.",
                                              "See test-evidence.md next to the handoff directory.",
                                              "See ./raw/guide.md. See https://example.org/guide.md. Literal: `See test-evidence.md`.",
                                          ],
                                          "artifacts": ["raw/guide.md", "../../test-evidence.md"]}
                    exported = save(snapshot, root / f"{kind} export", deployment=plan_with_evidence)
                    handoff = reader / f"{kind} handoff"
                    shutil.copytree(exported, handoff)
                    notes = (handoff / "deployment.md").read_text()
                    before, block = notes.split("```sh\n", 1)
                    command, after = block.split("```", 1)
                    pilot = reader / f"{kind} pilot"
                    env = {**os.environ, "KB_PLUGIN":str(Path(__file__).resolve().parents[1]),
                           "KB_HANDOFF":str(handoff), "KB_PILOT":str(pilot),
                           "KB_HOME":str(reader / "no ledger")}
                    run = subprocess.run(["/bin/sh", "-ec", command], cwd=reader, env=env,
                                         capture_output=True, text=True)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    output = pilot / name
                    self.assertEqual(Path(run.stdout.strip()), output)
                    self.assertEqual(output.stat().st_mode & 0o777, 0o600)
                    self.assertEqual(pilot.stat().st_mode & 0o777, 0o700)
                    self.assertFalse((handoff / "private-pilot").exists())
                    self.assertFalse((reader / "no ledger").exists())
                    expected = (handoff / "raw/guide.md" if kind == "wiki" else
                                implement(handoff / "raw", kind, reader / "reference"))
                    self.assertEqual(output.read_bytes(), expected.read_bytes())
                    self.assertNotIn(recorded_step, before)
                    self.assertNotIn("FTS5", before)
                    preview, recorded = after.split("## Recorded operator plan", 1)
                    self.assertIn(name, preview)
                    scope = ("the full reader guide" if kind == "wiki" else
                             "the source lookup guide for all exported topics")
                    self.assertIn(scope, preview)
                    self.assertIn("not a paste-ready edit to an existing page", preview)
                    self.assertIn("confirm the exact links and wording", preview)
                    self.assertIn(recorded_step, recorded)
                    self.assertIn(approval, recorded)
                    self.assertIn("operator-only and not included", recorded)
                    self.assertIn("receipt (`evidence/reader checks.json`; operator-only, not included in this handoff)", recorded)
                    self.assertIn("SQLite integrity_check returned ok. See `../../test-evidence.md` (operator-only, not included in this handoff).", recorded)
                    self.assertIn("See `test-evidence.md` (operator-only, not included in this handoff) next to the handoff directory.", recorded)
                    self.assertIn("See ./raw/guide.md. See https://example.org/guide.md. Literal: `See test-evidence.md`.", recorded)
                    self.assertIn("](discovery-report.md#run-evidence)", notes)
                    summary = (handoff / "summary.md").read_text()
                    self.assertIn("Operator receipt (`../../test-evidence.md`; operator-only, not included in this handoff)", summary)
                    self.assertNotIn("](../../test-evidence.md)", summary)
                    self.assertIn("[Reader guide](./raw/guide.md)", summary)
                    self.assertIn("[Original](https://example.org/policy)", summary)
                    report = (handoff / "discovery-report.md").read_text()
                    self.assertIn("operator-only and not included", report)
                    self.assertIn("raw/guide.md, ../../test-evidence.md", report)

    def test_discovery_without_a_candidate_reports_gaps(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,KB_HOME=tmp):
            run=seed("payments")
            result=execute("kb_handoff",{"run":run["id"]})
            self.assertEqual(result["layer"]["topics"],[])
            self.assertIn("Continue discovery",result["report"])
            self.assertIn("Awaiting a decision",result["report"])
