#!/usr/bin/env python3
"""Stylised anime catgirl (adult, ~1.60 m, 6.4 heads) in an oversized hoodie, pleated skirt and thigh-high stockings.
Box-modelled mirrored body (8-sided limb rings from 2x2 patches), separate head with shrinkwrapped eye plates,
chunky shell hair, cat ears + curve tail, clothes as separate meshes fitted to the body, rig + relaxed pose.
Stages: ./catgirl.py new body head clothes hair rig pose material scene render   (default: all)
Units: metres, Z up, the character faces -Y."""
import sys, pathlib, math
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
HERE = pathlib.Path(__file__).resolve().parent
SNAP = "/tmp/blender-mcp/"


def call(name, args, show=True):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]
    t = r["content"][0]["text"]
    if show or r.get("isError"): print(name, "→", t[-1500:])
    if r.get("isError"): sys.exit(1)
    return r


def look(obj=None, views=("front", "right", "back", "persp"), size=420, save="cg.jpg", **kw):
    a = {"views": list(views), "size": size, "save": SNAP + save, **kw}
    if obj: a["obj"] = obj
    call("look", a)


# ---------------------------------------------------------------- proportions (head unit H = 0.25 m, total 1.60 m)
CROTCH, SHOULDER = 0.80, 1.34          # torso box spans z 0.80..1.34, x +-0.15, y +-0.09
A_POSE = 40                            # arms 40 deg below horizontal
ARM_DIR = (math.cos(math.radians(A_POSE)), 0, -math.sin(math.radians(A_POSE)))
# leg loops: z, cage width (x), depth (y), centre x, y shift   (cage is ~15 % fatter than the subsurfed skin)
LEG = [(0.72, 0.125, 0.150, 0.092, 0.000), (0.62, 0.112, 0.125, 0.090, 0.000), (0.53, 0.090, 0.100, 0.086, 0.000),
       (0.47, 0.085, 0.095, 0.084, -0.004), (0.41, 0.080, 0.090, 0.083, 0.000), (0.31, 0.088, 0.098, 0.081, 0.008),
       (0.19, 0.064, 0.070, 0.079, 0.004), (0.10, 0.052, 0.058, 0.078, 0.004), (0.045, 0.058, 0.080, 0.078, 0.008)]
# arm loops along ARM_DIR: distance from the shoulder cap, width (y), thickness
ARM = [(0.06, 0.098, 0.094), (0.15, 0.088, 0.082), (0.21, 0.078, 0.072), (0.26, 0.074, 0.068), (0.31, 0.074, 0.066),
       (0.39, 0.066, 0.056), (0.47, 0.052, 0.040), (0.52, 0.066, 0.034), (0.58, 0.070, 0.030), (0.63, 0.044, 0.022)]


def leg_steps():
    steps = [{"select": f"nz<-0.9 and x>0.04 and z<{-0.26}"}]
    pz, pw, pd, px, py = CROTCH, 0.115, 0.18, 0.0925, 0.0
    for z, w, d, cx, dy in LEG:
        steps += [{"extrude": [cx - px, dy - py, z - pz]}, {"scale": [w / pw, d / pd, 1]}]
        pz, pw, pd, px, py = z, w, d, cx, dy
    # foot: front faces of the lowest segment, forward + flatten
    steps += [{"select": "ny<-0.5 and z<-0.99"}, {"extrude": [0, -0.07, -0.01]}, {"scale": [1.0, 1, 0.75]},
              {"extrude": [0, -0.06, -0.012]}, {"scale": [0.85, 1, 0.6]}]
    return steps


def arm_steps():
    steps = [{"select": "nx>0.9 and x>0.14 and z>0.08"},
             {"extrude": [0.025, 0, 0]}, {"scale": [1, 0.5, 0.48]},
             {"rotate": [0, A_POSE, 0]}]
    pd, pw, pt = 0.0, 0.09, 0.0912
    for dist, w, t in ARM:
        step = dist - pd
        steps += [{"extrude": [ARM_DIR[0] * step, 0, ARM_DIR[2] * step]}, {"scale": [t / pt, w / pw, t / pt]}]
        pd, pw, pt = dist, w, t
    return steps


def body():
    call("build", {"ops": [
        {"op": "add", "type": "cube", "name": "Body", "size": [0.30, 0.18, SHOULDER - CROTCH], "at": [0, 0, (SHOULDER + CROTCH) / 2]},
        {"op": "mod", "obj": "Body", "type": "MIRROR", "axis": "X"},
        {"op": "mesh", "obj": "Body", "steps": [
            # local box: x +-0.15, y +-0.09, z +-0.27. Loops: centre / neck+crotch edge x=0.035 / leg split x=0.095
            {"cut": {"axis": "x", "at": [0.5, 0.6167, 0.8167]}},
            {"cut": {"axis": "y", "at": [0.5]}},
            {"cut": {"axis": "z", "at": [0.148, 0.315, 0.481, 0.648, 0.815]}},   # hip, waist, ribs, chest, armpit
            {"half": "+x"},
            *leg_steps(),
            *arm_steps(),
            # neck: top centre faces → 8-ring
            {"select": "nz>0.9 and x<0.03 and z>0.26 and z<0.28"}, {"extrude": 0.03}, {"scale": [1.25, 0.5, 1], "pivot": "origin"},
            {"extrude": 0.06}, {"scale": [0.95, 0.95, 1]},
            # torso shaping: waist in, sloped shoulders, rounded box corners, slight chest, seat
            {"select": "abs(z-(-0.1))<0.01 and abs(y)<0.1 and x<0.16", "mode": "verts"}, {"scale": [0.8, 0.9, 1], "pivot": [0, 0, 0]},
            {"select": "abs(z-(-0.01))<0.01 and abs(y)<0.1 and x<0.16", "mode": "verts"}, {"scale": [0.82, 0.92, 1], "pivot": [0, 0, 0]},
            {"select": "abs(z-0.27)<0.01 and x>0.05 and abs(y)<0.1", "mode": "verts"}, {"move": [0, 0, -0.035]},
            {"select": "abs(z-0.235)<0.01 and x>0.05 and x<0.13 and abs(y)<0.1", "mode": "verts"}, {"scale": [1, 0.8, 1], "pivot": [0, 0, 0]},
            {"select": "abs(y)>0.085 and x>0.12 and z<0.26 and z>-0.28", "mode": "verts"}, {"scale": [0.9, 0.82, 1], "pivot": [0, 0, 0]},
            {"select": "y<-0.08 and z>0.07 and z<0.2 and x<0.12 and x>0.02", "mode": "verts"}, {"move": [0, -0.015, 0], "falloff": 0.06},
            {"select": "y>0.08 and z<-0.18 and x>0.03 and x<0.13", "mode": "verts"}, {"move": [0, 0.015, 0], "falloff": 0.07},
            {"select": "abs(z+0.19)<0.01 and x<0.16", "mode": "verts"}, {"scale": [1.1, 1.06, 1], "pivot": [0, 0, 0]},
            {"select": "none"}]},
        {"op": "mod", "obj": "Body", "type": "SUBSURF", "levels": 2},
        {"op": "shade", "obj": "Body"},
        {"op": "material", "name": "Skin", "color": "#f3c9b1", "roughness": 0.5, "assign": "Body"},
    ]})


