"""Save the run's process report and portable reader data as one atomic handoff."""
import argparse
import json
import os
import re
from pathlib import Path
import posixpath
import stat
import sys
import tempfile
from urllib.parse import unquote

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import execute
from deployment import deployment_note, link_plan
from brief import legacy_summary, render
from architecture import figure, insert_figure, report_destination
from scripts.export_layer import write, write_bundle


# Match inline links and explicit "See <file>" references, leaving code alone.
REPORT_REFERENCE = re.compile(
    r"^ {0,3}(?P<fence>`{3,}|~{3,})[^\n]*\n.*?^ {0,3}(?P=fence)[`~]*[ \t]*(?=\n|$)"
    r"|(?P<ticks>`+)[^\n]*?(?P=ticks)"
    r"|(?<![!\\])\[(?P<label>[^\[\]\n]+)\]\("
    r"(?P<target><[^<>`\n]+>|[^\s()`]+)"
    r"""(?:[ \t]+(?:"[^"\n]*"|'[^'\n]*'))?\)"""
    r"|(?P<see>\b[Ss]ee[ \t]+)"
    r"(?P<bare>(?:(?:\.{1,2}|[\w-][\w.-]*)/)*[\w-][\w.-]*\.(?:md|jsonl?|txt|log|sqlite3))"
    r"(?=$|[ \t,;)]|\.(?=$|[ \t)]))",
    re.M | re.S,
)


def portable_report(markdown, members):
    """Keep links to shipped files; preserve local operator references as text."""
    def replace(match):
        bare = match["bare"]
        if bare is not None:
            if posixpath.normpath(bare) in members:
                return match[0]
            return f"{match['see']}`{bare}` (operator-only, not included in this handoff)"
        target = match["target"]
        if target is None:
            return match[0]
        target = target.removeprefix("<").removesuffix(">")
        if re.match(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|[/#?])", target):
            return match[0]
        path = unquote(re.split(r"[?#]", target, maxsplit=1)[0])
        if posixpath.normpath(path) in members:
            return match[0]
        return f"{match['label']} (`{target}`; operator-only, not included in this handoff)"

    return REPORT_REFERENCE.sub(replace, markdown)


def private_directory(path):
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    mode = path.lstat()
    if not stat.S_ISDIR(mode.st_mode) or mode.st_uid != os.getuid() or mode.st_mode & 0o077:
        raise ValueError("Select a private output folder owned by your account (mode 0700).")


def export(run, root, brief=None, deployment=None):
    return save(execute("kb_handoff", {"run":run}), root, brief, deployment)


def save(result, root, brief=None, deployment=None):
    run = result["run"]
    if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,96}",run) or type(result["revision"]) != int:
        raise ValueError("Invalid run identifier or revision in handoff.")
    summary = render(brief, result["layer"]) if brief is not None else result.get("summary")
    if not summary:
        summary = legacy_summary(result)
    if deployment is None:
        deployment = result.get("deployment")
    notes = deployment_note(result["layer"],result.get("coverage", []), deployment)
    destination = deployment["options"][0]["name"] if deployment else ((brief or {}).get("destination") or report_destination(result["report"]))
    diagram, caption = figure(result["layer"], destination)
    private_directory(root)
    target = root / f"{run}-r{result['revision']}"
    with tempfile.TemporaryDirectory(dir=root) as scratch:
        staged = Path(scratch) / "handoff"
        raw = staged / "raw"
        raw.mkdir(parents=True, mode=0o700)
        write(staged / "architecture.svg", diagram)
        write_bundle(raw,result["layer"],result["guide"])
        reports = {
            "deployment.md": notes,
            "summary.md": link_plan(insert_figure(summary, caption), deployment, True),
            "discovery-report.md": link_plan(insert_figure(result["report"], caption), deployment, False),
        }
        members = {".", "raw", "architecture.svg", *reports, *(f"raw/{file.name}" for file in raw.iterdir())}
        for name, markdown in reports.items():
            write(staged / name, portable_report(markdown, members))
        try:
            staged.rename(target)
        except OSError:
            if not target.is_dir() or target.is_symlink():
                raise
            for path in [staged/"deployment.md", staged/"architecture.svg", staged/"summary.md", staged/"discovery-report.md", *raw.iterdir()]:
                other = target / path.relative_to(staged)
                if (other.parent.is_symlink() or other.is_symlink() or not other.is_file()
                        or other.read_bytes() != path.read_bytes()):
                    raise ValueError("Existing handoff differs. Choose a new private directory.")
            # All shipped entries live at the root or in raw/. Reject unlisted
            # entries without walking any extra directories or following links.
            for directory in (staged, raw):
                existing = target / directory.relative_to(staged)
                extra = {path.name for path in existing.iterdir()} - {path.name for path in directory.iterdir()}
                if extra:
                    unexpected = (existing / min(extra)).relative_to(target).as_posix()
                    raise ValueError(f"Existing handoff differs: unexpected entry {unexpected!r}. "
                                     "Choose a new private directory.")
    return target


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run")
    p.add_argument("directory", type=Path)
    p.add_argument("--snapshot", type=Path, help="Private structured result of native kb_handoff when its store is on another executor.")
    p.add_argument("--brief", type=Path, help="Private JSON containing the plain-language summary. See skills/build/SKILL.md.")
    p.add_argument("--deployment", type=Path, help="Private implementation comparison JSON; see skills/hosting/SKILL.md")
    args = p.parse_args()
    deployment = json.loads(args.deployment.read_text()) if args.deployment else None
    brief = json.loads(args.brief.read_text()) if args.brief else None
    if args.snapshot:
        result = json.loads(args.snapshot.read_text())
        if result.get("run") != args.run:
            p.error("The snapshot belongs to another run.")
        print(save(result,args.directory,brief,deployment))
    else:
        print(export(args.run,args.directory,brief,deployment))
