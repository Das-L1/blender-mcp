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
