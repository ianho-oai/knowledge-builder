"""Bounded, read-only search of a customer-selected local text directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re


def search(root, query, after="", budget=50):
    root = root.resolve(strict=True)
    if not root.is_dir() or not 1 <= budget <= 1000:
        raise ValueError("Choose a directory and a budget of 1 to 1000 files.")
    words = set(re.findall(r"\w+", query.casefold()))
    if not words:
        raise ValueError("Supply at least one search term.")
    inspected = hits = 0
    last = after
    rows = []
    skipped = []
    # sort traversal by directory and filename; the cursor identifies the last inspected path.
    passed = not after
    for folder, dirs, files in os.walk(root,followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and
                         not (Path(folder)/d).is_symlink() and d not in ("node_modules","__pycache__"))
        for name in sorted(files):
            p = Path(folder)/name
            if p.is_symlink() or name.startswith(".") or p.suffix.lower() not in (".md",".txt",".rst",".csv",".json"):
                continue
            rel = p.relative_to(root).as_posix()
            if not passed:
                passed = rel == after
                continue
            if inspected >= budget:
                return {"inspected":inspected,"hits":rows,"skipped":skipped,"next_cursor":last}
            last = rel
            inspected += 1
            try:
                if not p.is_file() or p.stat().st_size > 2_000_000:
                    skipped.append(rel)
                    continue
                raw=p.read_bytes()
                lines=raw.decode("utf-8").splitlines()
            except (OSError,UnicodeError):
                skipped.append(rel)
                continue
            matches=[(i,line[:400]) for i,line in enumerate(lines,1)
                     if words.intersection(re.findall(r"\w+",line.casefold()))]
            if matches:
                hits+=1
                rows.append({"native_id":rel,"title":p.name,"version":hashlib.sha256(raw).hexdigest(),
                             "locator":rel,"matches":matches[:4],"matching_lines":len(matches)})
    if not passed:
        raise ValueError("The previous cursor was removed. Start a new bounded reconciliation.")
    return {"inspected":inspected,"hits":rows,"skipped":skipped,"next_cursor":None}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path);p.add_argument("query");p.add_argument("--after",default="")
    p.add_argument("--budget",type=int,default=50)
    args=p.parse_args()
    print(json.dumps(search(args.root,args.query,args.after,args.budget),indent=2))
