"""Look up candidate findings in a staged SQLite search index.

Missing source IDs identify unresolvable citations in this snapshot, not live access.
"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

# Remove question framing while retaining domain terms, including negative terms.
STOP = set("a an the and or of to in on for with by at from how what which where when who do does is are should can i we my our their it as find get me tell please".split())


def lookup(index, question):
    words = dict.fromkeys(w for w in re.findall(r"[^\W_]+", question.casefold()) if w not in STOP)
    if not words:
        return []
    terms = ['"'+w+'"' for w in list(words)[:32]]
    query = " OR ".join(terms)
    sql = "SELECT id,topic,text,source_ids FROM search WHERE search MATCH ?"
    params = (query,)
    if len(terms) > 1:
        # Gate weak matches before the limit, without changing BM25 rank for survivors.
        placeholders = ",".join("(?)" for _ in terms)
        sql = f"""WITH terms(term) AS (VALUES {placeholders}),
                       supported(rowid) AS (
                           SELECT search.rowid FROM terms JOIN search ON search MATCH terms.term
                           GROUP BY search.rowid HAVING count(*) >= 2
                       )
                  {sql} AND search.rowid IN (SELECT rowid FROM supported)"""
        params = (*terms, query)
    with closing(sqlite3.connect(index.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        rows = db.execute(sql+" ORDER BY rank,id LIMIT 5", params)
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('finding_details', 'sources')"
        )}
        matches = []
        for id_, topic, text, source_ids in rows:
            detail = (db.execute("SELECT statement,limits FROM finding_details WHERE id=?", (id_,)).fetchone()
                      if "finding_details" in tables else None)
            ids = json.loads(source_ids)
            match = {"finding_id":id_, "topic":topic, "statement":detail[0] if detail else text,
                     "limits":detail[1] if detail else None, "source_ids":ids}
            if "sources" in tables:
                missing = [key for key in dict.fromkeys(ids)
                           if db.execute("SELECT 1 FROM sources WHERE id=?", (key,)).fetchone() is None]
                if missing:
                    match["missing_source_ids"] = missing
            matches.append(match)
        return matches


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("question")
    args=parser.parse_args()
    print(json.dumps(lookup(args.index,args.question),ensure_ascii=False,indent=2))
