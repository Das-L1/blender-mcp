#!/usr/bin/env python3
"""Topology test: one box + SUBSURF, kept crisp 4 ways -> look sheet (source for references/topology.md)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
def call(name, args):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]; print(name, "→", r["content"][0]["text"][-500:]); return r
call("session", {"action": "new", "empty": True})
ops = []
for i, n in enumerate(["Plain", "SupportLoops", "Crease", "BevelFirst"]):
    ops += [{"op": "add", "type": "cube", "name": n, "size": 1, "at": [i * 1.6 - 2.4, 0, 0.5]}]
ops += [
    {"op": "mesh", "obj": "SupportLoops", "steps": [{"cut": {"axis": "x", "at": [0.06, 0.94]}}, {"cut": {"axis": "y", "at": [0.06, 0.94]}}, {"cut": {"axis": "z", "at": [0.06, 0.94]}}]},
    {"op": "mesh", "obj": "Crease", "steps": [{"select": "all", "mode": "edges"}, {"crease": 1.0}]},
    {"op": "mod", "obj": "BevelFirst", "type": "BEVEL", "width": 0.06, "segments": 2}]
for n in ["Plain", "SupportLoops", "Crease", "BevelFirst"]:
    ops += [{"op": "mod", "obj": n, "type": "SUBSURF", "levels": 2}, {"op": "shade", "obj": n}]
call("build", {"ops": ops})
call("check", {})
call("look", {"views": ["persp", "front"], "mode": "cage", "size": 600, "cols": 1, "save": "/tmp/blender-mcp/topo_look.jpg"})
