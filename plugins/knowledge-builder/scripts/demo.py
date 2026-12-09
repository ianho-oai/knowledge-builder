"""Create a clearly labeled fictional run in the local operator's Knowledge Builder store."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import execute


def seed(scenario, goal="draft"):
    engineering = scenario == "payments"
    title = "Sample · Payments API retirement" if engineering else "Sample · Travel policy"
    question = ("Which integrations could break when we retire version 1?" if engineering
                else "Who approves a rail ticket for a domestic business trip?")
    audience = "Example service owners" if engineering else "Example employees"
    run=execute("kb_create",{"title":title,"tenant":"Fictional example","audience":audience,
                "owner":"Example operator","scope":"Synthetic examples only","goal":goal,
                "destination":"Private example store","questions":[{"id":"impact" if engineering else "travel",
                "question":question,"criterion":"Support the answer with current, audience-appropriate evidence and describe its limits.",
                "required":True}]})
    rid=run["id"]
    q=run["questions"][0]["id"]
    def save(name,items):
        revision=execute("kb_get",{"run":rid})["revision"]
        return execute("kb_"+name,{"run":rid,"expected_revision":revision,"items":items})
    provider="GitHub-style repository" if engineering else "SharePoint-style policy library"
    save("capabilities",[{"id":"primary-read","provider":provider,"boundary":"Synthetic workspace",
                          "object_type":"configuration" if engineering else "page","operation":"fetch","result":"available",
                          "observation":"Simulated successful read for this example only."}])
    title="Integration settings" if engineering else "Domestic travel policy"
    save("sources",[{"id":"primary","binding":"primary-read","native_id":"sample-01","title":title,
                     "locator":"example/settings.txt" if engineering else "example/domestic-travel.md",
                     "state":"current","version":"sample-v1","observed":"Fixture generation","audience":audience}])
    statement=("Atlas Checkout, Beacon Billing and Cedar Pay still name v1 in their settings." if engineering
               else "For a domestic rail ticket, the employee's line manager approves the booking.")
    save("findings",[{"id":"finding","question":q,"statement":statement,"limits":(
                      "No request logs are available. Recent use is unknown." if engineering else
                      "International travel and exceptions require a separate policy lookup."),
                      "owner":"Sample domain owner","freshness":"Check the current revision before answering.",
                      "state":"reviewed","sources":["primary"]}])
    save("plans",[{"id":"procedure","question":q,"method":"federated" if engineering else "pointer",
                   "reason":"The sample sources can answer the bounded question directly.",
                   "instructions":("Check configuration and recent use separately. Identify unresolved usage explicitly."
                                   if engineering else "Read the domestic travel policy. Confirm the trip is within its scope."),
                   "audience":audience,"owner":"Sample domain owner"}])
    if engineering:
        save("decisions",[{"id":"definition","question_id":q,"prompt":"Who should we include in the impact list?",
            "owner":"Example service owner","reason":"Settings show configuration. Active use requires request logs.",
            "waiting_on":"Choose the definition of affected; source mapping can continue.",
            "reader_audience":audience,
            "choices":[{"label":"Configured integrations","effect":"Draft from the three settings files.",
                        "reader_instruction":"Include integrations configured for v1. An account's recent use is outside this list."},
                       {"label":"Configured and recently active","effect":"Show both types of evidence separately.",
                        "reader_instruction":"Report configured integrations and actual v1 usage in separate groups."}]},
            {"id":"missing-logs","question_id":q,"prompt":"What should we do while request logs are unavailable?",
             "owner":"Example service owner","reason":"Recent usage cannot be verified from settings.",
             "waiting_on":"Decide whether a limited draft is useful.",
             "when":{"decision":"definition","answer":"Configured and recently active"},
             "reader_audience":audience,
             "choices":[{"label":"Draft with recent use marked unknown","effect":"Keep the limitation in the draft.",
                         "reader_instruction":"Label recent usage unknown until an authorized request log is available."},
                        {"label":"Wait for the usage report","effect":"Pause this section until the owner supplies evidence.",
                         "action":"hold"}]}])
    save("cases",[{"id":"answer-test","question":q,"kind":"answer","required":True,
                   "expectation":"Answer the question and cite the authorized original."},
                  {"id":"access-test","question":q,"kind":"access","required":True,
                   "expectation":"A reader denied the source cannot see its confidential contents or identifiers."}])
    return execute("kb_get",{"run":rid})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario",choices=("payments","travel"))
    result=seed(parser.parse_args().scenario)
    print(f"Created {result['title']}\nRun {result['id']}\nOpen Knowledge Builder and select this run.")