HEAD_Z = 1.472


def eye_material():
    """anime eye painted in the shader on a UV plate: outline (alpha), upper lash band, gradient iris, cat-slit pupil, highlights"""
    def ell(cx, cy, rx, ry):   # Mapping that turns UV into an ellipse-normalised point for a SPHERICAL gradient
        return {"type": "ShaderNodeMapping", "in": {"Location": [-cx / rx, -cy / ry, 0], "Scale": [1 / rx, 1 / ry, 1]}}
    grad = {"type": "ShaderNodeTexGradient", "props": {"gradient_type": "SPHERICAL"}}
    call("build", {"ops": [{"op": "material", "name": "Eye", "color": "#ffffff", "roughness": 0.15}]})
    call("nodes", {"tree": "material:Eye", "nodes": {
        "tc": {"type": "ShaderNodeTexCoord"}, "sep": {"type": "ShaderNodeSeparateXYZ"},
        "mO": ell(0.5, 0.5, 0.47, 0.5), "gO": grad, "mI": ell(0.5, 0.45, 0.37, 0.47), "gI": grad,
        "mP": ell(0.5, 0.46, 0.075, 0.3), "gP": grad, "mH": ell(0.36, 0.62, 0.1, 0.1), "gH": grad,
        "mH2": ell(0.63, 0.30, 0.055, 0.055), "gH2": grad,
        "rI": {"type": "ShaderNodeValToRGB", "ramp": [[0.0, "#fbf7f4"], [0.02, "#3a1e0c"], [0.22, "#9c4f14"], [0.6, "#f2b540"], [1.0, "#ffd77a"]]},
        "rA": {"type": "ShaderNodeValToRGB", "ramp": [[0.0, "#000000"], [0.04, "#ffffff"]]},
        "rL": {"type": "ShaderNodeValToRGB", "ramp": [[0.0, "#ffffff"], [0.2, "#ffffff"], [0.27, "#000000"]]},
        "rP": {"type": "ShaderNodeValToRGB", "ramp": [[0.0, "#000000"], [0.05, "#ffffff"]]},
        "rH": {"type": "ShaderNodeValToRGB", "ramp": [[0.0, "#000000"], [0.12, "#ffffff"]]},
        "rH2": {"type": "ShaderNodeValToRGB", "ramp": [[0.0, "#000000"], [0.12, "#ffffff"]]},
        "top": {"type": "ShaderNodeMath", "props": {"operation": "GREATER_THAN"}, "in": {1: 0.42}},
        "lash": {"type": "ShaderNodeMath", "props": {"operation": "MULTIPLY"}},
        "mixP": {"type": "ShaderNodeMix", "props": {"data_type": "RGBA"}, "in": {"B": [0.06, 0.03, 0.02, 1]}},
        "mixL": {"type": "ShaderNodeMix", "props": {"data_type": "RGBA"}, "in": {"B": [0.03, 0.02, 0.03, 1]}},
        "hl": {"type": "ShaderNodeMath", "props": {"operation": "MAXIMUM"}},
        "mixH": {"type": "ShaderNodeMix", "props": {"data_type": "RGBA"}, "in": {"B": [1, 1, 1, 1]}},
    }, "links": [
        "tc.UV -> mO.Vector", "tc.UV -> mI.Vector", "tc.UV -> mP.Vector", "tc.UV -> mH.Vector", "tc.UV -> mH2.Vector", "tc.UV -> sep.Vector",
        "mO.Vector -> gO.Vector", "mI.Vector -> gI.Vector", "mP.Vector -> gP.Vector", "mH.Vector -> gH.Vector", "mH2.Vector -> gH2.Vector",
        "gI.Fac -> rI.Fac", "gO.Fac -> rA.Fac", "gO.Fac -> rL.Fac", "gP.Fac -> rP.Fac", "gH.Fac -> rH.Fac", "gH2.Fac -> rH2.Fac",
        "sep.Y -> top.0", "rL.Color -> lash.0", "top.Value -> lash.1",
        "rP.Color -> mixP.Factor", "rI.Color -> mixP.A",
        "rH.Color -> hl.0", "rH2.Color -> hl.1", "hl.Value -> mixH.Factor", "mixP.Result -> mixH.A",
        "lash.Value -> mixL.Factor", "mixH.Result -> mixL.A",
        "mixL.Result -> Principled BSDF.Base Color", "rA.Color -> Principled BSDF.Alpha",
    ]})


