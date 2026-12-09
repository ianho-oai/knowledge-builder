"""Optional full-text retrieval over one explicitly exported reader audience."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile


def load_pack(path):
    data=path.read_bytes()
    pack=json.loads(data)
    if pack.get("schema")!=1 or not isinstance(pack.get("sections"),list):
        raise ValueError("Expected a Knowledge Builder reader pack.")
    return hashlib.sha256(data).hexdigest(), pack


def create(pack_path):
    fingerprint,pack=load_pack(pack_path)
    target=pack_path.with_name("search.sqlite3")
    fd,name=tempfile.mkstemp(dir=pack_path.parent,prefix=".search-")
    os.close(fd)
    temp=Path(name)
    try:
        db=sqlite3.connect(temp)
        try:
            db.execute("CREATE TABLE manifest (fingerprint TEXT NOT NULL)")
            db.execute("INSERT INTO manifest VALUES (?)",(fingerprint,))
            db.execute("CREATE VIRTUAL TABLE sections USING fts5(id UNINDEXED, question, evidence, instructions)")
            for s in pack["sections"]:
                db.execute("INSERT INTO sections VALUES (?,?,?,?)",(s["id"],s["question"],
                           " ".join(f["statement"]+" "+f["limits"] for f in s["findings"]),
                           " ".join(p["instructions"] for p in s["methods"])))
            db.commit()
        finally:
            db.close()
        os.replace(temp,target)
    finally:
        temp.unlink(missing_ok=True)
    return target


def query(pack_path, text):
    fingerprint, pack=load_pack(pack_path)
    words=re.findall(r"\w+",text.casefold())[:32]
    if not words:
        return []
    address=pack_path.with_name("search.sqlite3").resolve().as_uri()+"?mode=ro"
    db=sqlite3.connect(address,uri=True)
    try:
        saved=db.execute("SELECT fingerprint FROM manifest").fetchone()
        if not saved or saved[0]!=fingerprint:
            raise ValueError("The reader pack changed. Rebuild this index before searching.")
        match=" OR ".join('"'+word+'"' for word in words)
        rows=db.execute("SELECT id FROM sections WHERE sections MATCH ? ORDER BY bm25(sections,0,4,1,1),id LIMIT 5",(match,))
        sections={s["id"]:s for s in pack["sections"]}
        return [sections[r[0]] for r in rows]
    finally:
        db.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("create").add_argument("pack",type=Path)
    p=sub.add_parser("query");p.add_argument("pack",type=Path);p.add_argument("text")
    args=parser.parse_args()
    if args.action=="create":
        print(create(args.pack))
    else:
        print(json.dumps(query(args.pack,args.text),indent=2))
