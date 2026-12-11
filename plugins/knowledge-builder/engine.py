"""Private, local knowledge runs. All writes commit under one SQLite transaction."""
import contextlib
import datetime
import difflib
import getpass
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import uuid

from contract import RECORDS, TOOLS, check
from hub import reader_hub, native_pages, sync_plan
from layer import hosting_options, portable
from maintenance import journal, refresh, refresh_state


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


@contextlib.contextmanager
def database():
    home = Path(os.environ.get("KB_HOME", "~/.local/share/knowledge-builder")).expanduser()
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    mode = home.lstat()
    require(stat.S_ISDIR(mode.st_mode) and mode.st_uid == os.getuid() and mode.st_mode & 0o077 == 0,
            "Choose a private KB_HOME owned by your account (mode 0700).")
    path = home / "runs.sqlite3"
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        pass
    else:
        os.close(fd)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1,
            "The run store must be a private regular file.")
    db = sqlite3.connect(path, timeout=10)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
        yield db
        db.commit()
    finally:
        db.close()


def only_ids(records):
    result = {item["id"]: item for item in records}
    require(len(result) == len(records), "Each batch needs distinct IDs.")
    return result


def enabled(run, decision, seen=None):
    gate = decision.get("when")
    if not gate:
        return True
    seen = set() if seen is None else seen
    require(decision["id"] not in seen, "Question dependencies contain a cycle.")
    parent = run["decisions"].get(gate["decision"])
    require(parent is not None, "Unknown earlier decision.")
    answer = run["answers"].get(parent["id"], {})
    return (enabled(run, parent, seen | {decision["id"]}) and answer.get("outcome") == "answered"
            and answer.get("answer") == gate["answer"])


def active_decisions(run):
    return [d for d in run["decisions"].values() if enabled(run, d)]


def waits(run, decision):
    answer = run["answers"].get(decision["id"], {})
    if answer.get("outcome") != "answered":
        return True
    return any(c["label"] == answer["answer"] and c.get("action") == "hold" for c in decision["choices"])


def public_rule(run, decision):
    response = run["answers"].get(decision["id"], {})
    if response.get("outcome") != "answered" or response.get("note") or decision.get("reader_audience") != run["audience"]:
        return None
    if not all(source_allowed(run,key) for key in decision.get("sources",[])):
        return None
    return next((c.get("reader_instruction") for c in decision["choices"] if c["label"]==response["answer"]),None)


def source_allowed(run, key):
    source=run["sources"][key]
    capability=run["capabilities"][source["binding"]]
    return (source["state"]=="current" and source["audience"]==run["audience"] and
            capability["result"]=="available" and capability["operation"].lower() in ("fetch","read"))


def usable(run, finding):
    return finding["state"] == "reviewed" and all(source_allowed(run,key) for key in finding["sources"])


def plan_readable(run, plan):
    # Older plans lack explicit dependencies. Treat the topic's evidence as their scope.
    keys = plan.get("sources")
    if keys is None:
        question = plan["question"]
        keys = {s for f in run["findings"].values() if f["question"] == question for s in f["sources"]}
        for rel in run["relationships"].values():
            if rel["question"] == question:
                keys.update((rel["from_source"], rel["to_source"]))
        for decision in run["decisions"].values():
            if decision["question_id"] == question:
                keys.update(decision.get("sources", []))
        unavailable = {s for s in keys if not source_allowed(run,s)}
        if not unavailable:
            return True
        if any(run["sources"][s]["audience"] == run["audience"] for s in unavailable):
            return False
        return not any(unavailable.intersection(section["sources"]) for pack in run["packs"].values()
                       for section in pack["sections"] if section["id"] == question)
    return all(source_allowed(run, key) for key in keys)


