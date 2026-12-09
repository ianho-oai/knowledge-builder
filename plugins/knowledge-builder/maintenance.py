"""Private incremental refresh state and operator checkpoints."""


def refresh(run, args, save_sources):
    streams = run.setdefault("refresh_streams", {})
    stream = args["stream"]
    old = streams.get(stream, {})
    binding = args["binding"]
    capability = run["capabilities"].get(binding)
    if not capability or (old and (old["binding"], old["scope"]) != (binding, args["scope"])):
        raise ValueError("Use the ID of a saved kb_capabilities record as binding. Reuse the stream only for the same binding and scope.")
    checkpoint_type = args.get("checkpoint_type", old.get("checkpoint_type"))
    if old.get("checkpoint_type") and checkpoint_type != old["checkpoint_type"]:
        raise ValueError("Use a new stream to change checkpoint types.")
    if args.get("previous") != old.get("cursor"):
        raise ValueError("The committed source cursor changed. Reopen refresh state.")
    complete = args["coverage"] == "complete"
    if complete and (not args.get("cursor") or capability["result"] != "available"
                     or capability["operation"].lower() not in ("read", "fetch")):
        raise ValueError("A complete scan needs a readable binding and a next cursor or watermark.")
    if not complete and "cursor" in args:
        raise ValueError("A partial or blocked scan cannot advance the cursor.")
    if args["coverage"] == "blocked" and args["sources"]:
        raise ValueError("Record individually confirmed changes in a partial scan.")

    changed = []
    withdrawn = []
    for source in args["sources"]:
        if source["binding"] != binding:
            raise ValueError("All changes must belong to the refresh stream's source binding.")
        prior = run["sources"].get(source["id"])
        if source["state"] in ("deleted", "revoked"):
            if not prior:
                raise ValueError("Only previously tracked sources can be withdrawn.")
            withdrawn.append(source["id"])
        if prior is None or any(source.get(k) != prior.get(k) for k in source.keys() - {"observed"}):
            changed.append(source)
    if len({source["id"] for source in args["sources"]}) != len(args["sources"]):
        raise ValueError("A refresh must contain at most one observation per source.")
    saved = save_sources(run, "sources", changed)["saved"]
    changed_ids = {source["id"] for source in changed}
    affected = {finding["question"] for finding in run["findings"].values()
                if changed_ids.intersection(finding["sources"])}
    affected.update(row["question"] for row in run["relationships"].values()
                    if changed_ids.intersection((row["from_source"], row["to_source"])))
    state = dict(old, binding=binding, scope=args["scope"], coverage=args["coverage"], receipt=args["receipt"],
                 changed=saved, affected_questions=sorted(affected))
    if complete:
        state["cursor"] = args["cursor"]
        if checkpoint_type:
            state["checkpoint_type"] = checkpoint_type
    streams[stream] = state
    return {"stream": stream, "coverage": state["coverage"], "saved": saved,
            "advanced": complete and args["cursor"] != old.get("cursor"), "withdrawn": len(withdrawn), "affected_questions": sorted(affected)}


def refresh_state(run, hidden):
    streams = run.get("refresh_streams", {})
    if not hidden:
        return streams
    result = {}
    for stream, entry in streams.items():
        record = {"coverage": entry["coverage"], "binding": entry["binding"]}
        capability = run["capabilities"][entry["binding"]]
        if capability["result"] == "available" and "cursor" in entry:
            record["cursor"] = entry["cursor"]
            if "checkpoint_type" in entry:
                record["checkpoint_type"] = entry["checkpoint_type"]
        result[stream] = record
    return result


def journal(run, hidden):
    """Return resumable operator state, without stale source details after revocation."""
    entries = sorted(run.get("journal", {}).values(), key=lambda entry: entry["revision"])
    if hidden:
        entries = [{key: entry[key] for key in ("revision", "at", "kind")} for entry in entries]
    return {"entries": entries, "latest": entries[-1] if entries else None,
            "streams": refresh_state(run, hidden)}
