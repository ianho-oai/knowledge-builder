"""Export reviewed knowledge data into an owner-private immutable directory."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import execute


TABLES = {
    "topics": ("id", "title", "question", "aliases", "lookup", "rules"),
    "sources": ("id", "title", "locator", "version", "observed"),
    "findings": ("id", "topic", "text", "owner", "limits", "freshness", "source_ids"),
    "relationships": ("id", "question", "from_source", "to_source", "kind", "from_version", "to_version"),
}


def encoded(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def write(path, text):
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf-8") as file:
        file.write(text)


def write_database(path, layer):
    with closing(sqlite3.connect(path)) as db, db:
        path.chmod(0o600)
        db.execute("CREATE TABLE manifest (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        db.executemany("INSERT INTO manifest VALUES (?, ?)",
                       [(key, encoded(value)) for key, value in layer.items() if key not in TABLES])
        for table, names in TABLES.items():
            columns = ["id TEXT PRIMARY KEY"] + [name + " TEXT NOT NULL" for name in names[1:]]
            db.execute(f"CREATE TABLE {table} ({', '.join(columns)})")
            db.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' for _ in names)})", [
                tuple(row[name] if isinstance(row[name], str) else encoded(row[name]) for name in names)
                for row in layer[table]
            ])


def write_bundle(staged, layer, markdown):
    write(staged / "guide.md", markdown)
    write(staged / "knowledge.json", encoded(layer) + "\n")
    write_database(staged / "knowledge.sqlite3", layer)
    topics = {topic["id"]: topic for topic in layer["topics"]}
    rows = []
    for finding in layer["findings"]:
        topic = topics[finding["topic"]]
        rows.append(encoded({"id": finding["id"], "topic": topic["id"],
                             "text": "\n".join([topic["title"], finding["text"], finding["limits"]]),
                             "aliases": topic["aliases"], "lookup": topic["lookup"],
                             "source_ids": finding["source_ids"]}))
    write(staged / "index-records.jsonl", "".join(row + "\n" for row in rows))
    checksums = {file.name: hashlib.sha256(file.read_bytes()).hexdigest() for file in staged.iterdir()}
    write(staged / "manifest.json", encoded({"revision": layer["revision"], "files": checksums}) + "\n")


def export(run, root, candidate=None):
    args = {"run": run, **({"candidate": candidate} if candidate else {})}
    layer = execute("kb_data", args)
    guide = execute("kb_read", {**args, "candidate": layer["revision"]})
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    info = root.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Choose an owner-private export directory with mode 0700.")
    target = root / layer["revision"]
    if target.exists() or target.is_symlink():
        raise ValueError("This revision is already exported. Use the existing export or a separate private directory.")
    with tempfile.TemporaryDirectory(prefix=".export-", dir=root) as scratch:
        staged = Path(scratch) / target.name
        staged.mkdir(mode=0o700)
        write_bundle(staged, layer, guide["markdown"])
        staged.rename(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--candidate")
    args = parser.parse_args()
    print(export(args.run, args.directory, args.candidate))
