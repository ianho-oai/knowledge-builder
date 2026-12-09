"""Write an immutable, reader-only revision to an explicitly selected directory."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import execute


def export(run, output, candidate=None):
    args={"run":run}
    if candidate:
        args["candidate"]=candidate
    data=execute("kb_read",args)
    parent=output.resolve()
    parent.mkdir(parents=True,exist_ok=True)
    final=parent/data["candidate"]
    pack=data["pack"]
    docs={"reader-guide.md":data["markdown"],"pack.json":json.dumps(pack,ensure_ascii=False,indent=2)+"\n",
          "manifest.json":json.dumps({**{k:pack[k] for k in ("schema","title","tenant","audience","owner")},
                                    "revision":data["candidate"],"partial":bool(pack["remaining_required"])},indent=2)+"\n"}
    draft=Path(tempfile.mkdtemp(dir=parent,prefix=".kb-"))
    try:
        for name,body in docs.items():
            (draft/name).write_text(body,encoding="utf-8")
        if not final.exists():
            try:
                os.rename(draft,final)
            except OSError:
                if not final.is_dir():
                    raise
        if final.is_symlink() or not final.is_dir() or any((final/n).is_symlink() or
                (final/n).read_text(encoding="utf-8")!=v for n,v in docs.items()):
            raise ValueError("A different revision already occupies the destination. Preserved existing files.")
    finally:
        if draft.exists():
            shutil.rmtree(draft)
    return final


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("run");p.add_argument("destination",type=Path)
    p.add_argument("--candidate",help="Export a draft for private evaluation")
    a=p.parse_args()
    print(export(a.run,a.destination,a.candidate))