def questions_status(run):
    result = []
    active = active_decisions(run)
    for question in run["questions"].values():
        q = question["id"]
        evidence = [row for row in run["findings"].values() if row["question"] == q]
        pending = [row for row in active if row["question_id"] == q and waits(run,row)]
        leads = sorted((row for row in run["leads"].values() if row["question"] == q and row["state"] == "open" and row.get("blocking",True)),
                       key=lambda row: (row["priority"], row["id"]))
        plans = [row for row in run["plans"].values() if row["question"] == q and row["audience"] == run["audience"] and plan_readable(run,row)]
        rulings = [d for d in active if d["question_id"]==q and not waits(run,d) and not public_rule(run,d)]
        uncovered = [d for d in rulings if not any(run.get("plan_inputs",{}).get(p["id"],{}).get(d["id"])==
                     digest(run["answers"][d["id"]]) for p in plans if p["method"]!="proposed_index")]
        has_gap = any(l["question"] == q and l["state"] == "blocked" and l.get("blocking",True) for l in run["leads"].values())
        if leads:
            status, action = "discover", "Check " + leads[0]["location"] + ". " + leads[0]["reason"]
        elif pending:
            status, action = "needs_input", pending[0]["waiting_on"]
        elif has_gap:
            status, action = "blocked", "Resolve the saved source gap or record the agreed narrower scope."
        elif any(f["state"] == "disputed" for f in evidence):
            status, action = "review", "Ask the named owner to resolve the conflicting evidence."
        elif not any(usable(run, f) for f in evidence):
            status, action = "discover", "Find primary evidence for this question and check it against its criterion."
        elif not plans:
            status, action = "design", "Save how a reader should answer this question and which source to trust."
        elif uncovered:
            status, action = "design", "Update the reader instructions with the owner's answer and link the decision ID."
        elif all(p["method"] == "proposed_index" for p in plans):
            status, action = "blocked", "Evaluate the proposed index or choose a working lookup method."
        else:
            status, action = "ready", "This section can be drafted with its sources."
        result.append({**question, "status": status, "next": action})
    return result


def validate_refs(run):
    def ref(group, key):
        require(key in run[group], f"Unknown {group} reference: {key}")
    for row in run["sources"].values():
        ref("capabilities", row["binding"])
    for group in ("leads", "plans", "findings", "cases","baselines"):
        for row in run[group].values():
            ref("questions", row["question"])
            for key in row.get("sources",row.get("source_ids",[])):
                ref("sources", key)
    for row in run["decisions"].values():
        ref("questions", row["question_id"])
        for key in row.get("sources", []):
            ref("sources", key)
        enabled(run, row)
    for row in run["relationships"].values():
        ref("questions", row["question"])
        ref("sources", row["from_source"])
        ref("sources", row["to_source"])
        require(row["from_source"] != row["to_source"], "A relationship must connect distinct sources.")
    keys = [(run["capabilities"][s["binding"]]["boundary"], run["capabilities"][s["binding"]]["provider"],
             s["native_id"]) for s in run["sources"].values()]
    require(len(keys) == len(set(keys)), "Reuse the original ID for a source at this boundary.")


def make_pack(run):
    statuses = questions_status(run)
    sections = []
    for q in statuses:
        if q["status"] != "ready":
            continue
        findings = sorted((f for f in run["findings"].values() if f["question"] == q["id"] and usable(run, f)),
                          key=lambda f: f["id"])
        decisions = [d for d in active_decisions(run) if d["question_id"]==q["id"]]
        source_ids = {key for f in findings for key in f["sources"]}
        source_ids.update(key for d in decisions for key in d.get("sources",[]) if source_allowed(run,key))
        methods = sorted((p for p in run["plans"].values() if p["question"] == q["id"] and
                          p["audience"] == run["audience"] and p["method"] != "proposed_index" and plan_readable(run,p)), key=lambda p: p["id"])
        source_ids.update(key for method in methods for key in method.get("sources", []))
        sources = {key: run["sources"][key] for key in source_ids}
        sections.append({"id": q["id"], "question": q["question"], "criterion": q["criterion"],
                         **{k:q[k] for k in ("topic","aliases") if k in q},
                         "findings": findings, "sources": sources, "methods": [
                             {k:v for k,v in m.items() if k!="decisions"} for m in methods],
                         "rules":[rule for d in decisions if (rule:=public_rule(run,d))]})
    require(sections, "No question has reviewed, audience-matched evidence and a working lookup method yet.")
    links = []
    for row in sorted(run["relationships"].values(), key=lambda row: row["id"]):
        source = run["sources"][row["from_source"]]
        target = run["sources"][row["to_source"]]
        section = next((s for s in sections if s["id"] == row["question"]), None)
        if (section and source["id"] in section["sources"] and target["id"] in section["sources"]
                and source["version"] == row["from_version"] and target["version"] == row["to_version"]):
            links.append({key: value for key, value in row.items() if key != "evidence"})
    return {"schema":1, "relationships":links, "title":run["title"], "tenant":run["tenant"], "audience":run["audience"],
            "owner":run["owner"], "sections":sorted(sections, key=lambda s:s["id"]),
            "remaining_required":sorted(q["id"] for q in statuses if q["required"] and q["status"] != "ready")}


