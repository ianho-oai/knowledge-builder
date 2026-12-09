"""Project an audience-checked reader pack into stable, searchable team topics."""
from urllib.parse import urlsplit


def web_link(value):
    try:
        url = urlsplit(value)
        return value if url.scheme == "https" and url.hostname and not url.username and not url.password else ""
    except ValueError:
        return ""


def reader_hub(run, revision, pack, preview):
    topics = []
    for section in pack["sections"]:
        sources = []
        for key, source in sorted(section["sources"].items()):
            sources.append({"id": key, "title": source["title"], "url": web_link(source["locator"]),
                            "version": source["version"]})
        findings = [{field: row[field] for field in ("statement", "limits", "freshness", "owner", "sources")}
                    for row in section["findings"]]
        topics.append({"id": "topic-" + section["id"], "title": section.get("topic", section["question"]),
                       "question": section["question"], "aliases": section.get("aliases", []),
                       "findings": findings, "sources": sources, "rules": section["rules"],
                       "steps": list(dict.fromkeys(m["instructions"] for m in section["methods"]))})
    return {"format": 1, "hub_id": run["id"], "revision": revision, "preview": preview,
            "partial": bool(pack["remaining_required"]), "title": pack["title"], "audience": pack["audience"],
            "owner": pack["owner"], "contribute_url": web_link(run.get("contribute_url", "")), "topics": topics}


def native_pages(hub):
    """Deterministic native page keys; link child IDs using the destination's actual returned URLs."""
    from hashlib import sha256

    entries = []
    def page(key, title, body):
        fingerprint = sha256((title + "\n" + body).encode()).hexdigest()
        entries.append({"key": key, "title": title, "body": body, "fingerprint": fingerprint})

    for topic in hub["topics"]:
        rows = [topic["question"]]
        positions = {s["id"]: i for i, s in enumerate(topic["sources"], 1)}
        for f in topic["findings"]:
            cite = ", ".join(str(positions[s]) for s in dict.fromkeys(f["sources"]))
            rows += [f["statement"] + " [" + cite + "]", "Scope and limits · " + f["limits"],
                     "When to recheck · " + f["freshness"], "Content owner · " + f["owner"]]
        rows += topic["steps"] + topic["rules"]
        for i, s in enumerate(topic["sources"], 1):
            rows.append(f'[{i}] {s["title"]} · {s["version"]}' + (" · " + s["url"] if s["url"] else ""))
        page(topic["id"], topic["title"], "\n\n".join(rows))
    topics = [t["title"] for t in hub["topics"]]
    page("home", hub["title"], "\n\n".join([
        "Private preview" if hub["preview"] else "Team knowledge hub",
        "For " + hub["audience"], "Search these topics in this collection or browse below.",
        *topics, "Suggest a correction to " + hub["owner"] + ". Include the topic and its current source.",
        hub["contribute_url"]]).strip())
    return entries


def sync_plan(hub, destination, previous, observed):
    """Compare a managed native page inventory with fresh live reads, without writing."""
    if previous and (previous["hub_id"] != hub["hub_id"] or previous["destination"] != destination
                     or previous["audience"] != hub["audience"]):
        raise ValueError("The saved delivery belongs to another hub, audience or destination.")
    old = previous["pages"] if previous else []
    by_key = {p["key"]: p for p in old}
    live = {p["native_id"]: p for p in observed}
    if (len(by_key) != len(old) or len({p["native_id"] for p in old}) != len(old)
            or len(live) != len(observed)):
        raise ValueError("Each managed page needs a unique key and native ID.")
    desired = {p["key"]: p for p in native_pages(hub)}
    result = []
    # Apply topics before refreshing navigation on the landing page.
    for key in sorted(set(by_key) | set(desired), key=lambda k: (k == "home", k)):
        stored, page = by_key.get(key), desired.get(key)
        if stored is None:
            result.append({"key":key, "action":"create", "fingerprint":page["fingerprint"]})
            continue
        native_id = stored["native_id"]
        read = live.get(native_id)
        action = "review"
        if read and read["state"] == "readable" and read["native_revision"] == stored["native_revision"]:
            if page is None:
                action = "withdraw"
            elif stored["fingerprint"] == page["fingerprint"]:
                action = "keep"
            else:
                action = "update"
        result.append({"key":key,"native_id":native_id,"action":action,
                       "fingerprint":page["fingerprint"] if page else None})
    return result
