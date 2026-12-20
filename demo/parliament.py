#!/usr/bin/env python3
"""Architecture test: a neoclassical parliament with a glass dome (Reichstag / Staatskanzlei style).
Everything symmetric is modelled once and mirrored about the world origin: one corner tower → 4,
one window cutter per facade row → both facades. Run: ./parliament.py 1 2 3 4 5 6 render (needs a running blender-mcp; watch it build in the GUI)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
from common import MATH, VM, NOISE, MIXC, RANGE, RAMP, BUMP, py, render as shoot

def call(name, args, show=True):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]
    if show or r.get("isError"): print(name, "→", r["content"][0]["text"][-900:])
    return r

STONE = {"op": "material", "name": "Sandstone", "color": "#cbbd9f", "roughness": 0.75}
GLASS_WIN = {"op": "material", "name": "WindowGlass", "color": "#1d2630", "roughness": 0.12, "metallic": 0.3}

def cutter(name, size, at, array_count, gap, mirror_axes):
    """one window cutter at a facade, arrayed along the facade, mirrored to the opposite facade"""
    return [
        {"op": "add", "type": "cube", "name": name, "size": size, "at": at, "material": "WindowGlass"},
        {"op": "origin", "obj": name, "to": "world"},
        {"op": "mod", "obj": name, "type": "ARRAY", "count": array_count, "gap": gap},
        {"op": "mod", "obj": name, "type": "MIRROR", "axis": mirror_axes, "clip": False},
    ]

def stage1():
    """ground + main block (plinth, piano nobile, cornice, attic) with mirrored window cutters"""
    call("session", {"action": "new", "empty": True}, show=False)
    ops = [STONE, GLASS_WIN,
        {"op": "add", "type": "plane", "name": "Plaza", "size": [30000, 30000, 1], "at": [0, 0, 0]},
        {"op": "add", "type": "cube", "name": "Plinth", "size": [65, 45, 5], "at": [0, 0, 2.5], "material": "Sandstone"},
        {"op": "add", "type": "cube", "name": "Body", "size": [64, 44, 12.4], "at": [0, 0, 11.2], "material": "Sandstone"},
        {"op": "add", "type": "cube", "name": "Cornice", "size": [65.4, 45.4, 0.9], "at": [0, 0, 17.7], "material": "Sandstone"},
        {"op": "add", "type": "cube", "name": "Attic", "size": [63.4, 43.4, 2.0], "at": [0, 0, 19.1], "material": "Sandstone"},
        {"op": "add", "type": "cube", "name": "Roof", "size": [62, 42, 0.6], "at": [0, 0, 19.8]},
        {"op": "add", "type": "cube", "name": "Stringcourse", "size": [64.6, 44.6, 0.5], "at": [0, 0, 5.2], "material": "Sandstone"},
    ]
    # windows: tall main-storey row, small mezzanine row, plinth row — front/back (mirror Y) and sides (mirror X)
    ops += cutter("WinMainFB", [2.0, 1.2, 6.0], [-18, -22, 10.5], 10, [4, 0, 0], "Y")
    ops += cutter("WinMezzFB", [2.0, 1.2, 1.6], [-18, -22, 15.0], 10, [4, 0, 0], "Y")
    ops += cutter("WinPlinthFB", [1.6, 1.2, 2.0], [-18, -22.5, 2.6], 10, [4, 0, 0], "Y")
    ops += cutter("WinMainSide", [1.2, 2.0, 6.0], [-32, -8, 10.5], 5, [0, 4, 0], "X")
    ops += cutter("WinMezzSide", [1.2, 2.0, 1.6], [-32, -8, 15.0], 5, [0, 4, 0], "X")
    ops += cutter("WinPlinthSide", [1.2, 1.6, 2.0], [-32.5, -8, 2.6], 5, [0, 4, 0], "X")
    for c in ("WinMainFB", "WinMezzFB", "WinMainSide", "WinMezzSide"):
        ops.append({"op": "mod", "obj": "Body", "type": "BOOLEAN", "name": "Bool" + c, "with": c, "operation": "difference", "material_mode": "TRANSFER"})
    for c in ("WinPlinthFB", "WinPlinthSide"):
        ops.append({"op": "mod", "obj": "Plinth", "type": "BOOLEAN", "name": "Bool" + c, "with": c, "operation": "difference", "material_mode": "TRANSFER"})
    # pilasters between the windows (one, arrayed, mirrored)
    ops += [
        {"op": "add", "type": "cube", "name": "PilasterFB", "size": [0.9, 0.5, 11.6], "at": [-20, -22.2, 11.2], "material": "Sandstone"},
        {"op": "origin", "obj": "PilasterFB", "to": "world"},
        {"op": "mod", "obj": "PilasterFB", "type": "ARRAY", "count": 11, "gap": [4, 0, 0]},
        {"op": "mod", "obj": "PilasterFB", "type": "MIRROR", "axis": "Y", "clip": False},
        {"op": "add", "type": "cube", "name": "PilasterSide", "size": [0.5, 0.9, 11.6], "at": [-32.2, -10, 11.2], "material": "Sandstone"},
        {"op": "origin", "obj": "PilasterSide", "to": "world"},
        {"op": "mod", "obj": "PilasterSide", "type": "ARRAY", "count": 6, "gap": [0, 4, 0]},
        {"op": "mod", "obj": "PilasterSide", "type": "MIRROR", "axis": "X", "clip": False},
    ]
    for o in ("Plinth", "Body", "Cornice", "Attic", "Stringcourse", "PilasterFB", "PilasterSide"):
        ops.append({"op": "mod", "obj": o, "type": "BEVEL", "width": 0.06, "segments": 2, "limit_method": "ANGLE"})
    call("build", {"ops": ops})

def stage2():
    """one corner tower at +X+Y, windows cut in its two outer faces, then MIRROR XY about the world origin → 4 towers"""
    T = [27.5, 17]
    def part(name, size, z):
        return {"op": "add", "type": "cube", "name": name, "size": size, "at": [T[0], T[1], z], "material": "Sandstone"}
    ops = [
        part("Tower", [13, 13, 17.5], 13.75),
        part("TPlinth", [13.6, 13.6, 5], 2.5),
        part("TString", [13.8, 13.8, 0.5], 5.2),
        part("TCornice", [13.9, 13.9, 0.9], 22.9),
        part("TAttic", [12.8, 12.8, 2.2], 24.45),
        part("TCap", [11.4, 11.4, 0.6], 25.8),
    ]
    TPARTS = ["Tower", "TPlinth", "TString", "TCornice", "TAttic", "TCap"]
    ops += [{"op": "origin", "obj": o, "to": "world"} for o in TPARTS]
    cut = []
    for row, (h, z) in {"Main": (6.0, 10.5), "Mezz": (1.6, 15.0), "Upper": (2.6, 19.6), "Plinth": (2.0, 2.6)}.items():
        dx = 34.3 if row == "Plinth" else 34
        dy = 23.8 if row == "Plinth" else 23.5
        cut += [{"op": "add", "type": "cube", "name": f"TWinX{row}", "size": [1.2, 1.8, h], "at": [dx, 13.5, z], "material": "WindowGlass"},
                {"op": "mod", "obj": f"TWinX{row}", "type": "ARRAY", "count": 3, "gap": [0, 3.5, 0]},
                {"op": "add", "type": "cube", "name": f"TWinY{row}", "size": [1.8, 1.2, h], "at": [24, dy, z], "material": "WindowGlass"},
                {"op": "mod", "obj": f"TWinY{row}", "type": "ARRAY", "count": 3, "gap": [3.5, 0, 0]},
                {"op": "mod", "obj": "TPlinth" if row == "Plinth" else "Tower", "type": "BOOLEAN", "name": f"BoolX{row}", "with": f"TWinX{row}", "operation": "difference", "material_mode": "TRANSFER"},
                {"op": "mod", "obj": "TPlinth" if row == "Plinth" else "Tower", "type": "BOOLEAN", "name": f"BoolY{row}", "with": f"TWinY{row}", "operation": "difference", "material_mode": "TRANSFER"}]
    ops += cut
    for o in TPARTS:
        ops += [{"op": "mod", "obj": o, "type": "MIRROR", "axis": "XY", "clip": False},
                {"op": "mod", "obj": o, "type": "BEVEL", "width": 0.06, "segments": 2, "limit_method": "ANGLE"}]
    call("build", {"ops": ops})

def stage3():
    """west portico: podium, 15-step staircase (one slab + ARRAY), 6 fluted columns (one + linked dups), entablature, pediment, inscription"""
    COLS = [[x, -28.6, 0] for x in (-12.5, -7.5, -2.5, 2.5, 7.5, 12.5)]
    def at(z): return [[c[0], c[1], z] for c in COLS]
    ops = [
        {"op": "material", "name": "Bronze", "color": "#3a2c1e", "metallic": 0.8, "roughness": 0.35},
        {"op": "add", "type": "cube", "name": "Podium", "size": [30, 8.4, 5], "at": [0, -26.2, 2.5], "material": "Sandstone"},
        {"op": "add", "type": "cube", "name": "Steps", "size": [30, 9, 1 / 3], "at": [0, -33.5, 1 / 6], "material": "Sandstone"},
        {"op": "mod", "obj": "Steps", "type": "ARRAY", "count": 15, "gap": [0, 0.6, 1 / 3]},
        {"op": "add", "type": "cube", "name": "Cheek", "size": [2.6, 17, 5.6], "at": [16.3, -30.5, 2.8], "material": "Sandstone"},
        {"op": "mesh", "obj": "Cheek", "steps": [{"select": "y<-8 and z>2", "mode": "verts"}, {"move": [0, 0, -4.6]}]},
        {"op": "origin", "obj": "Cheek", "to": "world"},
        {"op": "mod", "obj": "Cheek", "type": "MIRROR", "axis": "X", "clip": False},
        # doors behind the colonnade
        {"op": "add", "type": "cube", "name": "DoorCutter", "size": [2.6, 1.2, 7], "at": [-6, -22, 8.5], "material": "Bronze"},
        {"op": "mod", "obj": "DoorCutter", "type": "ARRAY", "count": 4, "gap": [4, 0, 0]},
        {"op": "mod", "obj": "Body", "type": "BOOLEAN", "name": "BoolDoors", "with": "DoorCutter", "operation": "difference", "material_mode": "TRANSFER"},
        # one column: square base, torus, fluted tapering shaft, echinus, abacus
        {"op": "add", "type": "cube", "name": "ColBase", "size": [2.3, 2.3, 0.45], "at": [-12.5, -28.6, 5.225], "material": "Sandstone"},
        {"op": "add", "type": "torus", "name": "ColTorus", "major": 0.98, "minor": 0.18, "segments": 32, "at": [-12.5, -28.6, 5.6], "material": "Sandstone"},
        {"op": "add", "type": "cylinder", "name": "Column", "radius": 0.85, "depth": 12.6, "segments": 32, "at": [-12.5, -28.6, 11.95], "material": "Sandstone"},
        {"op": "mesh", "obj": "Column", "steps": [
            {"select": "abs(nz)<0.1 and i%2==0"}, {"inset": 0.05, "individual": True}, {"extrude": -0.09}]},
        {"op": "mod", "obj": "Column", "type": "SIMPLE_DEFORM", "method": "taper", "angle": 0, "factor": -0.012, "axis": "Z"},
        {"op": "shade", "obj": "Column", "angle": 40},
        {"op": "add", "type": "cone", "name": "ColEchinus", "radius": 0.86, "radius2": 1.15, "depth": 0.6, "segments": 32, "at": [-12.5, -28.6, 18.55], "material": "Sandstone"},
        {"op": "add", "type": "cube", "name": "ColAbacus", "size": [2.5, 2.5, 0.4], "at": [-12.5, -28.6, 19.05], "material": "Sandstone"},
        {"op": "shade", "obj": ["ColTorus", "ColEchinus"], "angle": 40},
    ]
    for part, z in (("ColBase", 5.225), ("ColTorus", 5.6), ("Column", 11.95), ("ColEchinus", 18.55), ("ColAbacus", 19.05)):
        ops.append({"op": "dup", "obj": part, "at": at(z)[1:]})
    ops += [
        {"op": "add", "type": "cube", "name": "Entablature", "size": [31, 9, 2.6], "at": [0, -26.2, 20.55], "material": "Sandstone"},
        {"op": "mesh", "obj": "Entablature", "steps": [{"cut": {"axis": "z", "at": [0.35]}}, {"select": "ny<-0.9 and fz<0.3"}, {"extrude": -0.25}]},
        {"op": "add", "type": "cube", "name": "Pediment", "size": [31.6, 9.4, 5.2], "at": [0, -26.2, 24.45], "material": "Sandstone"},
        {"op": "mesh", "obj": "Pediment", "steps": [
            {"select": "nz>0.9"}, {"scale": [0, 1, 1]}, {"merge": 0.01},
            {"select": "ny<-0.9"}, {"inset": 0.8}, {"extrude": -0.4}]},
        {"op": "add", "type": "text", "name": "Inscription", "body": "DEM VOLKE", "text_size": 1.3, "extrude": 0.06,
         "at": [0, -30.75, 20.5], "rot": [90, 0, 0], "material": "Bronze"},
    ]
    for o in ("Podium", "Cheek", "Entablature", "Pediment", "ColBase", "ColAbacus"):
        ops.append({"op": "mod", "obj": o, "type": "BEVEL", "width": 0.05, "segments": 2, "limit_method": "ANGLE"})
    call("build", {"ops": ops})

def stage4():
    """glass dome: half UV sphere (glass + WIREFRAME ribs from a 2nd copy), mirror cone, double-helix ramps (one profile + SCREW + taper)"""
    Z = 21.7
    ops = [
        {"op": "material", "name": "DomeGlass", "color": "#dfe9ef", "roughness": 0.03, "transmission": 1.0, "inputs": {"IOR": 1.45}},
        {"op": "material", "name": "SteelWhite", "color": "#d9dcdf", "metallic": 0.85, "roughness": 0.28},
        {"op": "material", "name": "Mirror", "color": "#f2f4f6", "metallic": 1.0, "roughness": 0.04},
        {"op": "add", "type": "cylinder", "name": "Drum", "radius": 12.6, "depth": 1.6, "segments": 64, "at": [0, 0, Z - 0.8], "material": "Sandstone"},
        {"op": "mod", "obj": "Drum", "type": "BEVEL", "width": 0.05, "segments": 2, "limit_method": "ANGLE"},
        {"op": "shade", "obj": "Drum", "angle": 40},
        {"op": "add", "type": "uv_sphere", "name": "Dome", "radius": 12, "segments": 32, "rings": 16, "at": [0, 0, Z], "material": "DomeGlass"},
        {"op": "mesh", "obj": "Dome", "steps": [
            {"select": "z<-0.01", "mode": "verts"}, {"delete": "verts"},
            {"select": "all"}, {"scale": [1, 1, 0.85], "pivot": "origin"},
            {"select": "z>9.7"}, {"delete": "faces"}]},
        {"op": "dup", "obj": "Dome", "linked": False, "name": "DomeRibs"},
        {"op": "mod", "obj": "Dome", "type": "SOLIDIFY", "thickness": 0.04},
        {"op": "shade", "obj": "Dome"},
        {"op": "mod", "obj": "DomeRibs", "type": "WIREFRAME", "thickness": 0.22},
        {"op": "material", "name": "SteelWhite", "assign": "DomeRibs"},
        {"op": "add", "type": "torus", "name": "Oculus", "major": 4.05, "minor": 0.3, "segments": 48, "at": [0, 0, Z + 9.7], "material": "SteelWhite"},
        {"op": "shade", "obj": "Oculus"},
        # the mirror funnel
        {"op": "add", "type": "cone", "name": "MirrorCone", "radius": 0.9, "radius2": 6.2, "depth": 9.6, "segments": 24, "at": [0, 0, 20.1 + 4.8], "material": "Mirror"},
        # spiral ramps: a small profile, revolved with SCREW, narrowed with a taper so they follow the dome
        {"op": "add", "type": "cube", "name": "Ramp", "size": [2.2, 0.3, 0.25], "at": [10.4, 0, Z + 0.6], "material": "SteelWhite"},
        {"op": "origin", "obj": "Ramp", "to": [0, 0, Z + 0.6]},
        {"op": "mod", "obj": "Ramp", "type": "SCREW", "angle": 360, "screw_offset": 3.6, "iterations": 2, "steps": 64, "render_steps": 64, "axis": "Z"},
        {"op": "mod", "obj": "Ramp", "type": "SIMPLE_DEFORM", "method": "taper", "factor": -0.45, "axis": "Z"},
        {"op": "shade", "obj": "Ramp", "angle": 40},
        {"op": "dup", "obj": "Ramp", "rot": [0, 0, 180], "name": "Ramp2"},
    ]
    call("build", {"ops": ops})

def stage5():
    """setting: lawn, paths, tree avenues (one tree + linked dups), flags on the towers, materials, sun + sky, camera"""
    trees = [[sx * x, y, 0] for sx in (-1, 1) for x in (48, 58) for y in range(-58, -171, -12)]
    trees += [[x, y, 0] for x in range(-75, 76, 15) for y in (62, 76)]
    trees += [[sx * x, y, 0] for sx in (-1, 1) for x in (76, 88) for y in range(-40, 41, 13)]
    flags = [[sx * 27.5, sy * 17, 0] for sx in (-1, 1) for sy in (-1, 1)]
    ops = [
        {"op": "material", "name": "Paving", "color": "#b9b3a8", "roughness": 0.8},
        {"op": "material", "name": "Grass", "color": "#4f7a2e", "roughness": 0.95, "assign": "Plaza"},
        {"op": "material", "name": "RoofLead", "color": "#5d6266", "metallic": 0.5, "roughness": 0.55, "assign": "Roof"},
        {"op": "material", "name": "Bark", "color": "#3b2b20", "roughness": 0.9},
        {"op": "material", "name": "Leaves", "color": "#3f6b25", "roughness": 0.8},
        {"op": "add", "type": "plane", "name": "Forecourt", "size": [124, 96, 1], "at": [0, -6, 0.02], "material": "Paving"},
        {"op": "add", "type": "plane", "name": "Path", "size": [14, 140, 1], "at": [0, -120, 0.03], "material": "Paving"},
        # one tree: trunk + displaced crown, then linked duplicates along the avenues
        {"op": "add", "type": "cylinder", "name": "Trunk", "radius": 0.35, "depth": 5, "segments": 10, "at": [-62, -48, 2.5], "material": "Bark"},
        {"op": "add", "type": "ico_sphere", "name": "Crown", "radius": 3.6, "at": [-62, -48, 7.6], "material": "Leaves"},
        {"op": "mod", "obj": "Crown", "type": "SUBSURF", "levels": 2},
        {"op": "mod", "obj": "Crown", "type": "DISPLACE", "strength": 0.9},
        {"op": "set", "obj": "Crown", "props": {"scale": [1, 1, 1.25]}},
        {"op": "shade", "obj": "Crown"},
        {"op": "dup", "obj": "Trunk", "at": [[t[0], t[1], 2.5] for t in trees[1:]]},
        {"op": "dup", "obj": "Crown", "at": [[t[0], t[1], 7.6] for t in trees[1:]]},
        # flagpoles on the tower tops with waving flags (WAVE modifier on a subdivided grid)
        {"op": "add", "type": "cylinder", "name": "Pole", "radius": 0.12, "depth": 10, "segments": 12, "at": [-27.5, -17, 31.1], "material": "SteelWhite"},
        {"op": "add", "type": "grid", "name": "Flag", "size": [4.5, 2.7, 1], "segments": 24, "at": [-25.15, -17, 34.6], "rot": [90, 0, 0]},
        {"op": "mod", "obj": "Flag", "type": "WAVE", "use_x": True, "use_y": False, "height": 0.25, "width": 2.2, "narrowness": 1.2, "start_position_x": -2.25},
        {"op": "mod", "obj": "Flag", "type": "SOLIDIFY", "thickness": 0.02},
        {"op": "shade", "obj": "Flag"},
        {"op": "material", "name": "FlagCloth", "color": "#ffffff", "roughness": 0.7, "assign": "Flag"},
        {"op": "dup", "obj": "Pole", "at": [[f[0], f[1], 31.1] for f in flags[1:] ]},
        {"op": "dup", "obj": "Flag", "at": [[f[0] + 2.35, f[1], 34.6] for f in flags[1:]]},
        {"op": "add", "type": "light", "name": "Sun", "light": "SUN", "energy": 4.5, "rot": [58, 0, -32], "color": "#fff1dc"},
        {"op": "add", "type": "camera", "name": "Cam", "lens": 35, "at": [-48, -150, 40], "look_at": [0, -4, 13]},
    ]
    call("build", {"ops": ops})
    # sandstone: subtle colour variation + bump; flag: black-red-gold bands from generated Z
    call("nodes", {"tree": "material:Sandstone", "nodes": {
        "tc": {"type": "ShaderNodeTexCoord"},
        "noise": {"type": "ShaderNodeTexNoise", "in": {"Scale": 0.6, "Detail": 8}},
        "fine": {"type": "ShaderNodeTexNoise", "in": {"Scale": 9, "Detail": 10}},
        "ramp": {"type": "ShaderNodeValToRGB", "ramp": [[0.3, "#b9a888"], [0.7, "#d6c9ac"]]},
        "bump": {"type": "ShaderNodeBump", "in": {"Strength": 0.25}}},
        "links": ["tc.Object -> noise.Vector", "tc.Object -> fine.Vector", "noise.Fac -> ramp.Fac",
                  "ramp.Color -> Principled BSDF.Base Color", "fine.Fac -> bump.Height", "bump.Normal -> Principled BSDF.Normal"]})
    call("nodes", {"tree": "material:FlagCloth", "nodes": {
        "tc": {"type": "ShaderNodeTexCoord"},
        "sep": {"type": "ShaderNodeSeparateXYZ"},
        "bands": {"type": "ShaderNodeValToRGB", "ramp": [[0.0, "#ffcc00"], [0.34, "#dd0000"], [0.67, "#000000"]]}},
        "links": ["tc.Generated -> sep.Vector", "sep.Y -> bands.Fac", "bands.Color -> Principled BSDF.Base Color"]})
    call("nodes", {"tree": "material:Grass", "nodes": {
        "tc": {"type": "ShaderNodeTexCoord"},
        "noise": {"type": "ShaderNodeTexNoise", "in": {"Scale": 0.15, "Detail": 6}},
        "ramp": {"type": "ShaderNodeValToRGB", "ramp": [[0.35, "#456d27"], [0.7, "#6a8f35"]]}},
        "links": ["tc.Object -> noise.Vector", "noise.Fac -> ramp.Fac", "ramp.Color -> Principled BSDF.Base Color"]})
    call("nodes", {"tree": "world", "nodes": {
        "sky": {"type": "ShaderNodeTexSky"}},
        "links": ["sky.Color -> Background.Color"]})
    call("python", {"code": """