def reader_text(pack):
    lines = ["# " + pack["title"], "", "For " + pack["audience"], ""]
    for s in pack["sections"]:
        lines.extend(["## " + s["question"], ""])
        for method in s["methods"]:
            lines.append(method["instructions"])
        lines.extend(s.get("rules",[]))
        for f in s["findings"]:
            lines.extend(["", f["statement"], "Limits: " + f["limits"], "Recheck: " + f["freshness"]])
            for source_id in f["sources"]:
                source = s["sources"][source_id]
                lines.append("Source: " + source["title"] + " · " + source["locator"] + " · " + source["version"])
        lines.append("")
    if pack["remaining_required"]:
        lines.append("Partial draft. Required questions remain open.")
    return "\n".join(lines).rstrip() + "\n"


def map_product(run):
    return {"title":"List of sources","kind":"source map","items":[
        {k:s[k] for k in ("id","title","locator","version","state","audience")} for s in run["sources"].values()],
            "coverage":list(run["capabilities"].values()),"open_leads":list(run["leads"].values())}


def redactions(run):
    hidden = {s["id"] for s in run["sources"].values() if s["state"] in ("revoked","deleted","unknown")
              or run["capabilities"][s["binding"]]["result"] in ("denied","unknown")}
    bindings = {run["sources"][k]["binding"] for k in hidden}
    questions = {f["question"] for f in run["findings"].values() if hidden.intersection(f["sources"])}
    questions.update(r["question"] for r in run["relationships"].values()
                     if hidden.intersection((r["from_source"], r["to_source"])))
    questions.update(d["question_id"] for d in run["decisions"].values() if hidden.intersection(d.get("sources",[])))
    return hidden, bindings, questions


def progress_summary(run, questions, decisions, *, stage, hidden, report):
    """Summarize what the reader can do with this run and who acts next."""
    def summary(label, actor=None, action=None, decision=None):
        return {"label": label, "actor": actor, "action": action, "decision": decision}

    if hidden:
        return summary("Source access needs a check", "codex", "Recheck access before using the draft.")
    required = {q["id"]: q["status"] for q in questions if q["required"]}
    for decision in decisions:
        if not decision["waiting"] or required.get(decision["question_id"]) != "needs_input":
            continue
        response = decision.get("response") or {}
        if response.get("outcome") == "referred":
            return summary("Waiting on another owner", "owner", "Record their answer when it arrives.", decision["id"])
        if response:
            return summary("Decision paused", "owner", "Reopen the decision when you have an answer.", decision["id"])
        operator_owns = decision["owner"].casefold() == run["owner"].casefold()
        if operator_owns:
            return summary("Needs your input", "you", "Answer to continue this topic.", decision["id"])
        return summary("Waiting on " + decision["owner"], "owner", "Record their answer to continue.", decision["id"])

    if run["released"] and run["candidate"] in (None, run["released"]):
        released = run["released"]
        delivered = any(item["status"] == "delivered" and item["candidate"] == released
                        for item in run.get("deliveries", {}).values())
        return summary("Delivered" if delivered else "Published locally")
    if "blocked" in required.values():
        return summary("Blocked", "codex", "Resolve the source or lookup gap.")
    if run["candidate"]:
        if run["goal"] == "draft":
            if any(status != "ready" for status in required.values()):
                return summary("Partial draft ready", "codex", "Check the remaining required topics.")
            return summary("Draft ready")
        if run["candidate"] in run["verified"]:
            if run.get("approvals", {}).get(run["candidate"]):
                return summary("Release approved", "codex", "Continue the approved release in chat.")
            return summary("Approval needed", "you", "Review the audience and destination before releasing.")
        if report:
            return summary("Verification incomplete", "codex", "Review the missed checks and retest.")
        return summary("Ready for verification", "codex", "Check the draft against the reader questions.")
    if stage == "Source map":
        open_lead = any(lead["state"] == "open" for lead in run["leads"].values())
        return summary("Checking sources", "codex", "Check the remaining leads.") if open_lead else summary("Source map ready")
    if stage == "Draft":
        return summary("Ready to build", "codex", "Build the draft from the ready topics.")
    return summary("Checking sources", "codex", "Open the originals and check access.")


