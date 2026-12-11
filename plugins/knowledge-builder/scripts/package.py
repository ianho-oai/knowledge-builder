"""Build and verify a reproducible installable local marketplace."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
NAME="knowledge-builder"
MARKET="knowledge-tools"
SKILLS="knowledge workflow initialize preflight discover catalog design build verify publish answer refresh status changelog hosting implement".split()
FILES=["scripts/query_stage.py","deployment.py","architecture.py","brief.py","handoff.py","scripts/export_handoff.py","scripts/implement.py","assets/book.png","hub.py","maintenance.py","layer.py","scripts/export_layer.py","docs/maintenance.md","ui/hub.html","scripts/team_hub.py","docs/team-hubs.md",".codex-plugin/plugin.json",".mcp.json","README.md","contract.py","engine.py","server.py",
       "scripts/reader.py","scripts/local_sources.py","scripts/export_pack.py","scripts/demo.py","scripts/search_index.py","docs/operations.md",
       "skills/knowledge/references/operations.md","skills/knowledge/references/adapters.md",
       "skills/knowledge/references/decisions.md","skills/knowledge/references/updates.md","skills/workflow/assets/decision-request.md",
       "skills/workflow/assets/run-handoff.md","skills/verify/assets/reader-evaluation.md"]
FILES += [f"skills/{skill}/{name}" for skill in SKILLS for name in ("SKILL.md","agents/openai.yaml")]
MARKET_FILE=".agents/plugins/marketplace.json"


def json_bytes(x):
    return (json.dumps(x,sort_keys=True,indent=2)+"\n").encode()


def marketplace():
    return {"name":MARKET,"interface":{"displayName":"Knowledge Tools"},"plugins":[{
        "name":NAME,"source":{"source":"local","path":"./plugins/"+NAME},
        "policy":{"installation":"AVAILABLE","authentication":"ON_INSTALL"},"category":"Productivity"}]}


def entries():
    data={}
    for p in FILES:
        path=ROOT/p
        if path.resolve()!=path or not path.is_file():
            raise ValueError("Unexpected release source: "+p)
        data[f"plugins/{NAME}/{p}"]=path.read_bytes()
    data[MARKET_FILE]=json_bytes(marketplace())
    data["INSTALL.md"]=(ROOT/"README.md").read_bytes()
    version=json.loads((ROOT/".codex-plugin/plugin.json").read_text())["version"]
    data["RELEASE.json"]=json_bytes({"name":NAME,"version":version,"files":{
        k:hashlib.sha256(v).hexdigest() for k,v in sorted(data.items())}})
    return {MARKET+"/"+k:v for k,v in data.items()}


def verify(archive):
    expected=entries()
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist())!=len(expected) or set(z.namelist())!=set(expected):
            raise ValueError("Unexpected archive member inventory")
        for name,body in expected.items():
            i=z.getinfo(name)
            if i.file_size!=len(body) or z.read(name)!=body or i.external_attr>>16!=0o100644:
                raise ValueError("Archive differs from trusted release source: "+name)
    return hashlib.sha256(archive.read_bytes()).hexdigest()


def build(archive):
    archive.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=archive.parent) as temp:
        temp_file=Path(temp.name)
        with zipfile.ZipFile(temp_file,"w") as z:
            for name,body in sorted(entries().items()):
                info=zipfile.ZipInfo(name);info.create_system=3;info.external_attr=0o100644<<16
                info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,body)
        checksum=verify(temp_file)
        # Publish a complete archive atomically, including when replacing a previous build.
        with tempfile.NamedTemporaryFile(dir=archive.parent,delete=False) as out:
            out.write(temp_file.read_bytes())
        os.replace(out.name,archive)
    return checksum


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("build").add_argument("--output",type=Path,required=True)
    sub.add_parser("verify").add_argument("--archive",type=Path,required=True)
    a=p.parse_args();print(build(a.output) if a.action=="build" else verify(a.archive))
