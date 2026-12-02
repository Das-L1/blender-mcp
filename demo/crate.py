#!/usr/bin/env python3
"""Hard-surface test: sci-fi crate (panels, boolean vents, screws, handle) -> demo/crate.png"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
def call(name, args, show=True):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]
    if show or r.get("isError"): print(name, "→", r["content"][0]["text"][-700:])
    return r
call("session", {"action": "new", "empty": True}, show=False)
PANELS = ("(abs(ny)>0.9 and between(fx,0.08,0.92) and between(fz,0.12,0.88)) or "
          "(abs(nx)>0.9 and between(fy,0.12,0.88) and between(fz,0.12,0.88)) or "
          "(nz>0.9 and between(fx,0.08,0.92) and between(fy,0.12,0.88))")
call("build", {"ops": [
    {"op": "add", "type": "cube", "name": "Crate", "size": [1.2, 0.8, 0.8], "at": [0, 0, 0.4]},
    {"op": "mesh", "obj": "Crate", "steps": [
        # panel layout from axis cuts, then recess every panel: inset → push in
        {"cut": {"axis": "x", "at": [0.08, 0.92]}}, {"cut": {"axis": "y", "at": [0.12, 0.88]}}, {"cut": {"axis": "z", "at": [0.12, 0.88]}},
        {"select": PANELS}, {"inset": 0.012}, {"extrude": -0.025}]},
    {"op": "mod", "obj": "Crate", "type": "BEVEL", "width": 0.006, "segments": 2, "harden_normals": True},
    {"op": "mod", "obj": "Crate", "type": "WEIGHTED_NORMAL", "keep_sharp": True},
    {"op": "shade", "obj": "Crate"},
    # vents: one slot cutter, arrayed, boolean difference (non-destructive)
    {"op": "add", "type": "cube", "name": "VentCutter", "size": [0.035, 0.12, 0.32], "at": [-0.252, -0.4, 0.4]},
    {"op": "mod", "obj": "VentCutter", "type": "ARRAY", "count": 7, "offset": [2.4, 0, 0]},
    {"op": "mod", "obj": "Crate", "type": "BOOLEAN", "with": "VentCutter", "operation": "difference", "index": 0},
    # screws: one modelled, linked duplicates at the corners of the front panel
    {"op": "add", "type": "cylinder", "name": "Screw", "radius": 0.018, "depth": 0.012, "segments": 16, "rot": [90, 0, 0], "at": [-0.5, -0.405, 0.71]},
    {"op": "mesh", "obj": "Screw", "steps": [{"select": "nz>0.9"}, {"inset": 0.004}, {"select": "abs(x)<0.003 and nz>0.9"}]},
    {"op": "mod", "obj": "Screw", "type": "BEVEL", "width": 0.002, "segments": 2},
    {"op": "shade", "obj": "Screw", "angle": 35},
    {"op": "dup", "obj": "Screw", "at": [[0.5, -0.405, 0.71], [-0.5, -0.405, 0.09], [0.5, -0.405, 0.09]]},
    # handle: two mounts sitting IN the recessed top panel (z 0.775) + a bevelled curve whose ends sink into them
    {"op": "add", "type": "cube", "name": "Mount", "size": [0.07, 0.09, 0.045], "at": [-0.26, 0, 0.797]},
    {"op": "mod", "obj": "Mount", "type": "BEVEL", "width": 0.006, "segments": 2},
    {"op": "shade", "obj": "Mount", "angle": 35},
    {"op": "dup", "obj": "Mount", "at": [0.26, 0, 0.797]},
    {"op": "add", "type": "curve", "name": "Handle", "spline": "poly", "points": [[-0.26, 0, 0.8], [-0.26, 0, 0.86], [-0.21, 0, 0.93], [0.21, 0, 0.93], [0.26, 0, 0.86], [0.26, 0, 0.8]], "bevel": 0.022},
    {"op": "material", "name": "PaintedMetal", "color": "#4d5b3c", "metallic": 0.35, "roughness": 0.45, "assign": "Crate"},
    {"op": "material", "name": "Steel", "color": "#a9adb3", "metallic": 1.0, "roughness": 0.3, "assign": ["Screw*", "Handle", "Mount*"]},
]})
call("check", {"obj": "Crate"})
call("look", {"obj": ["Crate", "Screw*", "Handle", "Mount*"], "views": ["persp", "front"], "size": 520, "save": "/tmp/blender-mcp/crate_look.jpg"})
# contact check: close side view of the handle joint
call("look", {"obj": "Mount", "views": ["front", "right"], "size": 360, "isolate": False, "zoom": 0.5, "save": "/tmp/blender-mcp/crate_joint.jpg"})
