"""Independent distribution and MCP transport checks. Uses only disposable state."""

import json
import os
from pathlib import Path
import re
import selectors
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
STAGES = {
    "knowledge", "workflow", "initialize", "preflight", "discover", "catalog",
    "design", "build", "verify", "publish", "answer", "refresh", "status", "changelog", "hosting",
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class ReleaseContract(unittest.TestCase):
    def test_loss_of_source_access_blocks_rebuilding_an_old_claim(self):
        # A changed connector permission can make the same unchanged text unsafe to distribute.
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"KB_HOME": temp}):
            sys.path.insert(0, str(ROOT))
            try:
                from engine import execute
            finally:
                sys.path.remove(str(ROOT))
            question = {"id": "q1", "question": "Where is the policy?", "criterion": "A current source",
                        "required": True}
            run = execute("kb_create", {"title": "Example", "tenant": "test", "owner": "reviewer",
                          "audience": "team", "scope": "Approved wiki", "destination": "local",
                          "goal": "release", "questions": [question]})
            def put(tool, **values):
                result = execute(tool, {"run": run["id"], "expected_revision": run["revision"], **values})
                run["revision"] = result["revision"]
                return result
            access = {"id": "wiki-get", "provider": "wiki", "boundary": "example team",
                      "object_type": "page", "operation": "fetch", "result": "available",
                      "observation": "Reader fetched sample page."}
            put("kb_capabilities", items=[access])
            put("kb_sources", items=[{"id": "s1", "binding": access["id"], "native_id": "page1",
                "title": "Example policy", "locator": "https://example.invalid/policy",
                "version": "1", "observed": "2026-12-08", "state": "current", "audience": "team"}])
            put("kb_findings", items=[{"id": "f1", "question": "q1", "statement": "Page lists policy.",
                "limits": "One team.", "sources": ["s1"], "owner": "reviewer", "state": "reviewed",
                "freshness": "Check on each use."}])
            put("kb_plans", items=[{"id": "p1", "question": "q1", "method": "pointer",
                "reason": "Only one page.", "instructions": "Fetch current source as reader.",
                "owner": "reviewer", "audience": "team"}])
            original = put("kb_build")["candidate"]
            put("kb_capabilities", items=[{**access, "result": "denied", "observation": "Reader lost access."}])
            with self.assertRaises(ValueError):
                execute("kb_read", {"run": run["id"], "candidate": original})
            with self.assertRaises(ValueError):
                put("kb_build")
            panel = execute("kb_get", {"run": run["id"]})
            self.assertEqual(panel["findings"], [])
            self.assertEqual(panel["source_map"]["items"], [])
            self.assertNotIn("https://example.invalid/policy", json.dumps(panel))

    @unittest.skipUnless(os.getenv("KB_TEST_CODEX"), "set KB_TEST_CODEX to an installed Codex CLI")
    def test_exact_release_installs_in_disposable_codex_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            archive = base / "release.zip"
            profile = base / "codex-profile"
            profile.mkdir()
            env = {key: os.environ[key] for key in ("PATH", "LANG", "SYSTEMROOT") if key in os.environ}
            env.update(HOME=temp, USERPROFILE=temp, CODEX_HOME=str(profile), KB_HOME=str(base / "kb"),
                       XDG_CONFIG_HOME=str(base / "config"), XDG_DATA_HOME=str(base / "data"),
                       XDG_CACHE_HOME=str(base / "cache"), XDG_STATE_HOME=str(base / "state"),
                       PYTHONDONTWRITEBYTECODE="1")
            # Never reuse the operator's plugin cache, profile, authentication or connector credentials.
            if os.getenv("KB_TEST_ARCHIVE"):
                shutil.copyfile(Path(os.environ["KB_TEST_ARCHIVE"]).resolve(), archive)
                operation = ["verify", "--archive", str(archive)]
            else:
                operation = ["build", "--output", str(archive)]
            subprocess.run([sys.executable, str(ROOT / "scripts/package.py"), *operation], env=env, cwd=base,
                           check=True, capture_output=True, text=True, timeout=30)
            install_dir = base / "extracted"
            with ZipFile(archive) as bundle:
                bundle.extractall(install_dir)
            marketplace_file, = install_dir.rglob("marketplace.json")
            marketplace = read_json(marketplace_file)
            manifest_dir = next(path for path in marketplace_file.parents if
                                (path / marketplace["plugins"][0]["source"]["path"]).is_dir())
            selector = marketplace["plugins"][0]["name"] + "@" + marketplace["name"]
            def codex(*args):
                process = subprocess.run([os.environ["KB_TEST_CODEX"], "plugin", *args],
                                         env=env, cwd=base, capture_output=True, text=True, timeout=45)
                self.assertEqual(process.returncode, 0, process.stderr)
                return process.stdout
            codex("marketplace", "add", str(manifest_dir))
            codex("add", selector, "--json")
            listing = codex("list", "--marketplace", marketplace["name"], "--json")
            self.assertIn(marketplace["plugins"][0]["name"], listing)
            installed = list((profile / "plugins/cache").rglob(".codex-plugin/plugin.json"))
            self.assertEqual(len(installed), 1)
            package = installed[0].parent.parent
            installed_skills = {path.parent.name for path in (package / "skills").glob("*/SKILL.md")}
            self.assertTrue(STAGES <= installed_skills)
            self.check_panel(package)
            self.check_host_skills(base, env)

    def check_host_skills(self, cwd, env):
        """Ask the real desktop app server which skills it can discover for a fresh chat."""
        with subprocess.Popen(
            [os.environ["KB_TEST_CODEX"], "app-server", "--stdio"], env=env, cwd=cwd,
            text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        ) as proc:
            try:
                requests = [
                    ("initialize", {"clientInfo": {"name": "local-release-smoke", "version": "1"}}),
                    ("skills/list", {"cwds": [str(cwd)], "forceReload": True}),
                    ("mcpServerStatus/list", {"serverName": "knowledge-builder"}),
                ]
                results = {}
                with selectors.DefaultSelector() as selector:
                    selector.register(proc.stdout, selectors.EVENT_READ)
                    for identifier, (method, params) in enumerate(requests, 1):
                        message = {"jsonrpc": "2.0", "id": identifier, "method": method, "params": params}
                        proc.stdin.write(json.dumps(message) + "\n")
                        proc.stdin.flush()
                        deadline = time.monotonic() + 15
                        while time.monotonic() < deadline:
                            self.assertTrue(selector.select(max(0, deadline - time.monotonic())),
                                            f"Codex timed out during {method}")
                            line = proc.stdout.readline()
                            self.assertTrue(line, f"Codex stopped during {method}")
                            response = json.loads(line)
                            if response.get("id") == identifier:
                                self.assertIn("result", response, response)
                                results[method] = response["result"]
                                break
                        else:
                            self.fail(f"Codex timed out during {method}")
                skills = [skill for group in results["skills/list"]["data"] for skill in group["skills"]]
                names = {skill["name"].split(":")[-1] for skill in skills if
                         "knowledge-builder" in skill.get("path", "") and skill.get("enabled", True)}
                self.assertTrue(STAGES <= names, sorted(STAGES - names))
                servers = results["mcpServerStatus/list"]["data"]
                registrations = [server["tools"] for server in servers if server["name"] == "knowledge-builder"]
                self.assertEqual(len(registrations), 1)
                for tool in ("kb_panel", "kb_refresh_state", "kb_refresh_apply", "kb_checkpoint",
                             "kb_journal", "kb_relationships", "kb_data", "kb_host_options"):
                    self.assertTrue(any(name.endswith(tool) for name in registrations[0]),
                                    f"Codex must discover {tool} from the installed package")
            finally:
                proc.terminate()

    def test_customer_archive_is_reproducible_and_excludes_local_state(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp) / "knowledge-builder"
            shutil.copytree(ROOT, project, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            (project / ".env").write_text("FIXTURE=synthetic-release-sentinel", encoding="utf-8")
            customer_data = project / "customer-cases"
            customer_data.mkdir()
            (customer_data / "run.json").write_text('{"test": "synthetic-release-sentinel"}')
            archives = []
            for i in range(2):
                archive = Path(temp) / f"build-{i}" / "knowledge-builder.zip"
                archive.parent.mkdir()
                result = subprocess.run(
                    [sys.executable, str(project / "scripts/package.py"), "build", "--output", str(archive)],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                archives.append(archive)
            self.assertEqual(archives[0].read_bytes(), archives[1].read_bytes())
            with ZipFile(archives[0]) as bundle:
                files = [entry for entry in bundle.namelist() if not entry.endswith("/")]
                self.assertEqual(len(files), len(set(files)))
                for entry in files:
                    path = Path(entry)
                    self.assertFalse(path.is_absolute())
                    self.assertNotIn("..", path.parts)
                    self.assertNotIn("customer-cases", path.parts)
                    self.assertNotIn(".env", path.parts)
                self.assertTrue(any(f.endswith(".codex-plugin/plugin.json") for f in files))
                self.assertTrue(any(f.endswith(".mcp.json") for f in files))
                self.assertTrue(any(f.endswith("server.py") for f in files))
                self.assertTrue(any(f.endswith("ui/panel.html") for f in files))
                self.assertTrue(any(f.endswith("marketplace.json") for f in files))
            with ZipFile(archives[0], "a") as bundle:
                bundle.writestr("unexpected/customer-run.json", "{}")
            checked = subprocess.run(
                [sys.executable, str(project / "scripts/package.py"), "verify", "--archive", str(archives[0])],
                capture_output=True, text=True, timeout=30,
            )
            self.assertNotEqual(checked.returncode, 0, "Changed archive inventory must fail verification")

    def test_manifest_routes(self):
        manifest = read_json(ROOT / ".codex-plugin/plugin.json")
        self.assertRegex(manifest["name"], r"^[a-z0-9-]+$")
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+")
        skills = ROOT / manifest["skills"]
        stage_docs = {path.parent.name: path for path in skills.glob("*/SKILL.md")}
        self.assertTrue(STAGES <= stage_docs.keys(), sorted(STAGES - stage_docs.keys()))
        for name, path in stage_docs.items():
            with self.subTest(skill=name):
                source = path.read_text(encoding="utf-8")
                header = re.match(r"^---\s*\n(.+?)\n---(?:\n|$)", source, re.S)
                self.assertIsNotNone(header)
                self.assertRegex(header.group(1), rf"(?m)^name:\s*['\"]?{re.escape(name)}['\"]?\s*$")
                self.assertRegex(header.group(1), r"(?m)^description:\s*\S")
                for target in re.findall(r"\[[^\]]+\]\(([^)\s]+)\)", source):
                    url = urlsplit(target)
                    if not url.scheme and url.path and not url.path.startswith("$"):
                        self.assertTrue((path.parent / unquote(url.path)).is_file(), target)

    def rpc(self, requests, package=ROOT):
        manifest = read_json(package / ".codex-plugin/plugin.json")
        config = read_json(package / manifest.get("mcpServers", ".mcp.json"))
        servers = list(config["mcpServers"].values())
        self.assertEqual(len(servers), 1)
        server = servers[0]
        def resolve(value):
            for name in ("CODEX_PLUGIN_ROOT", "CLAUDE_PLUGIN_ROOT", "PLUGIN_ROOT"):
                value = value.replace("${" + name + "}", str(package))
            return value
        start = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-11-25", "capabilities": {},
            "clientInfo": {"name": "knowledge-builder-release-smoke", "version": "1"},
        }}
        messages = [start, {"jsonrpc": "2.0", "method": "notifications/initialized"}]
        for number, (method, params) in enumerate(requests, start=2):
            messages.append({"jsonrpc": "2.0", "id": number, "method": method, "params": params})
        with tempfile.TemporaryDirectory() as temp:
            env = {key: os.environ[key] for key in ("PATH", "LANG", "SYSTEMROOT") if key in os.environ}
            env.update(HOME=temp, USERPROFILE=temp, XDG_DATA_HOME=temp, XDG_STATE_HOME=temp,
                       KB_HOME=str(Path(temp) / "kb"), PYTHONDONTWRITEBYTECODE="1")
            env.update({k: resolve(v) for k, v in server.get("env", {}).items()})
            proc = subprocess.run(
                [resolve(server["command"]), *map(resolve, server.get("args", []))],
                input="".join(json.dumps(message) + "\n" for message in messages),
                cwd=package / resolve(server.get("cwd", ".")),
                capture_output=True, text=True, env=env, timeout=15, check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        output = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        by_id = {entry["id"]: entry for entry in output if "id" in entry}
        results = []
        for identifier in range(1, len(requests) + 2):
            self.assertIn(identifier, by_id, proc.stderr)
            self.assertEqual(by_id[identifier]["jsonrpc"], "2.0")
            self.assertIn("result", by_id[identifier], by_id[identifier])
            results.append(by_id[identifier]["result"])
        return results

    def test_registered_panel_can_open_empty_and_serve_its_resource(self):
        self.check_panel(ROOT)

    def check_panel(self, package):
        handshake, listing = self.rpc([("tools/list", {})], package)
        self.assertIn("tools", handshake["capabilities"])
        self.assertIn("resources", handshake["capabilities"])
        names = [tool["name"] for tool in listing["tools"]]
        self.assertEqual(len(names), len(set(names)))
        panels = []
        for tool in listing["tools"]:
            metadata = tool.get("_meta", {})
            entrypoints = metadata.get("openai/ui", {}).get("entrypoints", [])
            if {"type": "thread"} in entrypoints:
                panels.append(tool)
        self.assertEqual(len(panels), 1)
        tool = panels[0]
        self.assertFalse(tool["inputSchema"].get("required"))
        uri = tool["_meta"]["ui"]["resourceUri"]
        self.assertTrue(uri.startswith("ui://"))
        _, result, resource = self.rpc([
            ("tools/call", {"name": tool["name"], "arguments": {}}),
            ("resources/read", {"uri": uri}),
        ], package)
        self.assertFalse(result.get("isError"), result)
        record, = resource["contents"]
        self.assertEqual(record["uri"], uri)
        self.assertEqual(record["mimeType"].replace(" ", ""), "text/html;profile=mcp-app")
        html = record["text"]
        self.assertIn("<script", html)
        self.assertIn("Knowledge Builder", html)
        self.assertNotIn(str(Path.home()), html)


if __name__ == "__main__":
    unittest.main()