def head():
    call("build", {"ops": [
        {"op": "add", "type": "cube", "name": "Head", "size": [0.18, 0.20, 0.22], "at": [0, -0.012, HEAD_Z], "scale": 1.08},
        {"op": "mod", "obj": "Head", "type": "MIRROR", "axis": "X"},
        {"op": "mesh", "obj": "Head", "steps": [
            # local x +-0.09, y +-0.10, z +-0.11
            {"cut": {"axis": "x", "at": [0.5, 0.75]}}, {"cut": {"axis": "y", "at": [0.25, 0.5, 0.75]}},
            {"cut": {"axis": "z", "at": [0.25, 0.5, 0.75]}}, {"half": "+x"},
            # anime face: narrow V jaw, chin point forward/down, cheeks soft, big cranium, flat-ish face plane
            {"select": "z<-0.05", "mode": "verts"}, {"scale": [0.78, 0.92, 1], "pivot": [0, 0, 0]},
            {"select": "z<-0.1", "mode": "verts"}, {"scale": [0.6, 0.85, 1], "pivot": [0, 0, 0]},
            {"select": "z<-0.1 and y<-0.04", "mode": "verts"}, {"move": [0, -0.012, -0.03], "falloff": 0.05},
            {"select": "z<-0.1 and y>0.04", "mode": "verts"}, {"move": [0, 0, 0.03], "falloff": 0.05},
            {"select": "y>0.09 and z>-0.03", "mode": "verts"}, {"move": [0, 0.01, 0], "falloff": 0.08},
            {"select": "y<-0.09 and abs(z)<0.06", "mode": "verts"}, {"move": [0, 0.01, 0], "falloff": 0.04},
            {"select": "none"}]},
        {"op": "mod", "obj": "Head", "type": "CAST", "factor": 0.8, "index": 1},
        {"op": "mod", "obj": "Head", "type": "SUBSURF", "levels": 2},
        {"op": "shade", "obj": "Head"},
        {"op": "material", "name": "Skin", "assign": "Head"},
        {"op": "apply_transform", "obj": "Head", "scale": True},
    ]})
    eye_material()
    call("build", {"ops": [
        # one eye plate at x=0.045 → MIRROR about its origin (x=0) → SHRINKWRAP projected along +Y onto the face
        {"op": "add", "type": "grid", "name": "Eyes", "x_segments": 14, "y_segments": 14, "size": [0.062, 0.073, 0], "rot": [90, 0, 0],
         "at": [0, -0.16, HEAD_Z - 0.022], "material": "Eye"},
        {"op": "mesh", "obj": "Eyes", "steps": [{"select": "all", "mode": "verts"}, {"move": [0.047, 0, 0]}, {"select": "none"}]},
        {"op": "mod", "obj": "Eyes", "type": "MIRROR", "axis": "X", "clip": False},
        {"op": "mod", "obj": "Eyes", "type": "SHRINKWRAP", "target": "Head", "wrap_method": "PROJECT", "use_project_z": True,
         "use_negative_direction": True, "use_positive_direction": True, "offset": 0.001},
        {"op": "set", "obj": "Eyes", "props": {"modifiers[\"Mirror\"].use_mirror_u": True}},   # same highlight side on both eyes
        {"op": "material", "name": "Eye", "assign": "Eyes"},
    ]})
    look(["Head", "Eyes"], views=("front", "right", "persp"), save="cg_head.jpg")


def scene():
    """studio: big soft key, cool rim, fill, grey world, floor with contact shadow, AgX Punchy, portrait camera"""
    call("python", {"code": """sc = C.scene
for o in [o for o in D.objects if o.name in ('Key', 'Rim', 'Fill', 'Cam', 'Floor')]: D.objects.remove(o)
def aim(o, t): o.rotation_euler = (Vector(t) - o.location).to_track_quat('-Z', 'Y').to_euler()
for n, (e, loc, sz, col) in {'Key': (450, (1.6, -2.6, 2.9), 2.5, (1, 0.95, 0.9)), 'Rim': (350, (-1.8, 2.0, 2.6), 2.0, (0.75, 0.82, 1)),
                             'Fill': (120, (-2.6, -1.6, 1.2), 3.0, (0.9, 0.9, 1))}.items():
    l = D.lights.get(n) or D.lights.new(n, 'AREA'); l.energy = e; l.size = sz; l.color = col
    o = D.objects.new(n, l); sc.collection.objects.link(o); o.location = loc; aim(o, (0, 0, 0.9))
cam = D.objects.new('Cam', D.cameras.get('Cam') or D.cameras.new('Cam')); cam.data.lens = 70; sc.collection.objects.link(cam)
cam.location = (1.35, -5.0, 1.35); aim(cam, (0, 0, 0.82)); sc.camera = cam
fl = D.objects.new('Floor', D.meshes.get('Floor') or D.meshes.new('Floor')); sc.collection.objects.link(fl)
if not fl.data.vertices:
    bm = bmesh.new(); bmesh.ops.create_circle(bm, cap_ends=True, segments=64, radius=8); bm.to_mesh(fl.data)
m = D.materials.get('FloorMat') or D.materials.new('FloorMat'); m.diffuse_color = (0.75, 0.72, 0.78, 1)
m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.5, 0.47, 0.55, 1)
m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.6
if not fl.data.materials: fl.data.materials.append(m)
w = sc.world or D.worlds.new('World'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.32, 0.30, 0.36, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 1.0
sc.render.engine = 'BLENDER_EEVEE'; sc.eevee.taa_render_samples = 64; sc.view_settings.look = 'AgX - Punchy'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1200, 1600, 100
'ok'"""})


# arm-local coordinate: distance along the A-pose arm from the shoulder cap (body-local cage coords)
T_ARM = f"((x-0.175)*{ARM_DIR[0]:.4f}+(z-0.175)*{ARM_DIR[2]:.4f})"


