# Worked recipes (real calls that produced the demo renders)
Each one is a Python script calling the MCP over HTTP. The JSON passed to `call(tool, args)` is exactly what you'd send as tool arguments.

## Mug (7 ops)
```python
#!/usr/bin/env python3
"""Record the AI building a mug in a running GUI Blender (overlay capture) -> demo/mug_build.mp4"""
import sys, os, json, shutil, subprocess, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
CAP = sys.argv[1] if len(sys.argv) > 1 else "/tmp/blender-mcp/cap"
OUT = pathlib.Path(__file__).resolve().parent / "mug_build.mp4"
shutil.rmtree(CAP, ignore_errors=True)

def call(name, args):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]
    print(r["content"][0]["text"][-300:])

call("python", {"code": f"""import blender_mcp.overlay as ov
from mathutils import Euler
ov.S['capture'] = {CAP!r}
for o in list(D.objects):
    if o.type == 'MESH' or o.type == 'CURVE': bpy.data.objects.remove(o)
for w in C.window_manager.windows:
    for a in w.screen.areas:
        if a.type == 'VIEW_3D':
            r = a.spaces[0].region_3d; r.view_distance = 3.2; r.view_location = (0.1, 0, 0.45)
            r.view_rotation = Euler((1.15, 0, 0.6)).to_quaternion()
'ok'"""})
call("build", {"ops": [
    {"op": "add", "type": "cylinder", "name": "Mug", "radius": 0.4, "depth": 1, "segments": 24, "at": [0, 0, 0.5]},
    {"op": "mesh", "obj": "Mug", "steps": [{"select": "nz>0.9"}, {"inset": 0.05}, {"extrude": -0.85}, {"inset": 0.15},
                                          {"cut": {"axis": "z", "at": [0.06, 0.94]}}]},
    {"op": "mod", "obj": "Mug", "type": "BEVEL", "width": 0.015, "segments": 2},
    {"op": "mod", "obj": "Mug", "type": "SUBSURF", "levels": 2},
    {"op": "shade", "obj": "Mug", "angle": 60},
    {"op": "add", "type": "curve", "name": "Handle", "points": [[0.38, 0, 0.8], [0.65, 0, 0.75], [0.68, 0, 0.35], [0.38, 0, 0.25]], "bevel": 0.05},
    {"op": "material", "name": "Ceramic", "color": "#d9774a", "roughness": 0.3, "assign": ["Mug", "Handle"]}]})
call("python", {"code": "import blender_mcp.overlay as ov\nov.S['capture'] = None\nov.S['cap_n'] = 0\n'ok'"})
n = len(os.listdir(CAP))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "22", "-pattern_type", "glob", "-i", f"{CAP}/f*.png",
                "-vf", "crop=iw:ih*0.5:0:ih*0.27,scale=-2:600,tpad=stop_mode=clone:stop_duration=1.5",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(OUT)], check=True)
print(f"{n} frames -> {OUT}")
```

## Donut: dough
```python
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
def call(name, args):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]
    t = r["content"][0]["text"]; print(t[-1500:]); return r
call("python", {"code": """import blender_mcp.overlay as ov
from mathutils import Euler
ov.S['capture'] = '/tmp/blender-mcp/donut_cap'
for o in list(D.objects):
    bpy.data.objects.remove(o)
for w in C.window_manager.windows:
    for a in w.screen.areas:
        if a.type == 'VIEW_3D':
            r = a.spaces[0].region_3d; r.view_distance = 4.2; r.view_location = (0, 0, 0.2)
            r.view_rotation = Euler((0.95, 0, 0.5)).to_quaternion()
'ok'"""})
call("build", {"ops": [
    {"op": "add", "type": "torus", "name": "Donut", "major": 1.0, "minor": 0.48, "segments": 32, "minor_segments": 14},
    {"op": "mesh", "obj": "Donut", "steps": [
        {"select": "all"}, {"scale": [1, 1, 0.82], "pivot": "origin"},
        # organic lumps: a few proportional pushes, the way you'd do it by hand with O + G
        {"select": "near(atan2(y,x), 0.6, 0.15) and z > 0.25", "mode": "verts"}, {"move": [0.04, 0.03, 0.07], "falloff": 0.55},
        {"select": "near(atan2(y,x), 2.4, 0.15) and nz > 0.3", "mode": "verts"}, {"move": [-0.05, 0.03, -0.05], "falloff": 0.6},
        {"select": "near(atan2(y,x), -1.7, 0.15) and nz > 0.3", "mode": "verts"}, {"move": [0.0, -0.05, 0.06], "falloff": 0.5},
        {"select": "near(atan2(y,x), -2.8, 0.2) and x*x+y*y > 1.6", "mode": "verts"}, {"move": [-0.06, -0.02, 0], "falloff": 0.5},
        {"select": "x*x+y*y < 0.5", "mode": "verts"}, {"relax": 2, "factor": 0.3},
        {"select": "none"}]},
    {"op": "mod", "obj": "Donut", "type": "SUBSURF", "levels": 2},
    {"op": "shade", "obj": "Donut"},
    {"op": "material", "name": "Dough", "color": "#c8874a", "roughness": 0.55, "assign": "Donut"},
]})
```

