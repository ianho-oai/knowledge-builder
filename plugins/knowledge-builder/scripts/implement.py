"""Materialize a selected local implementation from the portable raw bundle alone."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from contextlib import closing

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.export_handoff import private_directory

FILES = {"guide.md", "knowledge.json", "knowledge.sqlite3", "index-records.jsonl"}


def source_guide(layer):
    sources = {s["id"]:s for s in layer["sources"]}
    lines = ["# Source lookup guide", ""]
    if layer.get("remaining_required"):
        lines.extend(["**Partial coverage.** A required reader task is still open.", ""])
    for topic in layer["topics"]:
        lines += ["## "+topic["title"], "", *topic["lookup"], ""]
        findings = [f for f in layer["findings"] if f["topic"] == topic["id"]]
        limits = [f"- `{f['id']}`: {f['limits']}" for f in findings if f.get("limits")]
        if limits:
            lines += ["**Finding limits**", "", *limits, ""]
        ids = dict.fromkeys(key for f in findings for key in f["source_ids"])
        for key in ids:
            source = sources[key]
            # Preserve the recorded strings, including when the provider gave no native version.
            recorded = [f"{label}: {source[field]}"
                        for field, label in (("version", "Recorded version"),
                                             ("observed", "Recorded observation"))
                        if source.get(field)]
            provenance = " (" + "; ".join(recorded) + ")" if recorded else ""
            lines.append(f"- {source['title']} — {source['locator']}{provenance}")
        lines.append("")
    return "\n".join(lines)


def implement(raw, target, directory):
    manifest = json.loads((raw/"manifest.json").read_text())
    if set(manifest["files"]) != FILES:
        raise ValueError("Unexpected manifest file inventory.")
    data = {}
    for name, checksum in manifest["files"].items():
        file = raw / name
        if file.is_symlink() or not file.is_file():
            raise ValueError("Missing or linked bundle file: "+name)
        content = file.read_bytes()
        if hashlib.sha256(content).hexdigest() != checksum:
            raise ValueError("Checksum mismatch: "+name)
        data[name] = content
    layer = json.loads(data["knowledge.json"])
    if layer["revision"] != manifest["revision"] or not layer["topics"]:
        raise ValueError("Select a consistent bundle with reader-ready topics.")
    private_directory(directory)
    names = {"source":"pointers.md","wiki":"page.md", "database":"knowledge.sqlite3", "search":"search.sqlite3"}
    output = directory / names[target]
    with tempfile.TemporaryDirectory(dir=directory) as scratch:
        staged = Path(scratch) / output.name
        if target == "search":
            with closing(sqlite3.connect(staged)) as db, db:
                db.execute("CREATE VIRTUAL TABLE search USING fts5(id UNINDEXED, topic, text, aliases, lookup_steps, source_ids UNINDEXED)")
                for line in data["index-records.jsonl"].splitlines():
                    row = json.loads(line)
                    db.execute("INSERT INTO search VALUES(?,?,?,?,?,?)",(row["id"], row["topic"], row["text"],
                               " ".join(row["aliases"]), " ".join(row["lookup"]), json.dumps(row["source_ids"])))
                db.execute("CREATE TABLE finding_details (id TEXT PRIMARY KEY, statement TEXT, limits TEXT)")
                db.executemany("INSERT INTO finding_details VALUES(?,?,?)",
                               [(f["id"], f["text"], f["limits"]) for f in layer["findings"]])
                db.execute("CREATE TABLE sources (id TEXT PRIMARY KEY, title TEXT, locator TEXT, version TEXT)")
                db.executemany("INSERT INTO sources VALUES(?,?,?,?)",[(s["id"],s["title"],s["locator"],s["version"]) for s in layer["sources"]])
        elif target == "source":
            staged.write_text(source_guide(layer), encoding="utf-8")
        else:
            staged.write_bytes(data["guide.md" if target=="wiki" else "knowledge.sqlite3"])
        staged.chmod(0o600)
        # An existing implementation may contain a teammate's edits; never overwrite it.
        os.link(staged, output)
    return output


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw",type=Path)
    p.add_argument("target",choices=["source","wiki","database","search"])
    p.add_argument("directory",type=Path)
    args=p.parse_args()
    print(implement(args.raw,args.target,args.directory))
