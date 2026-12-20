import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
def call(name, args):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]
    t = r["content"][0]["text"]; print(t[-1500:]); return r
call("python", {"code": """import blender_mcp.overlay as ov
from mathutils import Euler
import os
ov.S['capture'] = os.environ.get('DONUT_CAPTURE')   # set to a folder to record every step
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