## Donut: icing with drips
```python
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
def call(name, args):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]; print(r["content"][0]["text"][-1800:])
call("build", {"ops": [
    {"op": "dup", "obj": "Donut", "name": "Icing", "linked": False},
    {"op": "mesh", "obj": "Icing", "steps": [
        {"select": "nz < 0.15"}, {"delete": "faces"},
        # drips: push some boundary verts down, falloff spreads them into soft blobs
        {"select": "boundary and sin(atan2(y,x)*5 + 0.7) > 0.55 and x*x+y*y > 1.4", "mode": "verts"},
        {"move": [0, 0, -0.11], "falloff": 0.14},
        {"select": "boundary and sin(atan2(y,x)*3 + 2.0) > 0.8 and x*x+y*y < 1.0", "mode": "verts"},
        {"move": [0, 0, -0.07], "falloff": 0.1},
        {"select": "none"}]},
    {"op": "mod", "obj": "Icing", "type": "SHRINKWRAP", "target": "Donut", "wrap_mode": "OUTSIDE_SURFACE", "offset": 0.004, "index": 0},
    {"op": "mod", "obj": "Icing", "type": "SOLIDIFY", "thickness": 0.045, "offset": 1, "index": 1},
    {"op": "material", "name": "Icing", "color": "#f27aa8", "roughness": 0.25, "assign": "Icing"},
]})
```

## Donut: sprinkles via geometry nodes
```python
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
def call(name, args):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]; print(r["content"][0]["text"][-1500:]); return r
cols = {"White": "#f5f2ea", "Blue": "#3fa7e0", "Yellow": "#fde74c", "Green": "#7cc243", "Orange": "#ee6b2f"}
ops = [{"op": "mesh", "obj": "Icing", "steps": [  # sharper drip tips
        {"select": "boundary and sin(atan2(y,x)*5 + 0.7) > 0.9 and x*x+y*y > 1.4", "mode": "verts"},
        {"move": [0, 0, -0.07], "falloff": 0.07}, {"select": "none"}]}]
for i, (n, c) in enumerate(cols.items()):
    ops += [{"op": "add", "type": "cylinder", "name": f"Sprinkle{n}", "radius": 0.022, "depth": 0.13, "segments": 8, "collection": "Sprinkles", "at": [0, 0, 0]},
            {"op": "mesh", "obj": f"Sprinkle{n}", "steps": [{"select": "all"}, {"rotate": [0, 90, 0], "pivot": "origin"}]},
            {"op": "mod", "obj": f"Sprinkle{n}", "type": "SUBSURF", "levels": 1},
            {"op": "shade", "obj": f"Sprinkle{n}"},
            {"op": "material", "name": n, "color": c, "roughness": 0.4, "assign": f"Sprinkle{n}"}]
ops += [{"op": "set", "id": "collections:Sprinkles", "props": {"hide_viewport": True, "hide_render": True}}]
call("build", {"ops": ops})
call("nodes", {"tree": "geo:Icing", "modifier": "Sprinkles", "group": "Sprinkles_GN",
    "interface": [{"name": "Density", "type": "float", "default": 70, "min": 0}, {"name": "Seed", "type": "int", "default": 3}],
    "nodes": {
        "dist": {"type": "GeometryNodeDistributePointsOnFaces", "props": {"distribute_method": "POISSON"}, "in": {"Distance Min": 0.05}},
        "normal": "GeometryNodeInputNormal",
        "sep": "ShaderNodeSeparateXYZ",
        "up": {"type": "FunctionNodeCompare", "props": {"data_type": "FLOAT", "operation": "GREATER_THAN"}, "in": {"B": 0.55}},
        "align": {"type": "FunctionNodeAlignRotationToVector", "props": {"axis": "Z"}},
        "spin": {"type": "FunctionNodeRandomValue", "props": {"data_type": "FLOAT"}, "in": {"Max": 6.283}},
        "comb": "ShaderNodeCombineXYZ",
        "eul": "FunctionNodeEulerToRotation",
        "rot": {"type": "FunctionNodeRotateRotation", "props": {"rotation_space": "LOCAL"}},
        "coll": {"type": "GeometryNodeCollectionInfo", "in": {"Collection": "Sprinkles", "Separate Children": True, "Reset Children": True}},
        "pick": {"type": "FunctionNodeRandomValue", "props": {"data_type": "INT"}, "in": {"Max": 4, "Seed": 7}},
        "inst": {"type": "GeometryNodeInstanceOnPoints", "in": {"Pick Instance": True}},
        "join": "GeometryNodeJoinGeometry"},
    "links": ["Group Input.Geometry -> dist.Mesh", "Group Input.Density -> dist.Density Max", "Group Input.Seed -> dist.Seed",
              "normal -> sep", "sep.Z -> up.A", "up.Result -> dist.Selection",
              "dist.Normal -> align.Vector", "spin.Value -> comb.Z", "comb -> eul", "align -> rot.Rotation", "eul -> rot.Rotate By",
              "dist.Points -> inst.Points", "coll -> inst.Instance", "pick.Value -> inst.Instance Index", "rot -> inst.Rotation",
              "Group Input.Geometry -> join", "inst -> join", "join -> Group Output.Geometry"]})
```