def clothes():
    pleat = lambda z, a, ztol=0.004: [  # one ring of the skirt: even columns out, odd columns in (radial scale about the axis)
        {"select": f"round(atan2(y,x)/{2 * math.pi / 32:.5f})%2==0 and near(z,{z},{ztol})", "mode": "verts"},
        {"scale": [1 + a, 1 + a, 1], "pivot": [0, 0, 0]},
        {"select": f"round(atan2(y,x)/{2 * math.pi / 32:.5f})%2==1 and near(z,{z},{ztol})", "mode": "verts"},
        {"scale": [1 - a * 0.4, 1 - a * 0.4, 1], "pivot": [0, 0, 0]}]
    call("build", {"ops": [
        # ---- STOCKINGS: the leg faces below mid-thigh, offset 3 mm out from the FINAL skin, 1.5 mm shell, thicker top band
        {"op": "dup", "obj": "Body", "linked": False, "name": "Stockings"},
        {"op": "mesh", "obj": "Stockings", "steps": [
            {"select": "z>-0.45"}, {"delete": "faces"},
            {"cut": {"co": [0, 0, -0.475], "no": [0, 0, 1]}},
            {"select": "z>-0.476", "mode": "verts"}, {"scale": [1.04, 1.04, 1]}, {"select": "none"}]},
        {"op": "mod", "obj": "Stockings", "type": "DISPLACE", "name": "Offset", "strength": 0.003, "mid_level": 0},
        {"op": "mod", "obj": "Stockings", "type": "SOLIDIFY", "thickness": 0.0015, "offset": 1},
        {"op": "material", "name": "Stocking", "color": "#17151c", "roughness": 0.55, "assign": "Stockings"},
        {"op": "material", "name": "StockingBand", "color": "#0e0d12", "roughness": 0.7, "assign": "Stockings", "faces": "z>-0.476"},
        # ---- SHOES: simple loafers, the foot + ankle faces pushed out 7 mm
        {"op": "dup", "obj": "Body", "linked": False, "name": "Shoes"},
        {"op": "mesh", "obj": "Shoes", "steps": [{"select": "z>-0.985"}, {"delete": "faces"}, {"select": "none"}]},
        {"op": "mod", "obj": "Shoes", "type": "DISPLACE", "name": "Offset", "strength": 0.008, "mid_level": 0},
        {"op": "mod", "obj": "Shoes", "type": "SOLIDIFY", "thickness": 0.003, "offset": 1},
        {"op": "material", "name": "Shoe", "color": "#3a2621", "roughness": 0.35, "coat": 0.5, "assign": "Shoes"},
        # ---- SKIRT: open cone, 32 columns, pleats = alternate columns pushed out/in, growing toward the hem
        {"op": "add", "type": "cone", "name": "Skirt", "radius": 0.205, "radius2": 0.148, "depth": 0.285, "segments": 32, "caps": False,
         "at": [0, 0.008, 0.8125]},
        {"op": "mesh", "obj": "Skirt", "steps": [
            {"cut": {"axis": "z", "at": [0.25, 0.5, 0.75, 0.92]}},
            *pleat(-0.071, 0.03), *pleat(0.0, 0.025), *pleat(0.071, 0.015), *pleat(-0.1425, 0.07), *pleat(0.12, 0.008),
            {"select": "z<-0.14", "mode": "verts"}, {"scale": [1.15, 1.15, 1], "pivot": [0, 0, 0]},   # flare below the hoodie hem
            {"select": "all", "mode": "verts"}, {"scale": [1, 0.76, 1], "pivot": [0, 0, 0]},
            {"select": "y>0.05 and z<0", "mode": "verts"}, {"move": [0, 0.015, 0], "falloff": 0.12},  # room for the seat
            {"select": "none"}]},
        {"op": "mod", "obj": "Skirt", "type": "SUBSURF", "levels": 1},
        {"op": "mod", "obj": "Skirt", "type": "SOLIDIFY", "thickness": 0.004, "offset": 1},
        {"op": "shade", "obj": "Skirt"},
        {"op": "material", "name": "SkirtCloth", "color": "#262a44", "roughness": 0.75, "assign": "Skirt"},
    ]})
    call("build", {"ops": [
        # ---- HOODIE: torso + arms of the body cage, legs/neck/hands removed, hem + sleeves extended, inflated 4 cm
        {"op": "dup", "obj": "Body", "linked": False, "name": "Hoodie"},
        {"op": "mesh", "obj": "Hoodie", "steps": [
            {"select": "z<-0.265"}, {"delete": "faces"},
            {"select": "z>0.275 and x<0.05"}, {"delete": "faces"},
            {"select": f"x>0.2 and {T_ARM}>0.475"}, {"delete": "faces"},
            # hem: the open bottom ring → drop 5 cm + flare, then a gathered band
            {"select": "boundary", "mode": "edges"}, {"select": "sel and z<-0.26", "mode": "edges"},
            # (body-local z -0.27 = world 0.80; DISPLACE adds ~4 cm downward at the rim → hem ends near world 0.74)
            {"extrude": [0, 0, -0.02]}, {"align": {"z": -0.29}}, {"scale": [1.12, 1.45, 1], "pivot": "origin"},
            {"extrude": [0, 0, -0.025]}, {"align": {"z": -0.315}}, {"scale": [1.0, 1.0, 1], "pivot": "origin"},
            # fold the band inside: the rim is then a closed edge whose normals all point down, so DISPLACE moves it evenly
            {"extrude": [0, 0, -0.004]}, {"scale": [0.92, 0.9, 1], "pivot": "origin"}, {"extrude": [0, 0, 0.025]},
            # sleeves: extend past the wrist over the hand (sweater paws), gathered cuff
            {"select": "boundary", "mode": "edges"}, {"select": f"sel and {T_ARM}>0.46", "mode": "edges"},
            {"extrude": [ARM_DIR[0] * 0.08, 0, ARM_DIR[2] * 0.08]}, {"scale": [1.15, 1.2, 1.15]},
            {"extrude": [ARM_DIR[0] * 0.035, 0, ARM_DIR[2] * 0.035]}, {"scale": [0.85, 0.85, 0.85]},
            {"extrude": [ARM_DIR[0] * 0.003, 0, ARM_DIR[2] * 0.003]}, {"scale": [0.8, 0.8, 0.8]},
            {"extrude": [-ARM_DIR[0] * 0.03, 0, -ARM_DIR[2] * 0.03]},
            # dropped shoulders: shoulder line out + down
            {"select": "z>0.2 and x>0.1 and x<0.2", "mode": "verts"}, {"move": [0.015, 0, -0.012], "falloff": 0.06},
            {"select": "none"}]},
        {"op": "mod", "obj": "Hoodie", "type": "DISPLACE", "name": "Loose", "strength": 0.036, "mid_level": 0, "index": 1},
        {"op": "mod", "obj": "Hoodie", "type": "SOLIDIFY", "thickness": 0.007, "offset": 1, "use_even_offset": False},
        {"op": "material", "name": "HoodieCloth", "color": "#a48ad6", "roughness": 0.85, "inputs": {"Sheen Weight": 0.5}, "assign": "Hoodie"},
        {"op": "material", "name": "HoodieRib", "color": "#9278c8", "roughness": 0.9, "assign": "Hoodie",
         "faces": f"z<-0.295 or (x>0.2 and {T_ARM}>0.54)"},
    ]})
    look(["Body", "Head", "Stockings", "Shoes", "Skirt", "Hoodie"], views=("front", "right", "back", "persp"), save="cg_clothes.jpg")


def taper(obj, radii, tilt=None):
    """per-point radius (and tilt) on a curve's first spline"""
    call("python", {"code": f"""sp = D.objects['{obj}'].data.splines[0]
pts = sp.bezier_points if sp.type == 'BEZIER' else sp.points
for p, r in zip(pts, {list(radii)}): p.radius = r
for p, t in zip(pts, {list(tilt or [])}): p.tilt = math.radians(t)
len(pts)"""}, show=False)


