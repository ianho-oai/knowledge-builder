"""Target partial scans, portability, and durable handoffs with isolated state."""
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import execute
from scripts.demo import seed
from scripts.export_layer import export


class Maintenance(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.temp = Path(scratch.name)
        env = patch.dict(os.environ, {"KB_HOME": str(self.temp / "store")})
        env.start()
        self.addCleanup(env.stop)
        self.run = seed("travel")
        self.args = {"run": self.run["id"]}
        self.assertEqual((self.temp / "store" / "runs.sqlite3").stat().st_mode & 0o777, 0o600)
        self.source = {"id": "primary", "binding": "primary-read", "native_id": "sample-01",
                       "title": "Domestic travel policy", "locator": "example/domestic-travel.md",
                       "state": "current", "version": "sample-v1", "observed": "Fixture generation",
                       "audience": self.run["audience"]}

    def save(self, tool, **params):
        revision = execute("kb_get", self.args)["revision"]
        return execute(tool, {**self.args, "expected_revision": revision, **params})

    def scan(self, coverage, sources, **extra):
        return self.save("kb_refresh_apply", stream="wiki", binding="primary-read", scope="Example pages", coverage=coverage,
                         receipt="Synthetic scoped reader receipt", sources=sources, **extra)

    def test_withdrawal_hides_legacy_lookup_and_retains_independent_route(self):
        second = {**self.source, "id":"other", "title":"Office help", "native_id":"office-help", "locator":"example/office-help"}
        self.save("kb_sources",items=[second])
        self.save("kb_questions",items=[{"id":"help","question":"Where can I get help?","criterion":"Help page","required":True}])
        def finding(key,question):
            return {"id":key,"question":question,"statement":"Use the help page.","limits":"Office only.",
                    "sources":["other"],"owner":"Owner","state":"reviewed","freshness":"On use."}
        self.save("kb_findings",items=[finding("spare","travel"),finding("office","help")])
        plan={"id":"help-plan","question":"help","method":"pointer","instructions":"Open the office help page.",
              "reason":"Direct source.","owner":"Owner","audience":self.run["audience"]}
        self.save("kb_plans",items=[plan])
        self.save("kb_build")
        self.scan("partial",[{**self.source,"state":"revoked"}])
        self.save("kb_build")
        draft=execute("kb_handoff",self.args)
        self.assertEqual(draft["layer"]["remaining_required"],["travel"])
        self.assertEqual([t["id"] for t in draft["layer"]["topics"]],["help"])
        self.assertNotIn("domestic rail",draft["guide"].lower())
        self.assertIn("Partial coverage",draft["summary"])
        self.assertIn("Partial coverage",draft["report"])
        self.save("kb_plans",items=[{**plan,"question":"travel","id":"procedure","instructions":"Ask the help desk.","sources":["other"]}])
        self.save("kb_build")
        revised=execute("kb_handoff",self.args)
        self.assertEqual(revised["layer"]["remaining_required"],[])
        self.assertIn("Ask the help desk.",revised["guide"])
        self.assertNotIn("domestic rail",revised["guide"].lower())

    def test_partial_then_replay_and_withdraw(self):
        key = self.save("kb_build")["candidate"]
        self.scan("complete", [{**self.source, "observed": "Later"}], cursor="t1", checkpoint_type="watermark")
        self.assertEqual(execute("kb_get", self.args)["candidate"], key)
        snapshot = execute("kb_refresh_state", self.args)
        self.assertEqual(snapshot["streams"]["wiki"]["checkpoint_type"], "watermark")
        self.assertEqual(snapshot["sources"][0]["native_id"], "sample-01")
        self.assertEqual(snapshot["sources"][0]["binding"], "primary-read")
        same = self.scan("complete", [], previous="t1", cursor="t1")
        self.assertFalse(same["advanced"])
        self.assertEqual(same["coverage"], "complete")
        with self.assertRaisesRegex(ValueError, "cannot advance"):
            self.scan("partial", [], previous="t1", cursor="t2")
        changed = {**self.source, "version": "sample-v2"}
        partial = self.scan("partial", [changed], previous="t1")
        self.assertEqual(partial["affected_questions"], ["travel"])
        with self.assertRaisesRegex(ValueError, "superseded"):
            execute("kb_read", {**self.args, "candidate": key})
        self.assertEqual(execute("kb_refresh_state", self.args)["streams"]["wiki"]["cursor"], "t1")
        with self.assertRaisesRegex(ValueError, "cursor changed"):
            self.scan("complete", [], previous="stale", cursor="t2")
        replay = self.scan("complete", [changed], previous="t1", cursor="t2")
        self.assertEqual(replay["saved"], 0)
        self.scan("complete", [{**changed, "state": "revoked"}], previous="t2", cursor="t3")
        state = execute("kb_refresh_state", self.args)["streams"]["wiki"]
        self.assertEqual(state["cursor"], "t3")
        self.assertNotIn("receipt", state)
        self.assertEqual(execute("kb_refresh_state", self.args)["sources"], [])
        self.assertEqual(execute("kb_get", self.args)["source_map"]["items"], [])

    def test_portable_target_excludes_private_journal_and_relationship_notes(self):
        support = {**self.source, "id": "support", "native_id": "sample-02", "version": "v2"}
        self.save("kb_sources", items=[support])
        finding = execute("kb_get", self.args)["findings"][0]
        self.save("kb_findings", items=[{**finding, "sources": ["primary", "support"]}])
        self.save("kb_relationships", items=[{"id": "support-link", "question": "travel",
                  "from_source": "primary", "to_source": "support", "from_version": "sample-v1",
                  "to_version": "v2", "kind": "corroborates", "evidence": "PRIVATE RELATIONSHIP NOTE"}])
        key = self.save("kb_build")["candidate"]
        self.save("kb_checkpoint", kind="decision", summary="PRIVATE JOURNAL NOTE",
                  next="Recheck sources", owner="Example reviewer", tradeoffs="PRIVATE TRADEOFF")
        self.save("kb_checkpoint", kind="handoff", summary="Export ready",
                  next="Discuss hosting", owner="Example reviewer")
        self.assertEqual(execute("kb_get", self.args)["candidate"], key)
        state = execute("kb_journal", self.args)
        self.assertEqual(state["latest"]["summary"], "Export ready")
        self.assertEqual([x["kind"] for x in state["entries"]], ["decision", "handoff"])
        layer = execute("kb_data", {**self.args, "candidate": key})
        self.assertEqual(layer["relationships"][0]["to_source"], "support")
        self.assertNotIn("PRIVATE", json.dumps(layer))
        options = execute("kb_host_options", {**self.args, "candidate": key})
        self.assertEqual(options["suggested_start"], "local")
        self.assertIn("Keep this draft private", options["next"])
        self.assertEqual(options["observed_destination_writes"], [])
        out = export(self.args["run"], self.temp / "exports", key)
        self.assertEqual(json.loads((out / "knowledge.json").read_text()), layer)
        with sqlite3.connect(out / "knowledge.sqlite3") as db:
            self.assertIn("line manager", db.execute("SELECT text FROM findings").fetchone()[0])
        row = json.loads((out / "index-records.jsonl").read_text())
        self.assertIn("aliases", row)
        self.assertTrue(row["lookup"])
        self.assertEqual(layer["verification"], "unverified")
        self.assertEqual(len(json.loads((out / "manifest.json").read_text())["files"]), 4)
        with self.assertRaisesRegex(ValueError, "already exported"):
            export(self.args["run"], self.temp / "exports", key)
        with self.assertRaisesRegex(ValueError, "No active release"):
            execute("kb_data", self.args)
