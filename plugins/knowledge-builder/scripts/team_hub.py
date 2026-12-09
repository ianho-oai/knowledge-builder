"""Generate or refresh a privately staged reader site at a stable entry point."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import execute


def render(hub):
    payload = json.dumps(hub, ensure_ascii=False).replace("<", "\\u003c")
    return (ROOT / "ui/hub.html").read_text(encoding="utf8").replace("__KB_DATA__", payload)


def write_site(directory, hub, expected=None, withdraw=False):
    """Use a single atomic document so the search view and articles always agree."""
    directory = Path(directory).expanduser()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    mode = directory.lstat()
    if not stat.S_ISDIR(mode.st_mode) or mode.st_uid != os.getuid() or mode.st_mode & 0o077:
        raise ValueError("Select a private staging folder owned by you (mode 0700).")
    target = directory / "index.html"
    marker = re.compile(r"<!-- knowledge-builder (\w+) (\w+) (preview|release) ([a-f0-9]{64}) -->\n")
    channel = "preview" if hub["preview"] else "release"
    revision = hub["revision"]
    if withdraw:
        body = '<!doctype html><html lang="en"><meta charset="utf-8"><title>Knowledge hub withdrawn</title><h1>This knowledge hub has been withdrawn.</h1></html>'
        revision = "withdrawn"
    else:
        body = render(hub)
    with (directory / ".hub.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if target.is_symlink():
            raise ValueError("Choose a local managed entry point.")
        checksum = hashlib.sha256(body.encode()).hexdigest()
        result = f"<!-- knowledge-builder {hub['hub_id']} {revision} {channel} {checksum} -->\n" + body
        if target.exists():
            current = target.read_text(encoding="utf8")
            prior = marker.match(current)
            if not prior or prior[1] != hub["hub_id"] or prior[3] != channel:
                raise ValueError("This destination belongs to a different hub, audience mode or file.")
            if hashlib.sha256(current[prior.end():].encode()).hexdigest() != prior[4]:
                raise ValueError("The local site was edited. Preserve and reconcile that edit before updating.")
            if result == current:
                return target
            if expected != prior[2]:
                raise ValueError("The staged revision changed. Read its marker and pass --replace with that revision.")
        elif withdraw or expected:
            raise ValueError("No staged site exists at this destination.")
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as f:
            temp = Path(f.name)
            try:
                f.write(result.encode())
                f.flush()
                os.fsync(f.fileno())
            except BaseException:
                temp.unlink(missing_ok=True)
                raise
        try:
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)
    return target


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run")
    p.add_argument("directory", type=Path)
    p.add_argument("--candidate", help="Stage this candidate in a preview-only folder. Omit for the active release.")
    p.add_argument("--replace", help="Expected prior revision in this folder.")
    p.add_argument("--withdraw", choices=["preview", "release"], help="Replace a specific staged site with a withdrawal notice.")
    a = p.parse_args()
    if a.withdraw:
        if not a.replace or a.candidate:
            p.error("For withdrawal specify --replace, without --candidate.")
        # A revoked source may have made the prior pack unreadable. Withdrawal must still work.
        hub = {"hub_id": a.run, "preview": a.withdraw == "preview", "revision": a.replace}
    else:
        args = {"run": a.run}
        if a.candidate:
            args["candidate"] = a.candidate
        hub = execute("kb_hub", args)["hub"]
    print(write_site(a.directory, hub, a.replace, bool(a.withdraw)))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc))
