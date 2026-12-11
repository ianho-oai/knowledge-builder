"""Human-readable discovery results and evidence-based placement guidance."""
from collections import Counter


def recommend(view, layer):
    methods = {m["method"] for m in view["plans"]}
    size = len(layer["topics"])
    edges = len(layer["relationships"])
    if not size:
        return ("Continue discovery", "No reader topic has enough approved evidence to implement yet.")
    placement = [p["placement"] for p in view["plans"] if p.get("placement") and p["question"] in {t["id"] for t in layer["topics"]}]
    if placement:
        names = {"wiki":"Use a maintained wiki document","search":"Pilot the existing search service",
                 "database":"Use a relational database","source":"Keep live lookup at the original sources"}
        choices = set(p["target"] for p in placement)
        title = names[placement[0]["target"]] if len(choices)==1 else "Choose placement per reader task"
        return title, " ".join(dict.fromkeys((names[p["target"]]+" — " if len(choices)>1 else "")+p["reason"] for p in placement))
    if methods & {"existing_index", "proposed_index"}:
        return ("Pilot the existing search service", "A recorded lookup plan depends on indexed retrieval. Use the JSONL records and test the missed reader questions before committing to infrastructure.")
    if edges and ("database" in view["destination"].lower() or "sql" in view["destination"].lower()):
        return ("Use a relational database", f"The destination calls for structured queries and the export contains {edges} versioned source relationships. Validate the required joins against the included SQLite database.")
    if methods and methods <= {"pointer","federated"}:
        return ("Publish a short lookup guide in the team’s existing wiki", "The recorded procedures point to originals or combine live searches. Keep those lookup steps in an editable page so changes and source permissions are checked at read time.")
    return ("Start with a maintained document or wiki collection", f"Start with a short page linking the {size} documented reader tasks to their sources. Ask a teammate to try a real question before expanding it.")


def report(view, layer, connectors, journal):
    topic = {t["id"]: t["title"] for t in layer["topics"]}
    title, why = recommend(view, layer)
    lines = ["# Discovery report", "", view["title"], "",
             f"Scope · {view['scope']}", f"Reader audience · {view['audience']}",
             f"Operator · {view['owner']}", f"Run · {view['id']} · revision {view['revision']}", "",
             "## Outcome", "", f"{len(topic)} usable topics, {len(layer['findings'])} findings and {len(layer['sources'])} cited originals. Verification status: {layer['verification']}.", "",
             "## Connectors and coverage", ""]
    if layer.get("remaining_required"):
        heading = lines.index("## Connectors and coverage")
        lines[heading:heading] = ["**Partial coverage.** A required reader task still needs evidence or revised instructions.", ""]
    for provider, operations in sorted(connectors.items()):
        lines.append(f"- **{provider}** — {', '.join(sorted(operations))}.")
    if not connectors:
        lines.append("No connector checks were recorded.")
    for c in view["source_map"]["coverage"]:
        if c["result"] in ("available","partial"):
            lines.append(f"- {c['provider']} · {c['boundary']} · {c['object_type']} · {c['operation']}: {c['observation']}")
    lines += ["", "Coverage is limited to the recorded checks in this run.", "", "## What discovery found", ""]
    for b in view["baselines"]:
        lines.append(f"- Direct search for “{b['query']}” — {b['outcome']}")
    leads = view["source_map"]["open_leads"]
    if leads:
        counts = Counter(l["state"] for l in leads)
        lines.append("- Leads: " + ", ".join(f"{n} {k}" for k,n in sorted(counts.items())) + ".")
        for l in leads:
            suffix = "" if l.get("blocking",True) else ", follow-up"
            lines.append(f"- {l['location']} — {l['reason']} ({l['state']}{suffix}).")
    for m in view["plans"]:
        lines.append(f"- {topic.get(m['question'],m['question'])} — {m['method']}: {m['reason']}")
    for entry in journal["entries"]:
        if entry.get("summary"):
            lines.append(f"- {entry['kind'].capitalize()}: {entry['summary']}")
    if not (view["baselines"] or leads or view["plans"]):
        lines.append("No baseline searches, leads or lookup plans were recorded.")
    lines += ["", "## Findings and limits", ""]
    for f in layer["findings"]:
        lines += [f"- **{topic[f['topic']]}** — {f['text']} Limit: {f['limits']} Sources: {', '.join(f['source_ids'])}."]
    for q in view["questions"]:
        if q["status"] != "ready":
            lines.append(f"- Open question: {q['question']} — {q['next']}")
    for d in view["decisions"]:
        answer = (d.get("response") or {}).get("answer") or "Awaiting a decision"
        lines.append(f"- Decision: {d['prompt']} — {answer}.")
    check = view["verification"]
    if check:
        lines.append(f"- Latest evaluation: {sum(r['status']=='pass' for r in check['results'])}/{len(check['results'])} recorded cases passed.")
        if check.get("paired_cases"):
            lines.append(f"- Paired reader checks: {check['baseline_correct']}/{check['paired_cases']} correct using connectors alone; {check['candidate_correct']}/{check['paired_cases']} using the draft.")
    lines += ["", "## Cited originals", ""]
    for source in layer["sources"]:
        lines.append(f"- {source['id']} · {source['title']} · {source['version']} · {source['locator']}")
    lines += ["", "## Where this should live", "", f"**{title}.** {why}", "",
              "## Customer handoff", "", "The reader guide and structured files are in raw/. Use the implementation comparison to choose a destination, an owner, and a reader test.", ""]
    return "\n".join(lines)
