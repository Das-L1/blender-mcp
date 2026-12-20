#!/usr/bin/env python3
"""Hard-surface test: sci-fi crate (panels, boolean vents, screws, handle, corner guards, chipped paint, stencil) -> demo/crate.png"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
from common import MATH, NOISE, MIXC, RANGE, RAMP, BUMP, AO, VM, py, world, render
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

# ---- details: guards and feet wrap the corners, latches bite into the frame, every part overlaps the body
ops = [{"op": "material", "name": "DarkSteel", "color": "#6d7276", "metallic": 1.0, "roughness": 0.42},
       {"op": "material", "name": "Rubber", "color": "#17181a", "roughness": 0.8}, {"op": "material", "name": "Stencil", "color": "#d8d2bd", "roughness": 0.6}, {"op": "material", "name": "Hazard", "color": "#e0a012", "roughness": 0.5}]
def box(name, size, at, mat, bevel=0.005):
    return [{"op": "add", "type": "cube", "name": name, "size": size, "at": at, "material": mat}, {"op": "mod", "obj": name, "type": "BEVEL", "width": bevel, "segments": 3, "harden_normals": True}, {"op": "shade", "obj": name, "angle": 40}]
for i, (x, y, z) in enumerate([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (0, 1)]):
    ops += box(f"Guard{i}", [0.09, 0.09, 0.09], [x * 0.565, y * 0.365, 0.035 + z * 0.73], "DarkSteel", 0.01)
for i, (x, y) in enumerate([(x, y) for x in (-1, 1) for y in (-1, 1)]):
    ops += [{"op": "add", "type": "cylinder", "name": f"Foot{i}", "radius": 0.035, "depth": 0.06, "segments": 24, "at": [x * 0.5, y * 0.3, -0.025], "material": "Rubber"}]
for s, x in (("L", -0.33), ("R", 0.33)):
    ops += box(f"LatchBase{s}", [0.1, 0.02, 0.075], [x, -0.405, 0.752], "DarkSteel", 0.003) + box(f"LatchLever{s}", [0.06, 0.018, 0.1], [x, -0.42, 0.735], "Steel", 0.004)
ops += box("WarnPlate", [0.02, 0.46, 0.15], [0.578, 0, 0.54], "Hazard", 0.002)
ops += [{"op": "add", "type": "cylinder", "name": "Grip", "radius": 0.03, "depth": 0.27, "segments": 32, "rot": [0, 90, 0], "at": [0, 0, 0.93], "material": "Rubber"},
        {"op": "mod", "obj": "Grip", "type": "BEVEL", "width": 0.006, "segments": 3}, {"op": "shade", "obj": "Grip", "angle": 40},
        {"op": "add", "type": "text", "name": "Stencil07", "body": "SUPPLY 07", "text_size": 0.075, "extrude": 0.0015, "at": [0, -0.3755, 0.628], "rot": [90, 0, 0], "material": "Stencil"},
        {"op": "add", "type": "text", "name": "StencilSide", "body": "HANDLE WITH CARE", "text_size": 0.042, "extrude": 0.0015, "at": [0.5755, 0, 0.38], "rot": [90, 0, 90], "material": "Stencil"},
        {"op": "add", "type": "plane", "name": "Floor", "size": [30, 30, 0], "at": [0, 0, -0.05]}, {"op": "material", "name": "Concrete", "color": "#55565a", "roughness": 0.7, "assign": "Floor"}]
call("build", {"ops": ops}, show=False)

def worn(mat, paint, under, wear=(0.62, 0.84)):
    """paint: base colour node fragment (nodes, links, output). Bare metal on convex edges + random scratches, dirt in the recesses."""
    nodes, links, out = paint
    call("nodes", {"tree": f"material:{mat}", "nodes": {**nodes, "geo": "ShaderNodeNewGeometry", "edge": AO(0.04, True), "cav": AO(0.09, False), "brk": NOISE(Scale=22, Detail=8, Roughness=.7), "brkm": MATH("MULTIPLY_ADD", _1=.9, _2=-.45),
        "sum": MATH("ADD"), "mask": RANGE(wear[0], wear[1], 1, 0), "spots": NOISE(Scale=9, Detail=12, Roughness=.75), "spotm": RANGE(.67, .69), "chip": MATH("MAXIMUM"),
        "dirt": RANGE(.45, .95, .75, 0), "dcol": MIXC(B="#1a1611"), "col": MIXC(B=under), "met": RANGE(0, 1, .0, 1.0), "grime": NOISE(Scale=4, Detail=8, Roughness=.65), "r": RANGE(.3, .7, .38, .68), "bump": BUMP(.5, .0015), "inv": MATH("SUBTRACT", _0=1.0)},
        "links": [*links, "geo.Position -> brk.Vector", "geo.Position -> spots.Vector", "geo.Position -> grime.Vector", "brk.Factor -> brkm.0", "edge.AO -> sum.0", "brkm -> sum.1", "sum -> mask.Value", "spots.Factor -> spotm.Value", "mask -> chip.0", "spotm -> chip.1",
                  "cav.AO -> dirt.Value", f"{out} -> dcol.A", "dirt -> dcol.Factor", "dcol.Result -> col.A", "chip -> col.Factor", "col.Result -> Principled BSDF.Base Color", "chip -> met.Value", "met -> Principled BSDF.Metallic",
                  "grime.Factor -> r.Value", "r -> Principled BSDF.Roughness", "chip -> inv.1", "inv -> bump.Height", "bump -> Principled BSDF.Normal"]}, show=False)
worn("PaintedMetal", ({"pg": "ShaderNodeNewGeometry", "pn": NOISE(Scale=2.5, Detail=8, Roughness=.65), "pr": RAMP([.35, "#3d4a2c"], [.65, "#5b6b41"])}, ["pg.Position -> pn.Vector", "pn.Factor -> pr.Factor"], "pr.Color"), "#9a9c9c")
worn("Hazard", ({"pg": "ShaderNodeNewGeometry", "ps": "ShaderNodeSeparateXYZ", "pa": MATH("ADD"), "pm": MATH("MULTIPLY", _1=62), "pw": MATH("SINE"), "pt": MATH("GREATER_THAN", _1=0), "pc": MIXC(A="#e3a414", B="#151515")},
     ["pg.Position -> ps", "ps.Y -> pa.0", "ps.Z -> pa.1", "pa -> pm.0", "pm -> pw.0", "pw -> pt.0", "pt -> pc.Factor"], "pc.Result"), "#9a9c9c")
call("nodes", {"tree": "material:Concrete", "nodes": {"g": "ShaderNodeNewGeometry", "n": NOISE(Scale=5, Detail=14, Roughness=.78), "f": NOISE(Scale=55, Detail=8, Roughness=.75), "c": RAMP([.3, "#3a3a3b"], [.5, "#515050"], [.7, "#626059"]), "r": RANGE(.35, .65, .3, .8), "b": BUMP(.35, .01)},
    "links": ["g.Position -> n.Vector", "g.Position -> f.Vector", "n.Factor -> c.Factor", "c.Color -> Principled BSDF.Base Color", "n.Factor -> r.Value", "r -> Principled BSDF.Roughness", "f.Factor -> b.Height", "b -> Principled BSDF.Normal"]}, show=False)
call("build", {"ops": [
    {"op": "add", "type": "light", "name": "Key", "light": "AREA", "energy": 230, "light_size": 1.4, "color": "#fff0dd", "at": [-1.6, -2.4, 2.6], "look_at": [0, 0, 0.4]},
    {"op": "add", "type": "light", "name": "Rim", "light": "AREA", "energy": 190, "light_size": 1.0, "color": "#8fc1ff", "at": [1.7, 2.3, 1.9], "look_at": [0, 0, 0.5]},
    {"op": "add", "type": "light", "name": "Side", "light": "AREA", "energy": 80, "light_size": 1.6, "color": "#ffd2a3", "at": [3.0, -0.9, 1.2], "look_at": [0.4, 0, 0.4]},
    {"op": "add", "type": "camera", "name": "Cam", "lens": 55, "at": [1.75, -2.55, 1.55], "look_at": [0.02, 0, 0.4]}]}, show=False)
py('C.scene.camera = D.objects["Cam"]; "ok"'); world((.09, .10, .12, 1), 1.0)
call("check", {"obj": ["Crate", "Guard*", "Foot*", "Latch*", "Grip", "Handle", "Mount*", "WarnPlate", "Screw*"]})
render("crate.png", 1280, 960, exposure=0.4)