def snapshot(run):
    questions = questions_status(run)
    pending = [{**d,"response":run["answers"].get(d["id"]),"waiting":waits(run,d)} for d in active_decisions(run)]
    ready = sum(q["status"] == "ready" for q in questions)
    report = next((r for r in reversed(run["reports"]) if r["candidate"] == run["candidate"]), None)
    if run["released"]:
        stage, action = "Published", "Open the released guide or check its sources for changes."
    elif run["candidate"]:
        verified = run["candidate"] in run["verified"]
        stage, action = ("Verified","The verified draft is ready for the agreed destination.") if verified else (
            "Verify", "Test this exact draft with the agreed reader questions.")
        if report and not report["passed"]:
            action = "Review the incomplete verification report, fix the missed cases and retest."
    elif run["goal"] == "map" and run["sources"]:
        stage, action = "Source map", "Inspect the source list and report remaining gaps."
    elif ready:
        stage, action = "Draft", f"Build the {ready} ready section(s). Other questions can remain open."
    else:
        stage = "Discovery" if run["capabilities"] else "Check access"
        action = next((q["next"] for q in questions), "Check which sources you can read.")
        if not run["capabilities"]:
            action = "Test a search and a read in an authorized source."
    hidden, bindings, hidden_questions = redactions(run)
    source_map = map_product(run)
    source_map["items"] = [s for s in source_map["items"] if s["id"] not in hidden]
    source_map["coverage"] = [c for c in source_map["coverage"] if c["id"] not in bindings]
    source_map["open_leads"] = [l for l in source_map["open_leads"] if l["question"] not in hidden_questions]
    if hidden:
        action = "Recheck source access before using affected findings."
    visible_questions = [q for q in questions if q["id"] not in hidden_questions]
    visible_decisions = [d for d in pending if d["question_id"] not in hidden_questions]
    progress = progress_summary(run, visible_questions, visible_decisions, stage=stage, hidden=hidden, report=report)
    return {k:run[k] for k in ("id","title","tenant","audience","owner","scope","destination","goal",
            "revision","updated","candidate","released")} | {
        "stage":stage,"next":action,"progress":progress,"questions":visible_questions,
        "decisions":visible_decisions,"source_map":source_map,
        "findings":sorted((f for f in run["findings"].values() if f["question"] not in hidden_questions),
                          key=lambda f:run.get("finding_order",{}).get(f["id"],0)),
        "plans":[p for p in run["plans"].values() if p["question"] not in hidden_questions],
        "baselines":[b for b in run["baselines"].values() if b["question"] not in hidden_questions
                     and not hidden.intersection(b.get("source_ids",[]))],
        "cases":[{k:c[k] for k in ("id","question","kind","required")} for c in run["cases"].values()
                 if c["question"] not in hidden_questions],
        "verification":None if hidden else report,
        "approval":run.get("approvals",{}).get(run["candidate"]),
        "deliveries":[{"candidate":d["candidate"],"status":("needs withdrawal check" if
                        d["status"]=="delivered" and d["candidate"]!=run["released"] else d["status"]),
                        "destination":run["destination"]} for d in run.get("deliveries",{}).values()],
        "revisions":[key for key in run.get("build_order",[]) if key not in run["invalid"]],
        "relationships":[row for row in run["relationships"].values()
                         if row["question"] not in hidden_questions],
        "checkpoint":journal(run, hidden)["latest"],
        "candidate_text":reader_text(run["packs"][run["candidate"]]) if run["candidate"] and
            all(plan_readable(run,m) for s in run["packs"][run["candidate"]]["sections"] for m in s["methods"]) else None}


def valid_pack(run, key):
    require(key in run["packs"], "Unknown candidate.")
    require(key not in run["invalid"], "This revision was superseded or withdrawn; rebuild from current evidence.")
    pack = run["packs"][key]
    require(all(plan_readable(run, method) for section in pack["sections"] for method in section["methods"]),
            "A lookup instruction depends on unavailable evidence. Revise the plan and rebuild.")
    return pack


