"""Knowledge Builder stdio MCP server and deterministic CLI (Python 3.9+)."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from contract import TOOLS
from engine import execute

URI = "ui://knowledge-builder/run-panel.html"
MIME = "text/html;profile=mcp-app"
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


def descriptors():
    tools = []
    for name, (description, schema, readonly, app_only) in TOOLS.items():
        t = {"name":name, "description":description, "inputSchema":schema,
             "annotations":{"readOnlyHint":readonly, "openWorldHint":False}}
        if name == "kb_panel":
            t.update(title="Knowledge Builder", _meta={"ui":{"resourceUri":URI,"visibility":["model","app"]},
                      "openai/ui":{"entrypoints":[{"type":"thread"}]}})
        elif app_only:
            t["_meta"] = {"ui":{"visibility":["app"]}}
        elif name in ("kb_runs","kb_get","kb_hub","kb_respond","kb_read","kb_history","kb_diff"):
            t["_meta"] = {"ui":{"visibility":["app","model"]}}
        tools.append(t)
    return tools


def dispatch(method, p):
    if method == "initialize":
        version = p.get("protocolVersion")
        return {"protocolVersion":version if version in VERSIONS else VERSIONS[0],
                "capabilities":{"tools":{},"resources":{}},
                "serverInfo":{"name":"knowledge-builder","version":json.loads((ROOT/".codex-plugin/plugin.json").read_text())["version"]}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools":descriptors()}
    if method == "resources/list":
        return {"resources":[{"uri":URI,"name":"Knowledge Builder","mimeType":MIME}]}
    if method == "resources/templates/list":
        return {"resourceTemplates":[]}
    if method == "resources/read":
        if p.get("uri") != URI:
            raise ValueError("Unknown resource.")
        return {"contents":[{"uri":URI,"mimeType":MIME,"text":(ROOT/"ui"/"panel.html").read_text(),
                              "_meta":{"ui":{"prefersBorder":False}}}]}
    if method == "tools/call":
        try:
            data = execute(p.get("name",""),p.get("arguments",{}))
            return {"content":[{"type":"text","text":json.dumps(data,ensure_ascii=False)}],
                    "structuredContent":data}
        except (ValueError, OSError, sqlite3.Error) as exc:
            return {"isError":True,"content":[{"type":"text","text":str(exc)}]}
    raise LookupError(method)


def serve():
    for line in sys.stdin:
        request_id = None
        try:
            request = json.loads(line)
        except ValueError:
            print(json.dumps({"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Invalid JSON"}}),flush=True)
            continue
        try:
            if not isinstance(request,dict) or request.get("jsonrpc")!="2.0" or not isinstance(request.get("method"),str):
                raise TypeError("Invalid request")
            if "id" not in request:
                continue
            request_id = request["id"]
            params = request.get("params",{})
            if not isinstance(params,dict):
                raise ValueError("Expected object parameters")
            response = {"result":dispatch(request["method"],params)}
        except LookupError:
            response = {"error":{"code":-32601,"message":"Method not found"}}
        except TypeError:
            response = {"error":{"code":-32600,"message":"Invalid request"}}
        except (OSError,ValueError) as exc:
            response = {"error":{"code":-32602,"message":str(exc)}}
        print(json.dumps({"jsonrpc":"2.0","id":request_id,**response},ensure_ascii=False),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation",nargs="?",choices=["describe",*TOOLS])
    parser.add_argument("--schema", choices=TOOLS, help="Print one tool contract with 'describe'.")
    parser.add_argument("--input",type=Path,help="JSON arguments file. Defaults to stdin.")
    args = parser.parse_args()
    if args.schema and args.operation != "describe":
        parser.error("--schema requires describe")
    if args.operation is None:
        serve()
    elif args.operation == "describe":
        tools = descriptors()
        result = next(tool for tool in tools if tool["name"] == args.schema) if args.schema else tools
        print(json.dumps(result, indent=2))
    else:
        try:
            data = json.loads(args.input.read_text() if args.input else sys.stdin.read() or "{}")
            print(json.dumps(execute(args.operation,data),indent=2,ensure_ascii=False))
        except (ValueError,OSError,sqlite3.Error) as exc:
            parser.exit(1,f"{exc}\n")
