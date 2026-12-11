"""Tool contracts shared by MCP, CLI, validation and the workflow skills."""
import re

TEXT = {"type": "string", "minLength": 1}
ID = {**TEXT, "pattern": "^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}$"}
NUMBER = {"type": "number", "minimum": 0}
REV = {"type": "integer", "minimum": 1}


def one(*items):
    return {"type": "string", "enum": list(items)}


def array(items, minimum=0):
    return {"type": "array", "items": items, "minItems": minimum, "maxItems": 500}


def obj(required=None, optional=None):
    required = required or {}
    return {"type": "object", "properties": {**required, **(optional or {})},
            "required": list(required), "additionalProperties": False}


def check(schema, value, path="arguments"):
    kind = schema["type"]
    matches = {"object": type(value) is dict, "array": type(value) is list,
               "string": type(value) is str, "integer": type(value) is int,
               "number": type(value) in (int, float), "boolean": type(value) is bool}
    if not matches[kind]:
        raise ValueError(f"{path} must be {kind}")
    if kind == "object":
        fields = schema["properties"]
        missing = set(schema["required"]) - value.keys()
        extra = value.keys() - fields.keys()
        if missing or extra:
            raise ValueError(f"{path}: missing {sorted(missing)}, unexpected {sorted(extra)}")
        for key, val in value.items():
            check(fields[key], val, f"{path}.{key}")
    elif kind == "array":
        if not schema["minItems"] <= len(value) <= schema["maxItems"]:
            raise ValueError(f"{path}: incorrect number of entries")
        for item in value:
            check(schema["items"], item, path)
    elif kind == "string":
        if not value.strip() or len(value) > schema.get("maxLength", 16000):
            raise ValueError(f"{path}: supply concise, nonempty text")
        if "enum" in schema and value not in schema["enum"]:
            raise ValueError(f"{path}: choose from {schema['enum']}")
        if "pattern" in schema and not re.fullmatch(schema["pattern"], value):
            raise ValueError(f"{path}: invalid identifier")
    elif "minimum" in schema and value < schema["minimum"]:
        raise ValueError(f"{path}: value too small")


def rows(item, low, high):
    return {**array(item, low), "maxItems": high}

LINE = {**TEXT, "maxLength": 350}
ENV = obj({"surface":LINE, "status":one("observed","documented","unknown","blocked"), "evidence":LINE})
OPTION = obj({"name":LINE, "kind":one("source","wiki","database","search","local"),
              "fit":LINE, "tradeoff":LINE, "requires":LINE})
DEPLOYMENT = obj({"environment":rows(ENV,1,12), "structure":rows(LINE,1,3), "options":rows(OPTION,1,3),
              "steps":rows(LINE,1,5), "checks":rows(LINE,1,4),
              "skills":rows(LINE,0,20), "tools":rows(LINE,0,24), "artifacts":rows(LINE,0,16)})


CAPABILITY = obj({"id": ID, "provider": TEXT, "boundary": TEXT, "object_type": TEXT,
                  "operation": TEXT, "result": one("available","denied","partial","unknown"), "observation": TEXT})
LEAD = obj({"id": ID, "question": ID, "location": TEXT, "reason": TEXT,
            "state": one("open","inspected","blocked","excluded"), "priority": REV}, {"cursor": TEXT, "blocking":{"type":"boolean"}})
SOURCE = obj({"id": ID,"binding": ID,"native_id": TEXT,"title": TEXT,"locator": TEXT,
              "version": TEXT,"observed": TEXT,"state": one("current","changed","revoked","deleted","unknown"),
              "audience": TEXT})
FINDING = obj({"id": ID,"question": ID,"statement": TEXT,"limits": TEXT,"sources": array(ID,1),
               "owner": TEXT,"state": one("observed","reviewed","disputed"),"freshness": TEXT})
QUESTION = obj({"id": ID,"question": TEXT,"criterion": TEXT,"required": {"type":"boolean"}}, {"topic":TEXT,"aliases":array(TEXT)})
PLAN = obj({"id": ID,"question": ID,"method": one("pointer","federated","curated","existing_index","proposed_index"),
            "reason": TEXT,"instructions": TEXT,"owner": TEXT,"audience": TEXT},{"sources":array(ID,1),"decisions":array(ID), "placement":obj({"target":one("wiki","database","search","source"),"reason":TEXT})})
CHOICE = obj({"label": TEXT,"effect": TEXT},{"action":one("continue","hold"),"reader_instruction":TEXT})
DECISION = obj({"id": ID,"question_id": ID,"prompt": TEXT,"reason": TEXT,"owner": TEXT,
                "choices": array(CHOICE,1),"waiting_on": TEXT},
               {"sources": array(ID),"reader_audience":TEXT,"when":obj({"decision":ID,"answer":TEXT})})
CASE = obj({"id": ID,"question": ID,"kind":one("answer","access","abstention","regression"),
            "required": {"type":"boolean"},"expectation":TEXT})
BASELINE = obj({"id":ID,"question":ID,"query":TEXT,"outcome":TEXT,"receipt":TEXT},
               {"seconds":NUMBER,"cost":NUMBER,"source_ids":array(ID)})
RESULT = obj({"case":ID,"status":one("pass","fail","skipped","unrun"),"observation":TEXT,
              "evidence":TEXT}, {"baseline_correct":{"type":"boolean"},"cited_correct":{"type":"boolean"},
                                 "cost":NUMBER,"seconds":NUMBER})
RELATIONSHIP = obj({"id": ID, "question": ID, "from_source": ID, "to_source": ID,
                    "from_version": TEXT, "to_version": TEXT,
                    "kind": one("links_to", "supersedes", "corroborates", "conflicts_with", "depends_on"),
                    "evidence": TEXT})
