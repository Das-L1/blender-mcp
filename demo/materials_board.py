#!/usr/bin/env python3
"""Material recipe board: 12 node recipes on spheres -> demo/materials.png (source for skill references/materials.md)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
def call(name, args, show=True):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]
    if show or r.get("isError"): print(name, "→", r["content"][0]["text"][-400:])
    return r

call("session", {"action": "new", "empty": True})
names = ["Wood", "BrushedMetal", "Glass", "Plastic", "Rubber", "Ceramic", "Gold", "Fabric", "CarPaint", "Emissive", "Skin", "Rust"]
ops = []
for i, n in enumerate(names):
    x, y = (i % 4) * 2.4 - 3.6, 1.05 + (2 - i // 4) * 2.4
    ops += [{"op": "add", "type": "uv_sphere", "name": n, "radius": 1, "segments": 48, "rings": 24, "at": [x, 0, y], "smooth": True},
            {"op": "material", "name": n, "assign": n}]
call("build", {"ops": ops}, show=False)

TC = {"type": "ShaderNodeTexCoord"}
# --- simple Principled-only recipes (material op)
call("build", {"ops": [
    {"op": "material", "name": "Plastic", "color": "#2f6fd6", "roughness": 0.32, "inputs": {"Specular IOR Level": 0.5}},
    {"op": "material", "name": "Rubber", "color": "#1c1c1e", "roughness": 0.85},
    {"op": "material", "name": "Ceramic", "color": "#f3f1ec", "roughness": 0.18, "coat": 1.0},
    {"op": "material", "name": "Gold", "color": "#e8b15a", "metallic": 1.0, "roughness": 0.22},
    {"op": "material", "name": "CarPaint", "color": "#9e0f1c", "metallic": 0.55, "roughness": 0.35, "coat": 1.0, "inputs": {"Coat Roughness": 0.03}},
    {"op": "material", "name": "Emissive", "color": "#111111", "emission": "#2fc8ff", "emission_strength": 2.5},
    {"op": "material", "name": "Skin", "color": "#e3a58a", "roughness": 0.45, "subsurface": 0.35, "inputs": {"Subsurface Radius": [1.0, 0.35, 0.2], "Subsurface Scale": 0.15}},
    {"op": "material", "name": "Glass", "color": "#ffffff", "roughness": 0.0, "transmission": 1.0, "ior": 1.45},
]}, show=False)
# --- node recipes
call("nodes", {"tree": "material:Wood", "nodes": {
    "tc": TC, "map": {"type": "ShaderNodeMapping", "in": {"Scale": [1, 1, 0.15]}},
    "wave": {"type": "ShaderNodeTexWave", "props": {"wave_type": "RINGS", "rings_direction": "Z"},
             "in": {"Scale": 2.2, "Distortion": 7, "Detail": 3, "Detail Roughness": 0.6}},
    "grain": {"type": "ShaderNodeTexNoise", "in": {"Scale": 60, "Detail": 2}},
    "mix": {"type": "ShaderNodeMath", "props": {"operation": "MULTIPLY_ADD"}, "in": {"1": 0.25}},
    "ramp": {"type": "ShaderNodeValToRGB", "ramp": [[0.0, "#3b2213"], [0.45, "#7a4a28"], [1.0, "#b07a45"]]},
    "bump": {"type": "ShaderNodeBump", "in": {"Strength": 0.15}},
    "Principled BSDF": {"in": {"Roughness": 0.55}}},
    "links": ["tc.Object -> map.Vector", "map -> wave.Vector", "map -> grain.Vector", "grain.Fac -> mix.0", "wave.Fac -> mix.2",
              "mix -> ramp.Fac", "ramp.Color -> Principled BSDF.Base Color", "wave.Fac -> bump.Height", "bump -> Principled BSDF.Normal"]})
call("nodes", {"tree": "material:BrushedMetal", "nodes": {
    "tc": TC, "map": {"type": "ShaderNodeMapping", "in": {"Scale": [120, 1, 1]}},
    "noise": {"type": "ShaderNodeTexNoise", "in": {"Scale": 8, "Detail": 8}},
    "rough": {"type": "ShaderNodeMapRange", "in": {"To Min": 0.22, "To Max": 0.42}},
    "Principled BSDF": {"in": {"Base Color": "#b9bdc3", "Metallic": 1.0, "Anisotropic": 0.7}}},
    "links": ["tc.Object -> map.Vector", "map -> noise.Vector", "noise.Fac -> rough.Value", "rough -> Principled BSDF.Roughness"]})
call("nodes", {"tree": "material:Fabric", "nodes": {
    "tc": TC, "wave1": {"type": "ShaderNodeTexWave", "props": {"bands_direction": "X"}, "in": {"Scale": 18}},
    "wave2": {"type": "ShaderNodeTexWave", "props": {"bands_direction": "Z"}, "in": {"Scale": 18}},
    "weave": {"type": "ShaderNodeMath", "props": {"operation": "MAXIMUM"}},
    "bump": {"type": "ShaderNodeBump", "in": {"Strength": 0.8}},
    "Principled BSDF": {"in": {"Base Color": "#5a3d7a", "Roughness": 0.9, "Sheen Weight": 1.0, "Sheen Tint": "#d8c8ff"}}},
    "links": ["tc.Object -> wave1.Vector", "tc.Object -> wave2.Vector", "wave1.Fac -> weave.0", "wave2.Fac -> weave.1",
              "weave -> bump.Height", "bump -> Principled BSDF.Normal"]})
call("nodes", {"tree": "material:Rust", "nodes": {
    "tc": TC, "noise": {"type": "ShaderNodeTexNoise", "in": {"Scale": 3.5, "Detail": 12, "Roughness": 0.65}},
    "mask": {"type": "ShaderNodeValToRGB", "ramp": [[0.48, "#000000"], [0.56, "#ffffff"]]},
    "fine": {"type": "ShaderNodeTexNoise", "in": {"Scale": 40, "Detail": 6}},
    "rustcol": {"type": "ShaderNodeValToRGB", "ramp": [[0.3, "#5a2410"], [0.7, "#a5521f"]]},
    "col": {"type": "ShaderNodeMix", "props": {"data_type": "RGBA"}, "in": {"A": "#8d9196"}},
    "metal": {"type": "ShaderNodeMath", "props": {"operation": "SUBTRACT"}, "in": {"0": 1.0}},
    "rough": {"type": "ShaderNodeMapRange", "in": {"To Min": 0.3, "To Max": 0.9}},
    "bump": {"type": "ShaderNodeBump", "in": {"Strength": 0.3}}},
    "links": ["tc.Object -> noise.Vector", "noise.Fac -> mask.Fac", "tc.Object -> fine.Vector", "fine.Fac -> rustcol.Fac",
              "mask.Color -> col.Factor", "rustcol.Color -> col.B", "col.Result -> Principled BSDF.Base Color",
              "mask.Color -> metal.1", "metal -> Principled BSDF.Metallic", "mask.Color -> rough.Value", "rough -> Principled BSDF.Roughness",
              "fine.Fac -> bump.Height", "bump -> Principled BSDF.Normal"]})
# --- stage + render
call("build", {"ops": [
    {"op": "add", "type": "plane", "name": "Floor", "size": [40, 40, 0], "at": [0, 0, 0]},
    {"op": "material", "name": "Floor", "color": "#2a2c30", "roughness": 0.7, "assign": "Floor"},
    {"op": "add", "type": "plane", "name": "Backdrop", "size": [40, 20, 0], "at": [0, 3, 0], "rot": [90, 0, 0], "material": "Floor"},
    {"op": "add", "type": "light", "name": "Key", "light": "AREA", "energy": 2500, "light_size": 6, "at": [-4, -8, 9], "look_at": [0, 0, 0]},
    {"op": "add", "type": "light", "name": "Fill", "light": "AREA", "energy": 900, "light_size": 8, "color": "#cfe0ff", "at": [8, -5, 2], "look_at": [0, 0, 0]},
    {"op": "add", "type": "camera", "name": "Cam", "lens": 50, "at": [0, -19, 3.5], "look_at": [0, 0, 3.45]}]}, show=False)
r = call("python", {"code": """sc=C.scene
sc.render.engine='BLENDER_EEVEE'; sc.eevee.taa_render_samples=64
sc.eevee.use_raytracing=True
for m in D.materials: 
    try: m.use_raytrace_refraction = (m.name=='Glass')
    except Exception: pass
sc.view_settings.look='AgX - Punchy'
w=sc.world or D.worlds.new('W'); sc.world=w
bg=w.node_tree.nodes['Background']; bg.inputs[0].default_value=(0.16,0.17,0.19,1)
sc.render.resolution_x=1600; sc.render.resolution_y=1100
sc.render.filepath='%s'
bpy.ops.render.render(write_still=True)
'rendered'""" % str(pathlib.Path(__file__).resolve().parent / "materials.png")})