def hair():
    """chunky shell hair: the head cage copied → face removed → bangs + bob extruded from the hairline,
    every other tip pulled up = pointed anime clumps, odd columns pressed in = clump grooves.
    Side locks = flattened bent cones, ahoge = tapered curve. Cat ears = flattened cones with an inset inner ear. Tail = curve."""
    zig = lambda cond, d: [{"select": f"sel and {cond}", "mode": "verts"}, {"move": d}]
    call("build", {"ops": [
        {"op": "dup", "obj": "Head", "linked": False, "name": "Hair"},
        {"op": "mesh", "obj": "Hair", "steps": [
            # head cage (local): x 0..0.097, y -0.108..0.119, z -0.151..0.119. 1.2 cm columns = clumps
            {"cut": {"axis": "x", "at": [0.0122, 0.0243, 0.0365, 0.061, 0.0729, 0.085], "abs": True}},
            {"cut": {"axis": "y", "at": [-0.08], "abs": True}},
            {"select": "y<-0.06 and z<0.05"}, {"delete": "faces"},          # face
            {"select": "z<-0.1"}, {"delete": "faces"},                       # underside / neck
            # bangs: the front hairline drops over the forehead to the top of the eyes, tips zig-zag
            {"select": "boundary", "mode": "edges"}, {"select": "sel and y<-0.07 and z>0.05", "mode": "edges"},
            {"extrude": [0, -0.014, -0.045]}, {"extrude": [0, -0.004, -0.035]},
            *zig("round(x/0.0122)%2==1", [0, 0.004, 0.034]),
            # side sheet in front of the (absent) human ear
            {"select": "boundary", "mode": "edges"}, {"select": "sel and y<-0.04 and y>-0.075 and z<0.04 and z>-0.09", "mode": "edges"},
            {"extrude": [0.004, -0.016, -0.012]},
            # bob at the back: drop to the nape, flare, zig-zag tips
            {"select": "boundary", "mode": "edges"}, {"select": "sel and y>-0.04 and z<-0.08", "mode": "edges"},
            {"extrude": [0, 0.014, -0.06]}, {"scale": [1.08, 1.08, 1]}, {"extrude": [0, 0.008, -0.04]}, {"scale": [1.04, 1.04, 1]},
            *zig("round(atan2(y,x)/0.2)%2==1", [0, 0, 0.035]),
            # clump grooves: every other column pressed toward the skull centre
            {"select": "round(x/0.0122)%2==1 and z>-0.09", "mode": "verts"}, {"scale": 0.955, "pivot": [0, 0, -0.02]},
            {"select": "none"}]},
        {"op": "mod", "obj": "Hair", "type": "DISPLACE", "name": "Lift", "strength": 0.006, "mid_level": 0, "index": 2},
        {"op": "mod", "obj": "Hair", "type": "SOLIDIFY", "thickness": 0.012, "offset": 1, "use_even_offset": False},  # even offset spikes the zig-zag tips
        {"op": "material", "name": "HairMat", "color": "#3e2a52", "roughness": 0.62, "coat": 0, "inputs": {"Specular IOR Level": 0.3}, "assign": "Hair"},
        # side locks framing the face: a flattened 6-sided cone, bent forward
        {"op": "add", "type": "cone", "name": "SideLock", "radius": 0.03, "radius2": 0.004, "depth": 0.17, "segments": 6, "rot": [180, 0, 0],
         "at": [0.086, -0.07, HEAD_Z - 0.065]},
        {"op": "mesh", "obj": "SideLock", "steps": [{"select": "all", "mode": "verts"}, {"scale": [0.8, 0.42, 1]},
                                                    {"cut": {"axis": "z", "n": 3}}, {"select": "none"}]},
        {"op": "mod", "obj": "SideLock", "type": "SIMPLE_DEFORM", "method": "bend", "angle": -25, "axis": "X"},
        {"op": "mod", "obj": "SideLock", "type": "SUBSURF", "levels": 2},
        {"op": "shade", "obj": "SideLock"},
        {"op": "set", "obj": "SideLock", "props": {"rot": [180, 8, -12]}},
        {"op": "material", "name": "HairMat", "assign": "SideLock"},
        {"op": "dup", "obj": "SideLock", "mirror": "x", "name": "SideLock.R"},
        {"op": "set", "obj": "SideLock.R", "props": {"rot": [180, -8, 12]}},   # dup mirror keeps the euler: mirror it by hand
        # ahoge: one cheeky strand on top
        {"op": "add", "type": "curve", "name": "Ahoge", "points": [[0, -0.02, HEAD_Z + 0.135], [0.005, -0.05, HEAD_Z + 0.19],
                                                                   [0.01, -0.015, HEAD_Z + 0.2], [0.012, 0.01, HEAD_Z + 0.18]], "bevel": 0.006},
        {"op": "material", "name": "HairMat", "assign": "Ahoge"},
        # cat ears: flattened 8-sided cone, inner ear inset + pushed in, tilted out and back
        {"op": "add", "type": "cone", "name": "Ear", "radius": 0.042, "radius2": 0.0, "depth": 0.095, "segments": 8, "at": [0, 0, 0]},
        {"op": "mesh", "obj": "Ear", "steps": [
            {"select": "all", "mode": "verts"}, {"scale": [1, 0.42, 1]},
            {"cut": {"axis": "z", "at": [0.3, 0.6]}},
            {"select": "ny<-0.5 and z<0.03 and z>-0.045"}, {"inset": 0.006}, {"extrude": -0.007},
            {"select": "none"}]},
        {"op": "mod", "obj": "Ear", "type": "SUBSURF", "levels": 2},
        {"op": "shade", "obj": "Ear"},
        {"op": "material", "name": "HairMat", "assign": "Ear"},
        {"op": "material", "name": "InnerEar", "color": "#f0a7b5", "roughness": 0.6, "assign": "Ear", "faces": "ny<-0.5 and z<0.03 and z>-0.045 and y>-0.012"},
        {"op": "set", "obj": "Ear", "props": {"location": [0.072, 0.0, HEAD_Z + 0.16], "rot": [-8, 22, 14]}},
        {"op": "place", "obj": "Ear", "on": "Hair", "from": "top", "offset": 0.018},
        {"op": "dup", "obj": "Ear", "mirror": "x", "name": "Ear.R"},
        {"op": "set", "obj": "Ear.R", "props": {"rot": [-8, -22, -14]}},
        # tail: from the lower back, out under the hoodie hem, S-curve up
        {"op": "add", "type": "curve", "name": "Tail", "points": [[0, 0.05, 0.80], [0, 0.15, 0.70], [0.05, 0.3, 0.665], [0.13, 0.42, 0.76],
                                                                  [0.16, 0.44, 0.93], [0.12, 0.40, 1.05]], "bevel": 0.026, "bevel_res": 4},
        {"op": "material", "name": "HairMat", "assign": "Tail"},
    ]})
    taper("Ahoge", [1.0, 0.8, 0.5, 0.05])
    taper("Tail", [0.8, 1.0, 1.0, 0.95, 0.9, 0.35])
    look(["Head", "Eyes", "Hair", "SideLock*", "Ahoge", "Ear*"], views=("front", "right", "back", "persp"), save="cg_hair.jpg")


