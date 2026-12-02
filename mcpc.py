#!/usr/bin/env python3
"""Tiny CLI client: mcpc.py TOOL '{"json":"args"}'   (images are saved, path printed)"""
import json, sys, urllib.request, pathlib, base64, os
URL = os.environ.get("BLENDER_MCP_URL", "http://127.0.0.1:9877/mcp")
TOK = (pathlib.Path.home() / ".config/blender-mcp/token").read_text().strip()

def rpc(method, params=None, i=1):
    req = urllib.request.Request(URL, json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params or {}}).encode(),
                                 {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "Authorization": f"Bearer {TOK}"})
    return json.load(urllib.request.urlopen(req, timeout=600))

if __name__ == "__main__":
    if sys.argv[1] in ("initialize", "tools/list"):
        print(json.dumps(rpc(sys.argv[1], {"protocolVersion": "2025-06-18"})["result"], indent=1)[:4000]); sys.exit()
    r = rpc("tools/call", {"name": sys.argv[1], "arguments": json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}})
    if "error" in r: print("RPC ERROR", r["error"]); sys.exit(2)
    res = r["result"]
    for c in res["content"]:
        if c["type"] == "text": print(c["text"])
        else: print(f"[image {len(c['data'])*3//4//1024} KB]")
    sys.exit(1 if res.get("isError") else 0)
