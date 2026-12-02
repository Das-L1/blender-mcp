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