def details():
    """hood lying on the back + collar roll, kangaroo pocket, drawstrings, cat mouth, blush"""
    call("build", {"ops": [
        # hood: half an ellipsoid lying on the upper back (open side against the body), center seam pressed in
        {"op": "add", "type": "uv_sphere", "name": "Hood", "radius": 0.15, "segments": 16, "rings": 10, "at": [0, 0.13, 1.19]},
        {"op": "mesh", "obj": "Hood", "steps": [
            {"select": "all", "mode": "verts"}, {"scale": [0.95, 0.3, 0.95]},
            {"select": "z<0", "mode": "verts"}, {"scale": [0.55, 1, 1], "pivot": [0, 0, 0], "falloff": 0.12},   # teardrop: point at the bottom
            {"select": "z<-0.12", "mode": "verts"}, {"move": [0, 0, -0.02], "falloff": 0.05},
            {"select": "y<-0.005", "mode": "verts"}, {"delete": "verts"},
            {"select": "abs(x)<0.01 and y>0.04", "mode": "verts"}, {"move": [0, -0.008, 0], "falloff": 0.03},
            {"select": "z>0.08 and y>0.02", "mode": "verts"}, {"move": [0, 0.012, 0.01], "falloff": 0.08},
            {"select": "z<-0.1", "mode": "verts"}, {"move": [0, -0.01, 0.02], "falloff": 0.06},
            {"select": "none"}]},
        {"op": "mod", "obj": "Hood", "type": "SUBSURF", "levels": 2},
        {"op": "mod", "obj": "Hood", "type": "SOLIDIFY", "thickness": 0.008, "offset": 1, "use_even_offset": False},
        {"op": "shade", "obj": "Hood"},
        {"op": "material", "name": "HoodieCloth", "assign": "Hood"},
        # collar roll: the bunched hood edge wrapping the back of the neck, open at the front
        {"op": "add", "type": "curve", "name": "HoodRoll", "points": [[-0.075, -0.075, 1.30], [-0.115, 0.0, 1.315], [-0.08, 0.1, 1.33], [0, 0.135, 1.335],
                                                                      [0.08, 0.1, 1.33], [0.115, 0.0, 1.315], [0.075, -0.075, 1.30]], "bevel": 0.02},
        {"op": "material", "name": "HoodieCloth", "assign": "HoodRoll"},
        # kangaroo pocket: trapezoid panel shrinkwrapped onto the hoodie belly
        {"op": "add", "type": "grid", "name": "Pocket", "x_segments": 8, "y_segments": 4, "size": [0.27, 0.12, 0], "rot": [90, 0, 0],
         "at": [0, -0.25, 0.87]},
        {"op": "mesh", "obj": "Pocket", "steps": [{"select": "y>0.05", "mode": "verts"}, {"scale": [0.72, 1, 1]}, {"select": "none"}]},
        {"op": "mod", "obj": "Pocket", "type": "SHRINKWRAP", "target": "Hoodie", "wrap_method": "PROJECT", "use_project_z": True,
         "use_negative_direction": True, "use_positive_direction": True, "offset": 0.007},
        {"op": "mod", "obj": "Pocket", "type": "SOLIDIFY", "thickness": 0.005, "offset": 1, "use_even_offset": False},
        {"op": "mod", "obj": "Pocket", "type": "BEVEL", "width": 0.002, "segments": 2},
        {"op": "shade", "obj": "Pocket"},
        {"op": "material", "name": "HoodieCloth", "assign": "Pocket"},
        # drawstrings from the collar, hanging over the chest, shrinkwrapped to sit on the cloth
        {"op": "add", "type": "curve", "name": "String", "points": [[0.035, -0.12, 1.29], [0.04, -0.16, 1.22], [0.036, -0.17, 1.15], [0.042, -0.165, 1.10]],
         "bevel": 0.0035},
        {"op": "mod", "obj": "String", "type": "SHRINKWRAP", "target": "Hoodie", "offset": 0.005},
        {"op": "material", "name": "StringMat", "color": "#f6f3fa", "roughness": 0.6, "assign": "String"},
        {"op": "dup", "obj": "String", "mirror": "x", "name": "String.R"},
        # cat mouth ":3", shrinkwrapped onto the face
        {"op": "add", "type": "curve", "name": "Mouth", "points": [[-0.011, -0.2, HEAD_Z - 0.081], [-0.0055, -0.2, HEAD_Z - 0.087], [0, -0.2, HEAD_Z - 0.082],
                                                                   [0.0055, -0.2, HEAD_Z - 0.087], [0.011, -0.2, HEAD_Z - 0.081]], "bevel": 0.0011},
        {"op": "mod", "obj": "Mouth", "type": "SHRINKWRAP", "target": "Head", "wrap_method": "PROJECT", "use_project_y": True,
         "use_negative_direction": True, "use_positive_direction": True, "offset": 0.0006},
        {"op": "material", "name": "MouthMat", "color": "#5a2a2a", "roughness": 0.5, "assign": "Mouth"},
        # blush: soft pink ellipse decal under each eye (MIRROR about the origin), alpha from a spherical gradient
        {"op": "add", "type": "grid", "name": "Blush", "x_segments": 6, "y_segments": 4, "size": [0.034, 0.016, 0], "rot": [90, 0, 0],
         "at": [0, -0.2, HEAD_Z - 0.06]},
        {"op": "mesh", "obj": "Blush", "steps": [{"select": "all", "mode": "verts"}, {"move": [0.054, 0, 0]}, {"select": "none"}]},
        {"op": "mod", "obj": "Blush", "type": "MIRROR", "axis": "X", "clip": False},
        {"op": "mod", "obj": "Blush", "type": "SHRINKWRAP", "target": "Head", "wrap_method": "PROJECT", "use_project_z": True,
         "use_negative_direction": True, "use_positive_direction": True, "offset": 0.0007},
        {"op": "material", "name": "BlushMat", "color": "#ff8a9a", "roughness": 0.6, "assign": "Blush"},
    ]})
    call("nodes", {"tree": "material:BlushMat", "nodes": {
        "tc": {"type": "ShaderNodeTexCoord"},
        "m": {"type": "ShaderNodeMapping", "in": {"Location": [-1, -1, 0], "Scale": [2, 2, 1]}},
        "g": {"type": "ShaderNodeTexGradient", "props": {"gradient_type": "SPHERICAL"}},
        "r": {"type": "ShaderNodeValToRGB", "ramp": [[0.0, "#000000"], [0.7, "#8c8c8c"]]}},
        "links": ["tc.UV -> m.Vector", "m.Vector -> g.Vector", "g.Fac -> r.Fac", "r.Color -> Principled BSDF.Alpha"]})
    taper("String", [1, 1, 1, 1.9])   # knotted ends instead of separate aglets
    look(["Body", "Head", "Eyes", "Hair", "SideLock*", "Ear*", "Ahoge", "Tail", "Hoodie", "Hood", "HoodRoll", "Pocket", "String*", "Skirt",
          "Stockings", "Shoes", "Mouth", "Blush"], views=("front", "right", "back", "persp"), size=480, save="cg_all.jpg")


