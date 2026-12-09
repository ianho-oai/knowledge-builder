"""Search only the supplied reader pack. No access to the private run store is required."""
import argparse
import json
from pathlib import Path
import re


def tokens(text):
    return set(re.findall(r"\w+",text.casefold())) - {"a","an","the","of","is","to","for","in","and","what","which","how"}


def retrieve(pack, query):
    terms=tokens(query)
    ranked=[]
    for section in pack["sections"]:
        evidence=" ".join(f["statement"] for f in section["findings"])
        score=3*len(terms & tokens(section["question"]))+len(terms & tokens(evidence))
        if score:
            ranked.append((score,section))
    return [s for _,s in sorted(ranked,key=lambda pair:(-pair[0],pair[1]["id"]))[:5]]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pack",type=Path);p.add_argument("question")
    a=p.parse_args();matches=retrieve(json.loads(a.pack.read_text()),a.question)
    print(json.dumps({"sections":matches,"next":"Recheck original sources as the reader before answering."
                      if matches else "No matching guidance. Ask for a source or abstain."},indent=2))