## Donut: plate, lights, camera, render
```python
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
def call(name, args):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]; print(r["content"][0]["text"][-900:]); return r
call("build", {"ops": [
    {"op": "add", "type": "cylinder", "name": "Plate", "radius": 2.1, "depth": 0.08, "segments": 48, "at": [0, 0, -0.39]},
    {"op": "mesh", "obj": "Plate", "steps": [{"select": "nz>0.9"}, {"inset": 0.35}, {"extrude": -0.05}, {"inset": 0.05}]},
    {"op": "mod", "obj": "Plate", "type": "BEVEL", "width": 0.012, "segments": 3},
    {"op": "mod", "obj": "Plate", "type": "SUBSURF", "levels": 1},
    {"op": "shade", "obj": "Plate", "angle": 40},
    {"op": "material", "name": "Porcelain", "color": "#eef1f4", "roughness": 0.12, "assign": "Plate"},
    {"op": "add", "type": "plane", "name": "Table", "size": [14, 14, 0], "at": [0, 0, -0.43]},
    {"op": "material", "name": "Wood", "color": "#5a3b26", "roughness": 0.6, "assign": "Table"},
    {"op": "add", "type": "light", "name": "Key", "light": "AREA", "energy": 600, "light_size": 3, "at": [2.5, -2.5, 3.5], "look_at": [0, 0, 0]},
    {"op": "add", "type": "light", "name": "Rim", "light": "AREA", "energy": 250, "light_size": 2, "color": "#cfe0ff", "at": [-3, 3, 2], "look_at": [0, 0, 0]},
    {"op": "add", "type": "camera", "name": "Cam", "lens": 55, "at": [3.4, -3.9, 2.9], "look_at": [0, 0, -0.15]},
    {"op": "set", "id": "world", "props": {"color": "#20242c"}},
]})
call("python", {"code": "import blender_mcp.overlay as ov\nov.S['capture'] = None\nsc=C.scene\nsc.render.engine='BLENDER_EEVEE'\nsc.eevee.taa_render_samples=48\nw=sc.world\nbg=w.node_tree.nodes.get('Background')\nbg.inputs[0].default_value=(0.03,0.035,0.045,1); bg.inputs[1].default_value=1.0\n'ok'"})
```

## Chair (linked duplicates + array)
```json
{"ops":[
 {"op":"add","type":"cube","name":"Seat","size":[0.9,0.9,0.08],"at":[0,0,0.9]},
 {"op":"mod","obj":"Seat","type":"BEVEL","width":0.02,"segments":3},
 {"op":"add","type":"cube","name":"Leg","size":[0.06,0.06,0.86],"at":[0.38,0.38,0.43]},
 {"op":"mesh","obj":"Leg","steps":[{"select":"nz<-0.9"},{"scale":0.7}]},
 {"op":"mod","obj":"Leg","type":"BEVEL","width":0.008,"segments":2},
 {"op":"dup","obj":"Leg","at":[[-0.38,0.38,0.43],[0.38,-0.38,0.43],[-0.38,-0.38,0.43]]},
 {"op":"add","type":"cube","name":"Slat","size":[0.04,0.03,0.6],"at":[-0.3,0.42,1.25]},
 {"op":"mod","obj":"Slat","type":"ARRAY","count":5,"offset":[3.75,0,0]},
 {"op":"add","type":"cube","name":"Rail","size":[0.9,0.05,0.08],"at":[0,0.42,1.58]},
 {"op":"mod","obj":"Rail","type":"BEVEL","width":0.01,"segments":2},
 {"op":"material","name":"Oak","color":"#a0703c","roughness":0.6,"assign":["Seat","Leg*","Slat","Rail"]}]}
```

## Symmetric organic start (mirror workflow)
```json
{"ops":[
 {"op":"add","type":"cube","name":"Head","size":0.8,"at":[0,0,1]},
 {"op":"mesh","obj":"Head","steps":[{"cut":{"axis":"x","n":1}},{"cut":{"axis":"z","n":2}},{"cut":{"axis":"y","n":1}},{"half":"+x"},
   {"select":"nz>0.9 and fx>0.4"},{"extrude":0.25},{"scale":[0.6,0.6,1]},{"move":[0.05,0,0.1]},
   {"select":"ny<-0.9 and fz<0.4"},{"move":[0,-0.08,0],"falloff":0.3}]},
 {"op":"mod","obj":"Head","type":"MIRROR","axis":"X"},
 {"op":"mod","obj":"Head","type":"SUBSURF","levels":2},
 {"op":"shade","obj":"Head"}]}
```