CHAR = ["Body", "Head", "Eyes", "Hair", "SideLock", "SideLock.R", "Ear", "Ear.R", "Ahoge", "Tail", "Hoodie", "Hood", "HoodRoll", "Pocket",
        "String", "String.R", "Skirt", "Stockings", "Shoes", "Mouth", "Blush"]
HEAD_PARTS = ["Head", "Eyes", "Hair", "SideLock", "SideLock.R", "Ear", "Ear.R", "Ahoge", "Mouth", "Blush"]


def rig():
    """ground the character, then an armature from joint points measured on the evaluated body (python slices of the
    final verts: leg centroids at hip/knee/ankle heights, arm centroids along the A-pose direction)"""
    r = call("python", {"code": "o = D.objects['Shoes']; e = o.evaluated_get(C.evaluated_depsgraph_get())\n"
                                "round(min((o.matrix_world @ v.co).z for v in e.to_mesh().vertices), 4)"}, show=False)
    g = float(r["content"][0]["text"].strip().split()[-1])
    call("build", {"ops": [{"op": "ground", "obj": CHAR}]})
    J = lambda x, y, z: [x, y, round(z - g, 4)]
    TAIL = [[0, 0.05, 0.80], [0, 0.15, 0.70], [0.05, 0.3, 0.665], [0.13, 0.42, 0.76], [0.16, 0.44, 0.93], [0.12, 0.40, 1.05]]
    call("build", {"ops": [
        {"op": "armature", "name": "Rig", "bones": [
            {"name": "Root", "head": [0, 0, 0], "tail": [0, 0.15, 0], "deform": False},
            {"names": ["Hips", "Chest", "Neck", "HeadB"], "chain": [J(0, 0.005, 0.86), J(0, 0.005, 1.04), J(0, 0, 1.25), J(0, -0.005, 1.37),
                                                                     J(0, -0.005, 1.62)], "parent": "Root"},
            {"names": ["Thigh.L", "Shin.L", "Foot.L"], "chain": [J(0.095, 0.005, 0.84), J(0.085, -0.008, 0.46), J(0.079, 0.008, 0.09),
                                                                  J(0.079, -0.12, 0.045)], "parent": "Hips"},
            {"name": "Shoulder.L", "head": J(0.03, 0, 1.27), "tail": J(0.17, 0, 1.258), "parent": "Chest"},
            {"names": ["UpperArm.L", "Forearm.L", "Hand.L"], "chain": [J(0.186, 0, 1.256), J(0.374, 0, 1.076), J(0.531, 0, 0.945),
                                                                        J(0.65, 0, 0.845)], "parent": "Shoulder.L"},
            {"names": [f"Tail{i}" for i in range(1, 6)], "chain": [J(*p) for p in TAIL], "parent": "Hips"},
        ]},
        {"op": "skin", "obj": ["Body", "Hoodie", "Stockings", "Shoes"], "to": "Rig"},
        {"op": "skin", "obj": HEAD_PARTS, "to": "Rig", "bone": "HeadB"},
        {"op": "skin", "obj": ["Hood", "HoodRoll", "String", "String.R", "Pocket"], "to": "Rig", "bone": "Chest"},
        {"op": "skin", "obj": "Skirt", "to": "Rig", "bone": "Hips"},
        # tail: curve → mesh, weld the doubled seam, cap the ends, then auto weights on the tail chain
        {"op": "convert", "obj": "Tail", "to": "MESH"},
        {"op": "mesh", "obj": "Tail", "steps": [{"select": "all"}, {"merge": 0.0001}, {"select": "boundary", "mode": "edges"}, {"fill": True},
                                                {"select": "none"}]},
        {"op": "mod", "obj": "Tail", "type": "SUBSURF", "levels": 1},
        {"op": "skin", "obj": "Tail", "to": "Rig"},
    ]})
    look("Rig", views=("front", "right"), save="cg_bones.jpg", bones=True)


# relaxed contrapposto: weight on the left leg (hips shift + tilt), right knee bent and turned in, shoulders counter-tilt,
# head tilted, arms hanging forward with soft elbows (sweater paws in front of the thighs), tail curled.
# Rotations are given about WORLD axes at rest and converted into each bone's rest frame (the arm bones carry a roll).
POSE = {
    "Hips": [("y", -4)], "Chest": [("y", 6), ("z", 4)], "Neck": [("y", 4)], "HeadB": [("y", 9), ("x", 1), ("z", -8)],
    "Thigh.L": [("y", 4), ("x", -2)], "Thigh.R": [("y", 2), ("x", -12), ("z", 8)], "Shin.R": [("x", 24)], "Foot.R": [("x", -10)],
    "Shin.L": [("x", 3)],
    "UpperArm.L": [("y", 27), ("x", -12)], "Forearm.L": [("x", -28), ("y", 6)], "Hand.L": [("x", -15)],
    "UpperArm.R": [("y", -29), ("x", -8)], "Forearm.R": [("x", -20), ("y", -4)], "Hand.R": [("x", -10)],
    "Tail2": [("z", 12)], "Tail3": [("z", 14)], "Tail4": [("z", 16), ("x", -8)], "Tail5": [("z", 20)],
}
HIPS_SHIFT = [0.018, -0.006, 0]   # world x (toward the standing leg), z down a little


def pose():
    call("python", {"code": f"""from mathutils import Quaternion
r = D.objects['Rig']
for pb in r.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
for name, rots in {POSE!r}.items():
    pb = r.pose.bones[name]; M = (r.matrix_world @ r.data.bones[name].matrix_local).to_3x3().normalized()
    q = Quaternion()
    for ax, deg in rots:
        w = Vector({{'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}}[ax])
        q = Quaternion(M.transposed() @ w, math.radians(deg)) @ q
    pb.rotation_quaternion = q
hx, hz = {HIPS_SHIFT[0]}, {HIPS_SHIFT[1]}
r.pose.bones['Hips'].location = (hx, hz, 0)   # Hips local x = world x, local y = world z
C.view_layer.update(); 'posed'"""})
    look(CHAR, views=("front", "right", "back", "persp"), save="cg_pose.jpg", size=480)


