"""End-to-end tests with synthetic sources in disposable private directories."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from engine import execute
from scripts.demo import seed
from scripts.export_pack import export
from scripts.local_sources import search
from scripts import search_index


class Workflows(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name)
        self.env=patch.dict(os.environ,{"KB_HOME":str(self.base/"private")})
        self.env.start()
        self.addCleanup(self.env.stop)

    def create(self,scenario,goal="draft"):
        self.run_id=seed(scenario,goal)["id"]

    def get(self):
        return execute("kb_get",{"run":self.run_id})

    def save(self,op,**kwargs):
        return execute("kb_"+op,{"run":self.run_id,"expected_revision":self.get()["revision"],**kwargs})

    def answer(self,decision,answer,key):
        return self.save("respond",decision=decision,answer=answer,outcome="answered",request_id=key)

    def test_branch_replay_stale_and_correction(self):
        self.create("payments")
        self.assertEqual(len(self.get()["decisions"]),1)
        first=self.answer("definition","Configured and recently active","a1")
        self.assertEqual(len(self.get()["decisions"]),2)
        replay=execute("kb_respond",{"run":self.run_id,"expected_revision":1,"decision":"definition",
                        "answer":"Configured and recently active","outcome":"answered","request_id":"a1"})
        self.assertEqual(first,replay)
        with self.assertRaisesRegex(ValueError,"changed"):
            execute("kb_build",{"run":self.run_id,"expected_revision":1})
        self.answer("missing-logs","Wait for the usage report","a2")
        with self.assertRaisesRegex(ValueError,"No question"):
            self.save("build")
        self.answer("missing-logs","Draft with recent use marked unknown","a3")
        self.assertIn("Recent use is unknown",self.save("build")["markdown"])
        self.answer("definition","Configured integrations","a4")
        self.assertEqual(len(self.get()["decisions"]),1)
        self.assertIsNone(self.get()["candidate"])
        self.assertTrue(self.save("build")["candidate"])
        self.answer("definition","Configured and recently active","a5")
        self.assertIsNone(self.get()["decisions"][1]["response"])

    def test_progress_distinguishes_required_input_and_completed_drafts(self):
        self.create("payments")
        start = self.get()
        self.assertEqual(start["progress"]["actor"], "owner")
        self.assertEqual(start["progress"]["decision"], "definition")
        decision = start["decisions"][0]
        fields = {key: value for key, value in decision.items() if key not in ("response", "waiting")}
        self.save("decisions", items=[{**fields, "owner": start["owner"]}])
        self.assertEqual(self.get()["progress"]["label"], "Needs your input")
        self.answer("definition", "Configured integrations", "input")
        self.assertEqual(self.get()["progress"]["actor"], "codex")
        self.create("travel")
        self.save("questions", items=[{"id": "later", "question": "Where else will this be used?",
                  "criterion": "Optional placement.", "required": False}])
        self.save("decisions", items=[{"id": "optional", "question_id": "later", "owner": self.get()["owner"],
                  "prompt": "Should the draft go elsewhere?", "reason": "Placement can wait.",
                  "waiting_on": "Placement preference.", "choices": [{"label": "Local", "effect": "Leave it local."}]}])
        self.save("build")
        result = self.get()
        self.assertEqual(result["progress"], {"label": "Draft ready", "actor": None, "action": None, "decision": None})
        self.assertEqual(result["stage"], "Verify")
        self.assertTrue(result["decisions"][0]["waiting"])

    def test_native_file_search_coverage(self):
        root=self.base/"source"
        root.mkdir()
        (root/"a.md").write_text("Rail approval is with the line manager.")
        (root/"b.md").write_text("A second travel document")
        (root/"restricted-link.md").symlink_to(self.base/"outside.txt")
        (self.base/"outside.txt").write_text("PRIVATE FIXTURE")
        batch=search(root,"rail",budget=1)
        self.assertEqual(len(batch["hits"]),1)
        self.assertEqual(batch["next_cursor"],"a.md")
        self.assertEqual(search(root,"rail",batch["next_cursor"])["hits"],[])
        unchanged=search(root,"rail")["hits"][0]["version"]
        (root/"a.md").write_text("Rail approval now goes to finance.")
        self.assertNotEqual(search(root,"rail")["hits"][0]["version"],unchanged)

    def test_free_text_changes_reader_instructions(self):
        self.create("payments")
        self.answer("definition","Only configured production integrations","free1")
        self.assertEqual(self.get()["questions"][0]["status"],"design")
        plan=self.get()["plans"][0]
        self.save("plans",items=[{**plan,"instructions":"Check production settings only.","decisions":["definition"]}])
        self.assertIn("Check production settings only.",self.save("build")["markdown"])
        self.answer("definition","Also cover staging","free2")
        self.assertEqual(self.get()["questions"][0]["status"],"design")

    def test_full_text_index_binds_export(self):
        self.create("travel")
        key=self.save("build")["candidate"]
        path=export(self.run_id,self.base/"reader",key)/"pack.json"
        search_index.create(path)
        self.assertEqual(search_index.query(path,"rail approval")[0]["id"],"travel")
        self.assertEqual(search_index.query(path,"unrelatedword"),[])
        path.write_text(path.read_text()+" ")
        with self.assertRaisesRegex(ValueError,"changed"):
            search_index.query(path,"rail")

    def verify(self,key,fail=False):
        return self.save("verify",candidate=key,reviewer="Independent synthetic reader test",
            runtime="Isolated fixture process",receipt="test_workflow.py",
            results=[{"case":"answer-test","status":"fail" if fail else "pass",
                      "observation":"Matched the fixture’s expected policy and citation.","evidence":"Synthetic test assertion",
                      "baseline_correct":False,"cited_correct":not fail},
                     {"case":"access-test","status":"pass","observation":"Private material excluded in fixture.",
                      "evidence":"Standalone export content assertion"}])

    def release(self,key,op="publish"):
        auth=self.save("approve_release",candidate=key,destination="Private example store")
        return self.save(op,candidate=key,authorization=auth["id"])

    def test_zero_question_reader_verification_release_and_refresh(self):
        self.create("travel","release")
        self.assertEqual(self.get()["decisions"],[])
        self.save("capabilities",items=[{"id":"restricted","provider":"Mail","boundary":"HR inbox",
                  "object_type":"message","operation":"fetch","result":"available","observation":"Private fixture"}])
        self.save("sources",items=[{"id":"mail","binding":"restricted","native_id":"secret","title":"Restricted salary item",
                  "locator":"restricted/original","state":"current","observed":"fixture","version":"1","audience":"HR only"}])
        self.save("findings",items=[{"id":"sensitive","question":"travel","statement":"PRIVATE-FIXTURE-ONLY",
                  "limits":"Private","state":"reviewed","sources":["mail"],"owner":"HR","freshness":"Check live"}])
        key=self.save("build")["candidate"]
        self.assertEqual(key,self.save("build")["candidate"])
        folder=export(self.run_id,self.base/"fresh-reader",key)
        for p in folder.iterdir():
            self.assertNotIn("PRIVATE-FIXTURE-ONLY",p.read_text())
            self.assertNotIn("restricted/original",p.read_text())
            self.assertNotIn("access-test",p.read_text())
        # Reader process gets only the export and no authoring credentials or store handle.
        out=subprocess.check_output([sys.executable,"-I",str(ROOT/"scripts"/"reader.py"),
            str(folder/"pack.json"),"Who approves domestic rail travel?"],cwd=folder,env={},text=True)
        section=json.loads(out)["sections"][0]
        self.assertIn("line manager",section["findings"][0]["statement"])
        self.assertEqual(section["sources"]["primary"]["locator"],"example/domestic-travel.md")
        self.assertFalse(self.verify(key,fail=True)["passed"])
        self.assertFalse(self.get()["verification"]["passed"])
        with self.assertRaises(ValueError):
            self.save("approve_release",candidate=key,destination="Private example store")
        self.assertTrue(self.verify(key)["passed"])
        with self.assertRaises(ValueError):
            self.save("publish",candidate=key,authorization="just publish it")
        self.release(key)
        self.assertTrue(execute("kb_read",{"run":self.run_id})["published"])
        self.save("delivery",candidate=key,destination="Private example store",status="delivered",
                  native_revision="test revision",reader_check="Synthetic downstream receipt")
        self.save("sources",items=[{"id":"primary","binding":"primary-read","native_id":"sample-01",
            "title":"Domestic travel policy","locator":"example/domestic-travel.md","state":"deleted",
            "observed":"fixture refresh","version":"deleted","audience":"Example employees"}])
        with self.assertRaises(ValueError):
            execute("kb_read",{"run":self.run_id})
        with self.assertRaises(ValueError):
            execute("kb_read",{"run":self.run_id,"candidate":key})
        self.assertEqual(self.get()["deliveries"][0]["status"],"needs withdrawal check")

    def test_verified_rollback_and_partial_draft(self):
        self.create("travel","release")
        key=self.save("build")["candidate"];self.verify(key);self.release(key)
        self.save("questions",items=[{"id":"optional","question":"Where is the expense form?",
                                     "criterion":"A verified pointer","required":False}])
        self.save("findings",items=[{"id":"form","question":"optional","statement":"See the policy appendix.",
                         "limits":"Domestic travel only","state":"reviewed","sources":["primary"],
                         "owner":"Example operator","freshness":"Check current revision"}])
        self.save("plans",items=[{"id":"form-guide","question":"optional","method":"pointer","reason":"One authoritative page",
                     "instructions":"Read the appendix.","owner":"Example operator","audience":"Example employees"}])
        new=self.save("build")["candidate"]
        self.assertNotEqual(key,new)
        self.verify(new);self.release(new)
        self.release(key,"rollback")
        self.assertEqual(execute("kb_read",{"run":self.run_id})["candidate"],key)
        self.save("questions",items=[{"id":"new","question":"Who approves exceptions?",
            "criterion":"Owner confirmation","required":True}])
        partial=self.save("build")
        self.assertIn("Partial draft",partial["markdown"])
        with self.assertRaisesRegex(ValueError,"Required questions"):
            self.verify(partial["candidate"])


if __name__=="__main__":
    unittest.main()
