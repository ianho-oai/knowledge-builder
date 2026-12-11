"""Portable reviewed knowledge data and hosting recommendations."""


def portable(run, revision, pack):
    sources = {}
    findings = []
    topics = []
    for section in pack["sections"]:
        sources.update({key: {field: value[field] for field in
                        ("id", "title", "locator", "version", "observed")}
                        for key, value in section["sources"].items()})
        findings.extend({"id": row["id"], "topic": section["id"], "text": row["statement"],
                         "owner": row["owner"], "limits": row["limits"], "freshness": row["freshness"],
                         "source_ids": row["sources"]} for row in section["findings"])
        topics.append({"id": section["id"], "title": section.get("topic", section["question"]),
                       "question": section["question"], "aliases": section.get("aliases", []),
                       "lookup": [row["instructions"] for row in section["methods"]],
                       "rules": section.get("rules", [])})
    report = next((item for item in reversed(run["reports"]) if item["candidate"] == revision), None)
    verification = "unverified" if report is None else "verified" if report["passed"] else "incomplete"
    return {"schema": 1, "revision": revision, "verification": verification, "title": pack["title"], "audience": pack["audience"],
            "published": revision == run["released"], "topics": topics,
            "sources": list(sources.values()), "findings": findings,
            "relationships": pack.get("relationships", []),
            "remaining_required": pack["remaining_required"]}


def hosting_options(layer, capabilities, goal, destination):
    size = len(layer["topics"])
    sources = len(layer["sources"])
    # This is a sizing heuristic. Measured retrieval and existing access take precedence.
    options = [
        {"id": "local", "destination": "Private local files or SQLite",
         "evidence": "Available on this executor. Single operating-system identity.",
         "fit": "A small collection, private review or local search."},
        {"id": "native", "destination": "Existing team wiki, drive or repository",
         "evidence": "Requires a named destination and observed publish/read permission.",
         "fit": "Teams that already manage access and history in that service."},
        {"id": "managed", "destination": "Managed database or search service",
         "evidence": "Requires a supported provider, funding, access checks and deletion handling.",
         "fit": "Larger or dynamic corpora with verified search and permission needs."},
    ]
    verified_writes = [{
        "provider": row["provider"], "boundary": row["boundary"],
        "object_type": row["object_type"], "operation": row["operation"],
        "observation": row["observation"],
    } for row in capabilities if row["result"] == "available"
        and row["operation"].lower() in ("write", "publish", "deploy", "provision")]
    next_action = ("Review the selected release destination, intended audience and exact authorization."
                   if goal == "release" else
                   "Keep this draft private. If the user wants to share it, agree where each reader will have access.")
    return {"topics": size, "sources": sources, "recorded_destination": destination,
            "suggested_start": "local" if size <= 30 and sources <= 100 else "native",
            "options": options, "observed_destination_writes": verified_writes,
            "sizing_basis": "The suggested start estimates local staging size. Confirm shared deployment against the recorded environment and reader tasks.",
            "access_check": "Confirm each intended reader's access to the original sources at the chosen destination.",
            "next": next_action}
