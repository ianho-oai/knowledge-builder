"""Render a short operator summary linked to the revision's evidence and reader files."""
import re


SECTIONS = {
    "discovery": ("How we found it", 1, 3),
    "findings": ("What we learned", 1, 3),
    "decided": ("Decisions already made", 0, 2),
    "limits": ("What still needs checking", 1, 2),
    "adoption": ("Decisions for your team", 1, 3),
}


def validate(brief):
    fields = {"focus", "recommendation", *SECTIONS}
    if not isinstance(brief, dict) or set(brief) - {"destination"} != fields:
        raise ValueError("Brief fields must be " + ", ".join(sorted(fields)))
    if "destination" in brief and (not isinstance(brief["destination"], str) or len(brief["destination"]) > 72):
        raise ValueError("Use a destination label of at most 72 characters.")
    for key, value in brief.items():
        if key in SECTIONS:
            _, minimum, maximum = SECTIONS[key]
            if not isinstance(value, list) or not minimum <= len(value) <= maximum:
                raise ValueError(f"{key} needs {minimum} to {maximum} bullets.")
            items = value
        else:
            items = [value]
        for item in items:
            if (not isinstance(item, str) or not item.strip() or len(item.split()) > 35
                    or len(item) > 450 or len(item.splitlines()) != 1):
                raise ValueError(f"Each {key} item must be a single line of 1–35 words.")


def short_sentence(text, fallback):
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        if sentence:
            if len(sentence.split()) <= 35 and len(sentence) <= 450:
                return " ".join(sentence.split())
            break
    return fallback


def default_brief(view, layer, connectors, placement):
    title, why = placement
    names = ", ".join(sorted(connectors)[:5])
    scope = "The detailed report lists the questions and intended readers."
    coverage = "Connector checks are listed in the detailed report."
    discoveries = [short_sentence("Checked " + names + ".", coverage) if names else "No connector checks were recorded."]
    if view["baselines"]:
        discoveries.append(short_sentence(view["baselines"][0]["outcome"], "The detailed report records the original search and its result."))
    findings = [short_sentence(f["text"], "See the reader guide for this finding and its source.") for f in layer["findings"][:3]]
    limits = [short_sentence(f["limits"], "See the detailed findings for the conditions on this answer.") for f in layer["findings"][:1]]
    pending, decided = [], []
    for d in view["decisions"]:
        answer = (d.get("response") or {}).get("answer")
        if answer:
            decided.append(short_sentence(d["prompt"] + " — " + answer, "A recorded decision is documented in the detailed report."))
        else:
            pending.append(short_sentence(d["prompt"], "Resolve the open decision documented in the detailed report."))
    return {
        "focus": short_sentence(view["scope"], scope), "discovery": discoveries,
        "findings": list(dict.fromkeys(findings)) or ["No reader-ready answers were produced."],
        "decided": decided[:2], "limits": limits or ["Reader-ready evidence is still missing."],
        "recommendation": short_sentence(why, title + "."),
        "adoption": pending[:3] or (["Choose who will resolve the missing evidence before another review."] if not findings else
                                    ["Choose whether to adopt the recommended destination.", "Confirm who will maintain the guidance and which readers can access its sources."]),
    }


def legacy_summary(result):
    """A stored 1.3 snapshot has the complete report but no separate summary."""
    layer = result["layer"]
    body = result["report"]
    placement = re.search(r"^## Where this should live\s+\*\*(.*?)\*\* (.+)$", body, re.M)
    title, why = placement.groups() if placement else ("Review the detailed report", "Review the destination recommendation in the detailed report.")
    providers = re.findall(r"^- \*\*(.+?)\*\* — ", body.partition("## Connectors and coverage")[2].partition("\n## ")[0], re.M)
    view = {"scope": layer["title"], "baselines": [], "decisions": []}
    return render(default_brief(view, layer, providers, (title, why)), layer)


def render(brief, layer):
    validate(brief)
    status = {"unverified": "Reader evaluation pending", "incomplete": "Reader evaluation incomplete",
              "verified": "Recorded reader checks passed"}.get(layer["verification"], "See evaluation in detailed report")
    blocks = ["# Discovery summary", brief["focus"],
              f"{len(layer['topics'])} topics · {len(layer['sources'])} cited sources · "
              f"{status}."]

    if layer.get("remaining_required"):
        blocks.append("**Partial coverage.** A required reader task still needs evidence or revised instructions. Use the documented topics until it is reviewed.")

    def section(key):
        if brief[key]:
            blocks.extend(["## " + SECTIONS[key][0], "\n".join("- " + item for item in brief[key])])

    section("findings")
    section("discovery")
    section("limits")
    section("decided")
    blocks.extend(["## Recommendation", brief["recommendation"]])
    section("adoption")
    blocks.extend(["## Files you can use",
                   "- [Reader guide](raw/guide.md) — edit or import into a wiki.\n"
                   "- [SQLite database](raw/knowledge.sqlite3) — query topics, findings and sources with SQL.\n"
                   "- [Search records](raw/index-records.jsonl) — load one finding per record into a search index.\n"
                   "- [Structured JSON](raw/knowledge.json) — import the complete reader dataset into another tool.\n"
                   "- [Checksum manifest](raw/manifest.json) — check the exported files before reuse.",
                   "[Detailed discovery report](discovery-report.md) · [All raw files](raw/)"])
    return "\n\n".join(blocks) + "\n"