import math
sc = C.scene
D.materials['FlagCloth'].node_tree.nodes['bands'].color_ramp.interpolation = 'CONSTANT'
sc.camera = D.objects['Cam']; sc.camera.data.clip_end = 40000
sc.render.engine = 'BLENDER_EEVEE'
sc.eevee.taa_render_samples = 64
sc.eevee.use_raytracing = True
D.materials['DomeGlass'].use_raytrace_refraction = True
sc.view_settings.look = 'AgX - Punchy'
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
D.worlds[0].node_tree.nodes['Background'].inputs['Strength'].default_value = 0.3
sc.view_settings.exposure = -0.8
sky = D.worlds[0].node_tree.nodes['sky']; sky.sun_disc = False; sky.sun_elevation = math.radians(32); sky.sun_rotation = math.radians(-122)
tx = D.textures.new('CrownLumps', 'CLOUDS'); tx.noise_scale = 1.4
for o in D.objects:
    if o.name.startswith('Crown'): o.modifiers['Displace'].texture = tx
"""})

def stage6():
    """believable setting: branching trees instead of balls, far woods, hedges, window bars, paving joints, mown lawn, distance haze, low warm sun"""
    py('''
for o in list(D.objects):
    if o.name.startswith(("Crown","Trunk")): D.objects.remove(o)
import random
def mesh(name, vs, fs, mats, idx=None):
    me = D.meshes.new(name); me.from_pydata(vs, [], fs); [me.materials.append(D.materials[m]) for m in mats]
    if idx: me.polygons.foreach_set("material_index", idx)
    return me
def tree(name, seed, H):
    """tapered recursive branches (6-sided tubes) + small leaf quads around the twigs, all in one mesh so copies are cheap"""
    rnd = random.Random(seed); vs=[]; fs=[]; mi=[]; tips=[]
    def tube(p, q, r0, r1):
        d=(q-p).normalized(); a=d.orthogonal().normalized(); b=d.cross(a); k=len(vs)
        for c,r in ((p,r0),(q,r1)):
            for i in range(6): t=i*math.pi/3; vs.append(c+(a*math.cos(t)+b*math.sin(t))*r)
        for i in range(6): fs.append((k+i,k+(i+1)%6,k+6+(i+1)%6,k+6+i)); mi.append(0)
    def grow(p, d, L, r, lv):
        for s in range(3):
            d=(d+Vector((rnd.gauss(0,.12),rnd.gauss(0,.12),.04))).normalized(); q=p+d*L/3; tube(p-d*r*.4,q,r,r*.86); p=q; r*=.86
            if lv<=1: tips.append(p.copy())
        if lv==0: return
        for k in range(4 if lv>=3 else 3):
            s=d.orthogonal().normalized(); s.rotate(Matrix.Rotation(2.4*k+rnd.random(),3,d)); a=math.radians(rnd.uniform(25,60))
            grow(p, d*math.cos(a)+s*math.sin(a), L*rnd.uniform(.62,.8), r*.62, lv-1)
    grow(Vector((0,0,-.5)), Vector((0,0,1)), H*.34, H*.028, 4)
    for t in tips:
        for _ in range(9):
            c=t+Vector([rnd.gauss(0,.42) for _ in range(3)]); u=Vector([rnd.gauss(0,1) for _ in range(3)]).normalized()*rnd.uniform(.16,.3); v=u.orthogonal().normalized(); v.rotate(Matrix.Rotation(rnd.uniform(0,6),3,u)); v*=u.length*.7
            k=len(vs); vs.extend((c-u,c+v,c+u,c-v)); fs.append((k,k+1,k+2,k+3)); mi.append(1)
    return mesh(name, vs, fs, ["Bark","Leaves"], mi)
kinds=[tree(f"TreeMesh{i}", 30+i, h) for i,h in enumerate((10.5,12,9.5,11.5))]
rnd=random.Random(2); col=D.collections.new("Trees"); C.scene.collection.children.link(col)
def put(x,y,s=1.0):
    o=D.objects.new("Tree",rnd.choice(kinds)); o.location=(x+rnd.uniform(-.8,.8),y+rnd.uniform(-.8,.8),0); o.rotation_euler=(0,0,rnd.uniform(0,6.28)); k=s*rnd.uniform(.82,1.2); o.scale=(k,k,k*rnd.uniform(.92,1.12)); col.objects.link(o)
for sx in (-1,1):
    for x in (41,54):
        for y in range(-72,-170,-13): put(sx*x,y)
    for x in (74,86,99):
        for y in range(-46,60,12): put(sx*x,y)
for x in range(-80,81,12):
    for y in (62,76): put(x,y)
for i in range(520):                                                  # woods that hide the horizon
    a=rnd.uniform(-1.15,1.15); r=rnd.uniform(190,420); put(r*math.sin(a),r*math.cos(a)-40,1.5)
def box(name,size,loc,mat,bev=.1):
    bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1); bmesh.ops.scale(bm,vec=size,verts=bm.verts); me=D.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(D.materials[mat])
    o=D.objects.new(name,me); o.location=loc; C.scene.collection.objects.link(o)
    if bev: b=o.modifiers.new("Bevel","BEVEL"); b.width=bev; b.segments=2
    return o
for sx in (-1,1):                                                     # clipped hedges and kerbs along the path
    h=box(f"Hedge{sx}",(1.4,104,1.5),(sx*11,-114,.7),"Leaves",.15); box(f"Kerb{sx}",(.4,108,.3),(sx*7.1,-114,.1),"Sandstone",.04)
    h.modifiers["Bevel"].segments=3
for x in (-6,-2,2,6):                                                 # bronze double doors in the bays between the pilasters, sunk into floor and reveal
    for s in (-1,1):
        box(f"Door{x}{s}",(1.32,.5,7.1),(x+s*.655,-21.65,8.45),"Bronze",.05)
        for z,h in ((6.6,2.2),(9.0,1.9),(11.0,1.4)): box(f"DoorPanel{x}{s}{z}",(.9,.12,h),(x+s*.655,-21.9,z),"Bronze",.05)
# window bars: one set per cutter, copying its array + mirror so they always line up; sunk 0.1 m into the reveal
n=0
for c in [o for o in D.objects if o.name.startswith(("WinMain","WinMezz","WinPlinth","TWin"))]:
    X=c.name.startswith("TWinX") or c.name.endswith("Side"); vs=[v.co.copy() for v in c.data.vertices]; lo=Vector([min(v[i] for v in vs) for i in range(3)]); hi=Vector([max(v[i] for v in vs) for i in range(3)])
    ax=0 if X else 1; w=1-ax; world=(lo+hi)/2+c.location; s=1 if world[ax]>0 else -1; inner=(lo if s>0 else hi)[ax]; mid=(lo[w]+hi[w])/2; H=hi.z-lo.z
    bars=[(mid,lo.z,hi.z,.14,None)]+[(None,z,z,.14,1) for z in ([lo.z+H*f for f in ((.33,.66) if H>4 else (.5,))]+[lo.z+.08,hi.z-.08])]+[(lo[w]+.08,lo.z,hi.z,.16,None),(hi[w]-.08,lo.z,hi.z,.16,None)]
    V=[];F=[]
    for m,z0,z1,t,hz in bars:
        a=[0,0,0]; b=[0,0,0]; a[ax]=inner-.1; b[ax]=inner+.1
        if hz: a[w],b[w]=lo[w],hi[w]; a[2],b[2]=z0-t/2,z0+t/2
        else: a[w],b[w]=m-t/2,m+t/2; a[2],b[2]=z0,z1
        k=len(V); V+=[(x,y,z) for x in (a[0],b[0]) for y in (a[1],b[1]) for z in (a[2],b[2])]; F+=[tuple(k+i for i in f) for f in ((0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3))]
    me=mesh(c.name+"Bars",V,F,["SteelWhite"]); o=D.objects.new(c.name+"Bars",me); o.matrix_world=c.matrix_world.copy(); C.scene.collection.objects.link(o); n+=1
    for m in c.modifiers:
        q=o.modifiers.new(m.name,m.type)
        for p in m.bl_rna.properties:
            if not p.is_readonly and p.identifier not in ("name","type"):
                try: setattr(q,p.identifier,getattr(m,p.identifier))
                except Exception: pass
    if c.name.startswith("TWin"):
        m=o.modifiers.new("Mirror","MIRROR"); m.use_axis=(True,True,False); e=D.objects.get("WorldOrigin") or D.objects.new("WorldOrigin",None)
        if e.name not in C.scene.collection.objects: C.scene.collection.objects.link(e)
        m.mirror_object=e
f"{n} window bar sets, {len(col.objects)} trees, {[len(k.polygons) for k in kinds]} faces"''', True)
    HAZE = {"cd": "ShaderNodeCameraData", "hz": RANGE(150, 620, 0, .72), "hc": {"type": "ShaderNodeEmission", "in": {"Color": "#b9c6cf", "Strength": .62}}, "hm": "ShaderNodeMixShader"}
    def haze(src): return ["cd.View Distance -> hz.Value", "hz -> hm.0", f"{src} -> hm.1", "hc -> hm.2", "hm -> Material Output.Surface"]
    call("nodes", {"tree": "material:Leaves", "nodes": {"i": "ShaderNodeObjectInfo", "g": "ShaderNodeNewGeometry", "n": NOISE(Scale=.9, Detail=4), "s": MATH("MULTIPLY_ADD", _1=.5), "c": RAMP([.2, "#263f17"], [.55, "#47682a"], [.95, "#7c8a3a"]),
        "t": {"type": "ShaderNodeBsdfTranslucent", "in": {"Color": "#8ea63a"}}, "m": {"type": "ShaderNodeMixShader", "in": {"0": .35}}, **HAZE},
        "links": ["g.Position -> n.Vector", "i.Random -> s.0", "n.Factor -> s.2", "s -> c.Factor", "c.Color -> Principled BSDF.Base Color", "Principled BSDF -> m.1", "t -> m.2", *haze("m")]})
    call("nodes", {"tree": "material:Grass", "nodes": {"g": "ShaderNodeNewGeometry", "n1": NOISE(Scale=.035, Detail=6, Roughness=.6), "n2": NOISE(Scale=1.6, Detail=10, Roughness=.75), "sx": "ShaderNodeSeparateXYZ", "st": MATH("MULTIPLY", _1=1.05), "si": MATH("SINE"), "sr": RANGE(-.3, .3, -.05, .05),
        "a": MATH("MULTIPLY_ADD", _1=.45), "a2": MATH("ADD"), "c": RAMP([.45, "#2f4a19"], [.72, "#587a2c"], [.95, "#8b934a"]), "b": BUMP(.8, .25), **HAZE},
        "links": ["g.Position -> n1.Vector", "g.Position -> n2.Vector", "g.Position -> sx", "sx.X -> st.0", "st -> si.0", "si -> sr.Value", "n2.Factor -> a.0", "n1.Factor -> a.2", "a -> a2.0", "sr -> a2.1", "a2 -> c.Factor",
                  "c.Color -> Principled BSDF.Base Color", "n2.Factor -> b.Height", "b -> Principled BSDF.Normal", *haze("Principled BSDF")]})
    call("nodes", {"tree": "material:Paving", "nodes": {"g": "ShaderNodeNewGeometry", "br": {"type": "ShaderNodeTexBrick", "in": {"Scale": 1.0, "Brick Width": 2.0, "Row Height": 1.0, "Mortar Size": .03, "Color1": "#a39a8b", "Color2": "#877f73", "Mortar": "#4c4840"}},
        "n": NOISE(Scale=.25, Detail=10, Roughness=.65), "nr": RANGE(.3, .7, .7, 1.15), "hs": "ShaderNodeHueSaturation", "b": BUMP(.4, .03)},
        "links": ["g.Position -> br.Vector", "g.Position -> n.Vector", "n.Factor -> nr.Value", "br.Color -> hs.Color", "nr -> hs.Value", "hs.Color -> Principled BSDF.Base Color", "br.Factor -> b.Height", "b -> Principled BSDF.Normal"]})
    # stone: soft weathering + dark streaks running down under the ledges
    call("nodes", {"tree": "material:Sandstone", "nodes": {"geo": "ShaderNodeNewGeometry", "stretch": VM("MULTIPLY", _1=[1.1, 1.1, .07]), "streak": NOISE(Scale=1.0, Detail=8, Roughness=.65), "sm": RANGE(.5, .74, 0, .55), "dk": MIXC(B="#5d5240")},
        "links": ["geo.Position -> stretch.0", "stretch -> streak.Vector", "streak.Factor -> sm.Value", "ramp.Color -> dk.A", "sm -> dk.Factor", "dk.Result -> Principled BSDF.Base Color"]})
    py('''
s=D.objects["Sun"]; s.data.energy=6.5; s.data.color=(1,.80,.58); s.data.angle=math.radians(.8); s.rotation_euler=(math.radians(62),0,math.radians(-52))
k=D.worlds[0].node_tree.nodes["sky"]; k.sun_elevation=math.radians(24); k.sun_rotation=math.radians(-142)
c=D.objects["Cam"]; c.location=(-23,-136,10); c.data.lens=36; c.rotation_euler=(Vector((1,0,14.5))-c.location).to_track_quat("-Z","Y").to_euler()
"ok"''')

def render():
    shoot("parliament.jpg", 1920, 1080, exposure=-0.45)

STAGES = {"render": render, "1": stage1, "2": stage2, "3": stage3, "4": stage4, "5": stage5, "6": stage6}
for s in sys.argv[1:]:
    STAGES[s]()