def record(run, group, items):
    records = only_ids(items)
    changed = {k:v for k,v in records.items() if run[group].get(k) != v}
    if group=="plans":
        for key,p in records.items():
            inputs={}
            for d_id in p.get("decisions",[]):
                d=run["decisions"].get(d_id)
                require(d and d["question_id"]==p["question"] and enabled(run,d) and not waits(run,d),
                        "Link only resolved decisions for this question.")
                inputs[d_id]=digest(run["answers"][d_id])
            previous=run.setdefault("plan_inputs",{}).get(key,{})
            if inputs!=previous:
                changed[key]=p
            run["plan_inputs"][key]=inputs
    if not changed:
        return {"saved":0}
    if group == "sources":
        for key,s in changed.items():
            prior = run[group].get(key)
            if prior:
                require((prior["native_id"],prior["binding"]) == (s["native_id"],s["binding"]),
                        "A source ID cannot be reassigned.")
                for f in run["findings"].values():
                    if key in f["sources"]:
                        f["state"] = "observed"
    if group == "decisions":
        for key in changed:
            clear_answers(run, key)
    if group == "capabilities":
        affected_sources = {s["id"] for s in run["sources"].values() if s["binding"] in changed}
        for f in run["findings"].values():
            if affected_sources.intersection(f["sources"]):
                f["state"] = "observed"
    old_records = [run[group][key] for key in changed if key in run[group]]
    if group == "findings":
        run.setdefault("finding_order",{}).update({key:run["revision"]+1 for key in changed})
    run[group].update(changed)
    validate_refs(run)
    # A change in a consulted record can affect cross-question conclusions.
    # Keep snapshots for audit; require new verification before serving them.
    touched = set()
    for item in [*changed.values(),*old_records]:
        touched.add(item["id"] if group=="questions" else item.get("question",item.get("question_id",item["id"])))
    for key, pack in run["packs"].items():
        for section in pack["sections"]:
            referenced = section["sources"]
            source_impact = group == "sources" and bool(changed.keys() & referenced.keys())
            binding_impact = group == "capabilities" and any(s["binding"] in changed for s in referenced.values())
            new_requirement = group=="questions" and any(q["required"] for q in changed.values())
            if new_requirement or source_impact or binding_impact or section["id"] in touched:
                run["invalid"] = sorted(set(run["invalid"]) | {key})
                break
    run["candidate"] = None
    if run["released"] in run["invalid"]:
        run["released"] = None
    return {"saved":len(changed)}


def clear_answers(run, key):
    affected = {key}
    while True:
        more = {d["id"] for d in run["decisions"].values() if d.get("when",{}).get("decision") in affected}
        if more <= affected:
            break
        affected.update(more)
    for k in affected:
        run["answers"].pop(k,None)


def invalidate(run, questions):
    impacted = {key for key,pack in run["packs"].items() if
                any(s["id"] in questions for s in pack["sections"])}
    run["invalid"] = sorted(impacted | set(run["invalid"]))
    run["candidate"] = None
    if run["released"] in impacted:
        run["released"] = None


