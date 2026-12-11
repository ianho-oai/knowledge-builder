"""Render the operator's evidence and deployment choices outside the reader dataset."""
import re

from contract import DEPLOYMENT, check

PREVIEW_FILES = {"source": "pointers.md", "wiki": "page.md",
                 "database": "knowledge.sqlite3", "search": "search.sqlite3"}
PREVIEW_SCOPE = {
    "source": "This file is the source lookup guide for all exported topics.",
    "wiki": "This file is the full reader guide (a copy of `raw/guide.md`).",
}


def validate_plan(plan):
    check(DEPLOYMENT, plan, "deployment")
    for group in ("environment","options"):
        field = "surface" if group == "environment" else "name"
        names = [r[field].strip().casefold() for r in plan[group]]
        if len(names) != len(set(names)):
            raise ValueError(f"Give distinct names to {group} entries.")

def deployment_note(layer, coverage, plan):
    if plan is None:
        lines = ["# Deployment notes", "", "## Evidence available", ""]
        for c in coverage:
            lines.append(f"- {c['provider']} · {c['operation']} ({c['result']}) — {c['observation']}")
        if not coverage:
            lines.append("This snapshot has no recorded connector inventory.")
        lines += ["", "## Next decision", "", "Review the proposed home in the discovery report. Confirm the destination, owner and reader access before choosing an implementation. This run has no comparison of deployment options."]
        return "\n".join(lines) + "\n"
    validate_plan(plan)
    first, *alternatives = plan["options"]
    kind = first["kind"]
    artifact = PREVIEW_FILES.get(kind)
    lines = ["# Deployment notes", "", "## Recommended destination", "",
             f"**{first['name']}** — {first['fit']}", "", f"- **Trade-off** — {first['tradeoff']}",
             f"- **Before adoption** — {first['requires']}"]
    if artifact:
        requirements = "Use Python 3.9+ and the exported `raw/` bundle; no authoring ledger, connector, or credentials are needed."
        if kind == "search":
            requirements += " Python's SQLite must support FTS5."
        lines += ["", "## Try the recommended option locally", "", requirements, "",
                  "Set these shell variables to absolute paths, then run the command from any directory:",
                  "- `KB_PLUGIN`: the installed Knowledge Builder folder (contains `scripts/implement.py`).",
                  "- `KB_HANDOFF`: the exported handoff folder (contains `raw/manifest.json`).",
                  "- `KB_PILOT`: a new output directory inside an existing owner-only folder, separate from the handoff.",
                  "", "```sh",
                  'python3 -B "${KB_PLUGIN:?Set KB_PLUGIN}/scripts/implement.py" '
                  f'"${{KB_HANDOFF:?Set KB_HANDOFF}}/raw" {kind} "${{KB_PILOT:?Set KB_PILOT}}"',
                  "```", "",
                  f"Expected output: `$KB_PILOT/{artifact}` (file mode 0600 in a new 0700 directory)."]
        if kind in PREVIEW_SCOPE:
            lines += ["", PREVIEW_SCOPE[kind],
                      "This is review material, not a paste-ready edit to an existing page. "
                      "For a limited update, confirm the exact links and wording with the owner."]
        lines += ["This is a private preview, not a live change. Confirm the adoption conditions above and "
                  "obtain separate authorization for any shared write.", "",
                  "## Recorded operator plan", "",
                  "These are the operator's recorded steps, not instructions to run from the copy. "
                  "Local evidence and replay scripts outside the bundle are operator-only and not included."]
    else:
        lines += ["", "## How to try it"]
    lines += ["", *[f"{i}. {step}" for i,step in enumerate(plan["steps"],1)]]
    if alternatives:
        lines += ["", "## When to choose another option"]
        for option in alternatives:
            lines += ["", f"### {option['name']}", "", option["fit"], "",
                      f"- **Trade-off** — {option['tradeoff']}", f"- **Before adoption** — {option['requires']}"]
    lines += ["", "## Why the knowledge is organized this way", "", *["- "+s for s in plan["structure"]],
              "", "## What is available", ""]
    for row in plan["environment"]:
        lines.append(f"- **{row['surface']}** ({row['status']}) — {row['evidence']}")
    lines += ["", "## What was tested", "",
              "These are recorded results. Local evidence files outside the bundle are operator-only and not included.",
              "", *["- "+s for s in plan["checks"]],
              "", "[Tool, skill and file evidence](discovery-report.md#run-evidence)"]
    return "\n".join(lines) + "\n"


def link_plan(markdown, plan, short):
    link = "[Deployment notes](deployment.md)"
    markdown = re.sub(r"(?ms)^## Run evidence\n.*?(?=^## |\Z)", "", markdown)
    if markdown.rstrip().endswith(link):
        markdown = markdown.rstrip()[:-len(link)].rstrip() + "\n"
    if not plan:
        return markdown.rstrip() + "\n\n" + link + "\n"
    first = plan["options"][0]
    # The selected option is shared by the reports and the architecture figure.
    heading = "Recommendation" if short else "Where this should live"
    body = f"**{first['name']}** — {first['fit']}\n\n"
    if short:
        body += f"- **Before adoption** — {first['requires']}\n\n"
        alternatives = [o["name"] for o in plan["options"][1:]]
        body += plan["structure"][0] + "\n\n"
        if alternatives:
            body += "Other options: " + " · ".join(alternatives) + ". "
    body += link + "\n\n"
    pattern = rf"(?ms)^## {heading}\n.*?(?=^## |\Z)"
    section = f"## {heading}\n\n" + body
    if re.search(pattern, markdown):
        markdown = re.sub(pattern, lambda _: section, markdown, count=1)
    else:
        markdown = markdown.rstrip() + "\n\n" + section
    if not short:
        markdown = (markdown.rstrip() + "\n\n## Run evidence\n\n"
                    "This inventory includes files from the operator's workspace. Files outside the handoff "
                    "are operator-only and not included.\n\n")
        for key,title in (("skills","Skills used"),("tools","Tools used"),("artifacts","Files inspected or produced")):
            if plan[key]:
                markdown += f"- **{title}** — " + ", ".join(plan[key]) + "\n"
    return markdown.rstrip() + "\n"