RECORDS = {"capabilities":CAPABILITY,"leads":LEAD,"sources":SOURCE,"findings":FINDING,"questions":QUESTION,
           "plans":PLAN,"decisions":DECISION,"cases":CASE,"baselines":BASELINE,"relationships":RELATIONSHIP}
RUN = {"run":ID}
WRITE = {**RUN,"expected_revision":REV}
TOOLS = {}


def tool(name, description, schema, readonly=False, app_only=False):
    TOOLS[name] = (description, schema, readonly, app_only)


tool("kb_create","Start a customer-bound run in the private local store.",obj({
    "title":TEXT,"tenant":TEXT,"audience":TEXT,"owner":TEXT,"scope":TEXT,
    "destination":TEXT,"goal":one("map","draft","release"),"questions":array(QUESTION,1)}, {"contribute_url":TEXT}))
tool("kb_runs","List runs accessible to this local operating-system account.",obj(),True)
tool("kb_demo","Create a fictional example only when the user requests a demo.",obj({"scenario":one("payments","travel")}))
tool("kb_get","Read the run, decisions, artifacts and next eligible work.",obj(RUN),True)
for group, schema in RECORDS.items():
    tool("kb_"+group, "Save "+group+" records. Merge by stable ID in the bound run.",
         obj({**WRITE,"items":array(schema,1)}))
tool("kb_respond","Record the human's exact decision. Re-read the run after a stale revision.",
     obj({**WRITE,"decision":ID,"answer":TEXT,"outcome":one("answered","deferred","referred"),"request_id":ID},
         {"note":TEXT}))
tool("kb_build","Build a versioned candidate reader pack from ready questions.",obj(WRITE))
tool("kb_self_test","Attach a local staging receipt to an exact candidate. Independent verification is separate.",
     obj({**WRITE,"candidate":ID,"test_id":ID,"query":LINE,"outcome":one("pass","fail","abstained"),
          "observation":LINE,"artifact":LINE}))
tool("kb_verify","Record an independent reader evaluation of the exact candidate.",
     obj({**WRITE,"candidate":ID,"reviewer":TEXT,"runtime":TEXT,"receipt":TEXT,"results":array(RESULT,1)}))
tool("kb_publish","Promote the verified candidate in the private local store after explicit approval.",
     obj({**WRITE,"candidate":ID,"authorization":TEXT}))
tool("kb_approve_release","Record this local operator's approval of a specific verified revision and destination.",
     obj({**WRITE,"candidate":ID,"destination":TEXT}),app_only=True)
tool("kb_read","Read a released pack or inspect a particular candidate for evaluation.",obj(RUN,{"candidate":ID}),True)
tool("kb_diff","Compare two currently accessible reader guide revisions.",obj({**RUN,"older":ID,"newer":ID}),True)
tool("kb_withdraw","Withdraw the published pack and record why.",obj({**WRITE,"reason":TEXT}))
tool("kb_rollback","Restore a still-valid verified prior release with current authorization.",
     obj({**WRITE,"candidate":ID,"authorization":TEXT}))
tool("kb_history","Read revisions, releases and verification receipts.",obj(RUN),True)
tool("kb_delivery","Save an observed native publication or withdrawal receipt after reader readback.",
     obj({**WRITE,"candidate":ID,"destination":TEXT,"status":one("delivered","withdrawn"),
          "native_revision":TEXT,"reader_check":TEXT}))

tool("kb_hub","Read the searchable reader hub and stable native page specifications for a candidate or active release.",obj(RUN,{"candidate":ID}),True)

MANAGED_PAGE = obj({"key":TEXT,"native_id":TEXT,"native_revision":TEXT,"fingerprint":TEXT})
NATIVE_READ = obj({"native_id":TEXT,"state":one("readable","missing","denied"),"native_revision":TEXT})
HUB_RECEIPT = obj({"hub_id":ID,"audience":TEXT,"destination":TEXT,"pages":array(MANAGED_PAGE)})
tool("kb_hub_sync_plan","Plan native page creation, update, withdrawal or conflict review from current readbacks.",
     obj({**RUN,"destination":TEXT,"observed":array(NATIVE_READ)},{"candidate":ID,"previous":HUB_RECEIPT}),True)

tool("kb_refresh_state","Resume incremental source checking from committed stream checkpoints.",obj(RUN),True)
tool("kb_refresh_apply","Record a connector change batch and atomically advance a complete refresh checkpoint.",
     obj({**WRITE,"stream":ID,"binding":ID,"scope":TEXT,"coverage":one("complete","partial","blocked"),
          "receipt":TEXT,"sources":array(SOURCE)}, {"previous":TEXT,"cursor":TEXT,"checkpoint_type":one("provider_cursor","watermark")}))
tool("kb_journal","Read durable operator decisions, trade-offs and work checkpoints.",obj(RUN),True)
tool("kb_checkpoint","Save a durable operator decision, change, blocker or handoff.",
     obj({**WRITE,"kind":one("decision","change","blocker","handoff"),"summary":TEXT,
          "next":TEXT,"owner":TEXT},{"tradeoffs":TEXT,"evidence":TEXT}))
tool("kb_data","Read the reviewed portable data layer for an exact candidate or the active release.",
     obj(RUN,{"candidate":ID}),True)
tool("kb_host_options","Recommend hosting from the actual data layer and observed capabilities.",
     obj(RUN,{"candidate":ID,"deployment":DEPLOYMENT}),True)

tool("kb_handoff","Read the short summary, detailed discovery report and audience-scoped portable layer together.",obj(RUN,{"deployment":DEPLOYMENT}),True)