def mutate(run, tool, a):
    group = tool.removeprefix("kb_")
    if tool == "kb_refresh_apply":
        return refresh(run, a, record)
    if tool == "kb_self_test":
        valid_pack(run, a["candidate"])
        receipt = {k:a[k] for k in ("test_id","query","outcome","observation","artifact")}
        tests = run.setdefault("self_tests",{}).setdefault(a["candidate"],{})
        tests[a["test_id"]] = receipt
        return {"self_test":receipt}
    if tool == "kb_checkpoint":
        rev = run["revision"] + 1
        entry = {k: v for k, v in a.items() if k not in ("run", "expected_revision")}
        entry.update(revision=rev, at=now())
        run.setdefault("journal", {})[str(rev)] = entry
        return {"checkpoint": entry}
    if group in RECORDS:
        return record(run, group, a["items"])
    if tool == "kb_respond":
        d = run["decisions"].get(a["decision"])
        require(d and enabled(run,d), "This question is no longer open in the current branch.")
        affected = {d["question_id"]}
        old_active = {item["id"]:item["question_id"] for item in active_decisions(run)}
        old_answers = dict(run["answers"])
        clear_answers(run, d["id"])
        run["answers"][d["id"]] = {k:a[k] for k in ("answer","outcome","note") if k in a} | {
            "recorded_by":getpass.getuser(),"at":now()}
        new_active = {item["id"]:item["question_id"] for item in active_decisions(run)}
        affected.update(run["decisions"][key]["question_id"] for key in old_answers.keys()-run["answers"].keys())
        affected.update(run["decisions"][key]["question_id"] for key in old_active.keys() ^ new_active.keys())
        invalidate(run, affected)
        return {"question":d["id"],"answer":a["answer"],"outcome":a["outcome"]}
    if tool == "kb_build":
        require(run["goal"] != "map", "This run ends at a source map.")
        pack = make_pack(run)
        # Bind the evidence, decisions and verification contract to the revision.
        contract = {k:run[k] for k in ("answers","decisions","cases","questions")}
        key = digest([pack,contract,run["generation"]])
        previous = run["candidate"] or next((k for k in reversed(run.get("build_order",[])) if k not in run["invalid"]),None)
        run["candidate"] = key
        run["packs"][key] = pack
        if key not in run.setdefault("build_order",[]):
            run["build_order"].append(key)
        before = reader_text(run["packs"][previous]) if previous else ""
        diff = "\n".join(difflib.unified_diff(before.splitlines(),reader_text(pack).splitlines(),
                                               fromfile="previous",tofile="candidate",lineterm=""))
        return {"candidate":key,"diff":diff,"markdown":reader_text(pack)}
    if tool == "kb_verify":
        key = a["candidate"]
        valid_pack(run,key)
        require(key == run["candidate"],"The candidate changed.")
        require(not run["packs"][key]["remaining_required"],"Required questions remain open.")
        required = {c["id"] for c in run["cases"].values() if c["required"]}
        require(required and any(c["kind"]=="access" and c["required"] for c in run["cases"].values()),
                "Define required reader and access cases before building.")
        require(any(c["id"] in required and c["kind"] in ("answer","abstention") for c in run["cases"].values()),
                "Include a required reader answer or abstention case.")
        require(all(any(c["question"]==q["id"] and c["kind"] in ("answer","abstention") and c["required"]
                        for c in run["cases"].values()) for q in run["questions"].values() if q["required"]),
                "Each required question needs its own answer or abstention case.")
        results = {r["case"]:r for r in a["results"]}
        require(len(results)==len(a["results"]) and set(results)<=run["cases"].keys(),"Invalid or duplicate case results.")
        scored = [r for r in results.values() if "baseline_correct" in r and "cited_correct" in r]
        failed_access = any(run["cases"][k]["kind"]=="access" and r["status"]=="fail" for k,r in results.items())
        passed = required <= results.keys() and all(results[k]["status"]=="pass" for k in required) and not failed_access
        receipt = {"candidate":key,"reviewer":a["reviewer"],"runtime":a["runtime"],"receipt":a["receipt"],
                   "results":a["results"],"passed":passed,"at":now(),"paired_cases":len(scored),
                   "baseline_correct":sum(r["baseline_correct"] for r in scored),
                   "candidate_correct":sum(r["cited_correct"] for r in scored)}
        run["reports"].append(receipt)
        if passed:
            run["verified"][key] = receipt
        else:
            run["verified"].pop(key,None)
            run.get("approvals",{}).pop(key,None)
            if run["released"]==key:
                run["released"]=None
        return receipt
    if tool == "kb_approve_release":
        key = a["candidate"]
        valid_pack(run,key)
        require(run["goal"]=="release" and key in run["verified"],"Verify this release first.")
        require(a["destination"]==run["destination"],"The agreed destination changed.")
        approval = {"candidate":key,"destination":a["destination"],"audience":run["audience"],
                    "actor":getpass.getuser(),"at":now(),"id":uuid.uuid4().hex}
        run.setdefault("approvals",{})[key] = approval
        return approval
    if tool in ("kb_publish","kb_rollback"):
        key = a["candidate"]
        valid_pack(run,key)
        require(run["goal"]=="release" and key in run["verified"],"An authorized release run and verified candidate are required.")
        approval = run.get("approvals",{}).get(key)
        require(approval and a["authorization"]==approval["id"],"A local operator must approve this exact release using the operator CLI.")
        if tool == "kb_publish":
            require(key==run["candidate"],"Select the current candidate.")
        else:
            require(any(r["candidate"]==key for r in run["releases"]),"Select a previously published revision.")
        run["released"] = key
        receipt = {"candidate":key,"authorization":a["authorization"],"at":now(),
                   "location":"private local store","actor":getpass.getuser()}
        run["releases"].append(receipt)
        run["approvals"].pop(key,None)
        return receipt
    if tool == "kb_delivery":
        key=a["candidate"]
        require(a["destination"]==run["destination"],"Record the bound native destination.")
        require(key in run["packs"],"Unknown delivered candidate.")
        if a["status"]=="delivered":
            require(key==run["released"],"Publish locally and verify the destination readback first.")
        else:
            require(key in run.get("deliveries",{}),"No previous delivery to withdraw.")
        receipt={k:a[k] for k in ("candidate","destination","status","native_revision","reader_check")}
        run.setdefault("deliveries",{})[key]=receipt
        return receipt
    if tool == "kb_withdraw":
        previous = run["released"]
        require(previous,"No released pack is active.")
        run["released"]=None
        run.get("approvals",{}).pop(previous,None)
        return {"withdrawn":previous,"reason":a["reason"]}
    raise ValueError("Unknown operation.")


