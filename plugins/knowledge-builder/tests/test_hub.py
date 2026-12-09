import copy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import execute
from hub import sync_plan
from scripts.demo import seed
from scripts.team_hub import write_site


class TeamHub(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = patch.dict(os.environ, {"KB_HOME": str(self.root / "store")})
        env.start()
        self.addCleanup(env.stop)
        self.run = seed("travel")["id"]
        self.key = self.save("build")["candidate"]
        self.hub = execute("kb_hub", {"run": self.run, "candidate": self.key})["hub"]

    def save(self, op, **fields):
        rev = execute("kb_get", {"run": self.run})["revision"]
        return execute("kb_" + op, {"run": self.run, "expected_revision": rev, **fields})

    def test_refresh_stable_link_withdraw_and_conflicting_edit(self):
        dest = self.root / "site"
        page = write_site(dest, self.hub)
        self.assertEqual(write_site(dest, self.hub), page)
        old_id = self.hub["topics"][0]["id"]
        question = execute("kb_get", {"run": self.run})["questions"][0]
        self.save("questions", items=[{k: question[k] for k in ("id","question","criterion","required")} |
                                     {"topic": "Rail approvals", "aliases": ["railpass"]}])
        key = self.save("build")["candidate"]
        revised = execute("kb_hub", {"run": self.run, "candidate": key})["hub"]
        self.assertEqual(revised["topics"][0]["id"], old_id)
        with self.assertRaisesRegex(ValueError, "revision changed"):
            write_site(dest, revised)
        write_site(dest, revised, self.key)
        html = page.read_text()
        self.assertIn("railpass", html)
        self.assertNotIn("expected_revision", html)
        page.write_text(html + "human edit")
        with self.assertRaisesRegex(ValueError, "edited"):
            write_site(dest, revised, key)
        page.write_text(html)
        write_site(dest, revised, key, withdraw=True)
        self.assertNotIn("railpass", page.read_text())
        with self.assertRaises(ValueError):
            execute("kb_hub", {"run": self.run})

    def test_source_revocation_blocks_search_and_page_projection(self):
        self.save("capabilities", items=[{"id":"primary-read","provider":"wiki","boundary":"Synthetic workspace",
            "object_type":"page","operation":"fetch","result":"denied","observation":"Lost access"}])
        with self.assertRaises(ValueError):
            execute("kb_hub", {"run":self.run, "candidate":self.key})

    def test_native_sync_handles_duplicates_drift_and_managed_removal(self):
        payload = execute("kb_hub", {"run":self.run,"candidate":self.key})
        rows = [{"key":p["key"], "native_id":"page-"+str(i), "native_revision":"r1",
                 "fingerprint":p["fingerprint"]} for i,p in enumerate(payload["pages"])]
        receipt = {"hub_id":self.run,"destination":"team-space","audience":self.hub["audience"],"pages":rows}
        reads = [{"native_id":row["native_id"],"native_revision":"r1","state":"readable"} for row in rows]
        def plan(hub, obs):
            return {x["key"]:x["action"] for x in sync_plan(hub,"team-space",receipt,obs)}
        self.assertEqual(set(plan(self.hub,reads).values()), {"keep"})
        new = copy.deepcopy(self.hub)
        new["topics"][0]["findings"][0]["statement"] = "New guidance"
        topic = new["topics"][0]["id"]
        self.assertEqual(plan(new,reads)[topic],"update")
        self.assertEqual(plan(new,[])[topic],"review")
        self.assertEqual(plan(new,[dict(r,native_revision="r2") for r in reads])[topic],"review")
        new["topics"] = []
        self.assertEqual(plan(new,reads)[topic],"withdraw")
        with self.assertRaises(ValueError):
            sync_plan(new,"other-space",receipt,reads)