def material():
    """fabric looks: hoodie sheen + fine knit bump + soft cloth wrinkles (CLOUDS displace), rib bands on hem/cuffs,
    sheer stockings (skin shows where the surface faces the camera: Layer Weight Facing), pleated skirt twill, skin SSS"""
    call("nodes", {"tree": "material:HoodieCloth", "nodes": {
        "tc": {"type": "ShaderNodeTexCoord"}, "n": {"type": "ShaderNodeTexNoise", "in": {"Scale": 260, "Detail": 4}},
        "b": {"type": "ShaderNodeBump", "in": {"Strength": 0.08, "Distance": 0.001}},
        "Principled BSDF": {"in": {"Sheen Weight": 0.6, "Sheen Tint": [1, 0.95, 1, 1], "Roughness": 0.85}}},
        "links": ["tc.Object -> n.Vector", "n.Fac -> b.Height", "b.Normal -> Principled BSDF.Normal"]})
    call("nodes", {"tree": "material:HoodieRib", "nodes": {
        "tc": {"type": "ShaderNodeTexCoord"}, "w": {"type": "ShaderNodeTexWave", "props": {"bands_direction": "X"}, "in": {"Scale": 90}},
        "b": {"type": "ShaderNodeBump", "in": {"Strength": 0.5, "Distance": 0.003}},
        "Principled BSDF": {"in": {"Sheen Weight": 0.6, "Roughness": 0.9}}},
        "links": ["tc.Object -> w.Vector", "w.Fac -> b.Height", "b.Normal -> Principled BSDF.Normal"]})
    call("nodes", {"tree": "material:Stocking", "nodes": {
        "lw": {"type": "ShaderNodeLayerWeight", "in": {"Blend": 0.55}},
        "r": {"type": "ShaderNodeValToRGB", "ramp": [[0.0, "#050407"], [0.6, "#0f0d11"], [1.0, "#2a1f22"]]},
        "Principled BSDF": {"in": {"Roughness": 0.6, "Sheen Weight": 0.35, "Specular IOR Level": 0.35}}},
        "links": ["lw.Facing -> r.Fac", "r.Color -> Principled BSDF.Base Color"]})
    call("nodes", {"tree": "material:Stocking", "nodes": {"inv": {"type": "ShaderNodeMath", "props": {"operation": "SUBTRACT"}, "in": {0: 1.0}}},
                   "links": ["lw.Facing -> inv.1", "inv.Value -> r.Fac"]})
    call("nodes", {"tree": "material:SkirtCloth", "nodes": {
        "tc": {"type": "ShaderNodeTexCoord"}, "w": {"type": "ShaderNodeTexWave", "props": {"bands_direction": "DIAGONAL"}, "in": {"Scale": 160}},
        "b": {"type": "ShaderNodeBump", "in": {"Strength": 0.25, "Distance": 0.002}},
        "Principled BSDF": {"in": {"Sheen Weight": 0.4, "Roughness": 0.75}}},
        "links": ["tc.Object -> w.Vector", "w.Fac -> b.Height", "b.Normal -> Principled BSDF.Normal"]})
    call("build", {"ops": [
        {"op": "material", "name": "Skin", "color": "#f6cdb8", "roughness": 0.5, "inputs": {"Subsurface Weight": 0.25, "Subsurface Radius": [1, 0.4, 0.25],
                                                                                         "Subsurface Scale": 0.01}},
        {"op": "material", "name": "SkirtCloth", "color": "#2b3052"},
    ]})
    call("python", {"code": """t = D.textures.get('Folds') or D.textures.new('Folds', 'CLOUDS'); t.noise_scale = 0.09; t.noise_depth = 1
o = D.objects['Hoodie']
m = o.modifiers.get('Folds') or o.modifiers.new('Folds', 'DISPLACE'); m.texture = t; m.texture_coords = 'OBJECT'; m.strength = 0.02; m.mid_level = 0.5
if o.modifiers.find('Folds') > o.modifiers.find('Solidify'): o.modifiers.move(o.modifiers.find('Folds'), o.modifiers.find('Solidify'))   # wrinkles on the final surface, before the shell
[m.name for m in o.modifiers]"""})


def backdrop():
    """cyclorama (floor curving up into a back wall: no horizon line), portrait camera framed on the figure"""
    call("python", {"code": """for n in ('Floor',):
    if n in D.objects: D.objects.remove(D.objects[n])
bm = bmesh.new(); prof = []
for i in range(9): prof.append((-6 + i, 0.0))
for i in range(1, 9):
    a = math.radians(90 * i / 8); prof.append((2 + 1.5 * math.sin(a), 1.5 - 1.5 * math.cos(a)))
prof.append((3.5, 6.0))
row = [bm.verts.new((-7, y, z)) for y, z in prof]
row2 = [bm.verts.new((7, y, z)) for y, z in prof]
for i in range(len(prof) - 1): bm.faces.new((row[i], row[i + 1], row2[i + 1], row2[i]))
me = D.meshes.new('Floor'); bm.to_mesh(me); fl = D.objects.new('Floor', me); C.scene.collection.objects.link(fl)
for p in me.polygons: p.use_smooth = True
fl.data.materials.append(D.materials['FloorMat'])
D.materials['FloorMat'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.13, 0.12, 0.17, 1)
w = C.scene.world; w.node_tree.nodes['Background'].inputs[0].default_value = (0.2, 0.19, 0.25, 1)
cam = D.objects['Cam']; cam.data.lens = 85; cam.location = (1.25, -4.6, 1.15)
cam.rotation_euler = (Vector((0.02, 0, 0.83)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
k = D.objects['Key']; k.location = (2.2, -2.2, 2.8); k.rotation_euler = (Vector((0, 0, 0.9)) - k.location).to_track_quat('-Z', 'Y').to_euler(); k.data.energy = 380; k.data.size = 1.6; D.objects['Fill'].data.energy = 70; D.objects['Rim'].data.energy = 420
'ok'"""})


def render():
    out = HERE / "catgirl.png"
    call("python", {"code": f"""sc = C.scene; sc.render.resolution_percentage = 100; sc.eevee.taa_render_samples = 64
sc.render.filepath = '{out}'; bpy.ops.render.render(write_still=True); 'ok'"""})
    import subprocess, os
    if out.stat().st_size > 1.5e6:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(out), "-q:v", "3", str(HERE / "catgirl.jpg")], check=True)
    call("session", {"action": "save", "path": str(HERE / "catgirl.blend"), "copy": True})


def new():
    call("session", {"action": "new", "empty": True})


STAGES = {"new": new, "body": body, "head": head, "clothes": clothes, "hair": hair, "details": details, "scene": scene, "rig": rig,
          "pose": pose, "material": material, "backdrop": backdrop, "render": render}
if __name__ == "__main__":
    for s in (sys.argv[1:] or list(STAGES)):
        if s == "look":
            look()
        else:
            STAGES[s]()