def execute(tool, args):
    require(tool in TOOLS, "Unknown tool.")
    check(TOOLS[tool][1],args)
    if tool == "kb_demo":
        from scripts.demo import seed
        return seed(args["scenario"])
    with database() as db:
        db.execute("BEGIN" if TOOLS[tool][2] else "BEGIN IMMEDIATE")
        if tool == "kb_runs":
            rows = [json.loads(row[0]) for row in db.execute("SELECT data FROM runs ORDER BY rowid DESC")]
            return {"runs":[{k:r[k] for k in ("id","title","tenant","revision","updated")} for r in rows]}
        if tool == "kb_create":
            run = dict(args)
            run.update({key:{} for key in RECORDS})
            run["questions"] = only_ids(args["questions"])
            run.update(id=uuid.uuid4().hex,revision=1,updated=now(),schema=1,answers={},packs={},candidate=None,
                       released=None,verified={},invalid=[],reports=[],releases=[],events=[],requests={},generation=0)
            db.execute("INSERT INTO runs VALUES (?,?)",(run["id"],canonical(run)))
            return snapshot(run)
        row = db.execute("SELECT data FROM runs WHERE id=?",(args["run"],)).fetchone()
        require(row,"Run unavailable in this local store.")
        run = json.loads(row[0])
        require(run["schema"]==1,"This store requires a compatible plugin version.")
        for group in RECORDS:
            run.setdefault(group, {})
        if tool in ("kb_refresh_state", "kb_journal"):
            hidden = redactions(run)[0]
            if tool == "kb_refresh_state":
                return {"run": run["id"], "revision": run["revision"], "streams": refresh_state(run, hidden),
                        "sources": [s for s in run["sources"].values() if s["id"] not in hidden]}
            return journal(run, hidden)
        if tool == "kb_get":
            return snapshot(run)
        if tool == "kb_handoff":
            from architecture import figure, insert_figure
            from handoff import recommend, report
            from brief import default_brief, render
            key = run["candidate"] or run["released"]
            view = snapshot(run)
            if key:
                pack = valid_pack(run,key)
                layer, guide = portable(run,key,pack), reader_text(pack)
            else:
                layer = {"schema":1,"revision":f"discovery-{run['revision']}","title":run["title"],
                         "audience":run["audience"],"verification":"unverified","published":False,
                         "topics":[],"sources":[],"findings":[],"relationships":[],
                         "remaining_required":[q["id"] for q in view["questions"] if q["required"]]}
                guide = "No reader-ready topics in this revision. See the discovery report.\n"
            connectors = {}
            for c in run["capabilities"].values():
                connectors.setdefault(c["provider"],set()).add(c["operation"]+" "+c["result"])
            from deployment import deployment_note, link_plan
            plan = args.get("deployment")
            placement = recommend(view, layer)
            svg, caption = figure(layer, plan["options"][0]["name"] if plan else placement[0])
            detail = report(view, layer, connectors, journal(run, redactions(run)[0]))
            if key and not redactions(run)[0]:
                tests = run.get("self_tests",{}).get(key,{}).values()
                if tests:
                    detail += "\n## Operator staging checks\n\n" + "\n".join(
                        f"- **{t['outcome']}** · {t['query']} — {t['observation']} ({t['artifact']})" for t in tests
                    ) + "\n"
            short = render(default_brief(view, layer, connectors, placement), layer)
            return {"run":run["id"],"revision":run["revision"],"report":link_plan(insert_figure(detail, caption),plan,False),
                    "summary":link_plan(insert_figure(short, caption),plan,True), "architecture_svg":svg, "coverage":view["source_map"]["coverage"],
                    "deployment":plan,"deployment_notes":deployment_note(layer,view["source_map"]["coverage"],plan),
                    "layer":layer,"guide":guide}
        if tool == "kb_history":
            if redactions(run)[0]:
                return {"events":[{k:e[k] for k in ("action","at","revision")} for e in run["events"]],
                        "reports":[],"releases":[]}
            return {"events":run["events"],"reports":run["reports"],"releases":run["releases"],
                    "deliveries":list(run.get("deliveries",{}).values())}
        if tool in ("kb_read", "kb_hub", "kb_hub_sync_plan", "kb_data", "kb_host_options"):
            key = args.get("candidate") or run["released"]
            require(key,"No active release. Request a particular candidate to evaluate a draft.")
            pack = valid_pack(run,key)
            if tool in ("kb_data", "kb_host_options"):
                layer = portable(run, key, pack)
                if tool == "kb_data":
                    return layer
                from handoff import recommend
                view = snapshot(run)
                options = hosting_options(layer, view["source_map"]["coverage"], run["goal"], run["destination"])
                choice, reason = recommend(view, layer)
                if args.get("deployment"):
                    from deployment import validate_plan
                    validate_plan(args["deployment"])
                    comparison = args["deployment"]["options"]
                    options["comparison"] = comparison
                    options["environment"] = args["deployment"]["environment"]
                    choice, reason = comparison[0]["name"], comparison[0]["fit"]
                options["reader_destination"] = {"recommendation":choice,"reason":reason}
                return options
            if tool != "kb_read":
                hub = reader_hub(run,key,pack,"candidate" in args)
                if tool == "kb_hub_sync_plan":
                    return {"revision":key,"preview":hub["preview"],"operations":sync_plan(
                        hub,args["destination"],args.get("previous"),args["observed"])}
                return {"hub":hub,"pages":native_pages(hub)}
            return {"candidate":key,"published":key==run["released"],"pack":pack,"markdown":reader_text(pack)}
        if tool == "kb_diff":
            left=reader_text(valid_pack(run,args["older"])).splitlines()
            right=reader_text(valid_pack(run,args["newer"])).splitlines()
            return {"diff":"\n".join(difflib.unified_diff(left,right,fromfile=args["older"],tofile=args["newer"],lineterm=""))}
        request_id = args.get("request_id")
        fingerprint = digest({k:v for k,v in args.items() if k!="expected_revision"})
        if request_id and request_id in run["requests"]:
            prior = run["requests"][request_id]
            require(prior["fingerprint"]==fingerprint,"This request ID was used for a different answer.")
            return prior["receipt"]
        require(args["expected_revision"]==run["revision"],"The run changed. Reopen it before saving.")
        before = set(run["invalid"])
        result = mutate(run,tool,args)
        if set(run["invalid"]) != before or (tool in {"kb_"+s for s in RECORDS} and result.get("saved")) or tool=="kb_respond" or (tool=="kb_refresh_apply" and result["saved"]):
            run["generation"] += 1
        run["revision"] += 1
        run["updated"] = now()
        receipt = {"run":run["id"],"revision":run["revision"],**result}
        run["events"].append({"action":tool,"revision":run["revision"],"at":run["updated"],
                              "details":args.get("items",[]) if tool=="kb_questions" else
                              {k:args[k] for k in ("decision","answer","note","outcome","reason","candidate","stream","coverage","kind") if k in args}})
        if request_id:
            run["requests"][request_id] = {"receipt":receipt,"fingerprint":fingerprint}
        db.execute("UPDATE runs SET data=? WHERE id=?",(canonical(run),run["id"]))
        return receipt
