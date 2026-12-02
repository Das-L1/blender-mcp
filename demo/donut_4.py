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
