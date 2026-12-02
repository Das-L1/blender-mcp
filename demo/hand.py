#!/usr/bin/env python3
"""Realistic human hand (right hand, adult, ~19 cm wrist crease -> middle fingertip) -> demo/hand.png
Box-modelled cage: palm box with 11 finger/gap columns x 2 rows, each finger EXTRUDED out of a 2x2 face patch
(= 8-sided cross-section) loop by loop from an anatomy table; thumb extruded from the radial side face.
Nails = copied nail-bed faces + SHRINKWRAP/SOLIDIFY. Pose through an armature (auto weights).
Stages: ./hand.py block shape nails material rig pose render   (default: all)
Frame: palm faces -Z (hand lies palm down), fingers point +Y, thumb on -X (right hand). Units: metres."""
import sys, pathlib, json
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

# ---------------------------------------------------------------- anatomy table
PALM = dict(w=0.086, l=0.100, t=0.030)          # width (x), wrist crease -> knuckle line (y), heel thickness (z)
Y0 = PALM["l"] / 2                                # palm front face (local y)
KNUCKLE_T = 0.76                                  # palm wedge: thickness at the knuckles / at the heel
# columns across the knuckle line, radial (-x, thumb side) -> ulnar, 2 mm web gaps; ulnar edge column = hypothenar side.
# Fingers are modelled PARALLEL (exact x/y selections); splay + curl come from the rig.
FINGERS = {  # x0, x1 (column), knuckle setback (arc, middle highest), phalanges P1 P2 P3 (m)
    "Index":  dict(x=(-0.043, -0.023), back=0.005, ph=(0.037, 0.024, 0.021)),
    "Middle": dict(x=(-0.021, -0.001), back=0.000, ph=(0.041, 0.027, 0.022)),
    "Ring":   dict(x=(0.001, 0.020), back=0.004, ph=(0.039, 0.026, 0.021)),
    "Little": dict(x=(0.022, 0.039), back=0.013, ph=(0.031, 0.020, 0.019)),
}
# loop profile along a finger: (phalanx, fraction, width factor, thickness factor, z shift) relative to the base width W0.
# Joint loops bulge (knuckles), shafts between are narrower, the tip ring rises so the PAD bulges below a flat nail side.
PROFILE = [
    (0, 0.35, 1.00, 1.02, 0.0), (0, 0.70, 0.93, 0.95, 0.0), (0, 1.00, 1.02, 1.00, 0.0),    # P1 -> PIP knuckle (wider)
    (1, 0.35, 0.91, 0.90, 0.0), (1, 0.70, 0.87, 0.85, 0.0), (1, 1.00, 0.94, 0.88, 0.0),    # P2 -> DIP knuckle
    (2, 0.25, 0.88, 0.83, 0.0), (2, 0.50, 0.89, 0.83, 0.0), (2, 0.78, 0.86, 0.79, 0.0007),  # P3: fold, cuticle, pad
    (2, 0.92, 0.72, 0.58, 0.0024), (2, 1.00, 0.40, 0.28, 0.0032),                          # tip: soft wedge, pad below
]
PADS = [(0, 0.3, 0.75), (1, 0.3, 0.75), (2, 0.6, 0.85)]  # palm-side pad between the joint creases of each phalanx

def finger_loops(f):
    yb, ph = Y0 - f["back"], f["ph"]
    return yb, [yb + sum(ph[:k]) + ph[k] * fr for k, fr, *_ in PROFILE]

def finger_steps(name, f):
    x0, x1 = f["x"]
    W0 = x1 - x0
    yb, ys = finger_loops(f)
    inx = f"between(x,{x0 - 0.003},{x1 + 0.003})"
    steps = [{"select": f"ny>0.9 and near(y,{yb},2e-4) and between(x,{x0 + 1e-4},{x1 - 1e-4})"}]
    prev = (W0, PALM["t"] * KNUCKLE_T, 0.0)
    for (k, fr, wf, tf, dz), y in zip(PROFILE, ys):
        w, t = W0 * wf, W0 * tf
        steps += [{"extrude": [0, y - (yb if y == ys[0] else ys[ys.index(y) - 1]), 0]},
                  {"scale": [w / prev[0], 1, t / prev[1]]}]
        if dz != prev[2]:
            steps += [{"move": [0, 0, dz - prev[2]]}]
        prev = (w, t, dz)
    # fuller palm-side pads, one per phalanx (between the joint creases)
    yph = [yb, yb + f["ph"][0], yb + f["ph"][0] + f["ph"][1]]
    for k, lo, hi in PADS:
        steps += [{"select": f"{inx} and between(y,{yph[k] + f['ph'][k] * lo},{yph[k] + f['ph'][k] * hi}) and z<-0.003", "mode": "verts"},
                  {"move": [0, 0, -0.0011], "falloff": 0.004}]
    return steps

THUMB = [  # (extrude along the cap normal, turn of the cap about Z (deg, - = toward the fingers), uniform scale, drop z)
    (0.010, -26, 1.00, -0.002),   # thenar root (metacarpal inside the pad)
    (0.012, -22, 0.96, -0.002),   # metacarpal
    (0.009, -12, 0.98, 0.000),    # MCP joint
    (0.008, -4, 0.94, 0.000),     # proximal phalanx
    (0.008, -2, 0.96, 0.000),
    (0.006, 0, 1.03, 0.000),      # IP joint (bulge)
    (0.006, 0, 0.95, 0.000),      # distal: skin fold
    (0.007, 0, 0.98, 0.000),      # cuticle -> pad
    (0.006, 0, 0.90, 0.000),
    (0.004, 0, 0.68, 0.000),      # rounded tip
    (0.002, 0, 0.50, 0.000),
]


def block():
    call("session", {"action": "new", "empty": True}, show=False)
    xs = sorted({c for f in FINGERS.values() for c in f["x"]} | {(f["x"][0] + f["x"][1]) / 2 for f in FINGERS.values()})
    xs = [c for c in xs if abs(abs(c) - PALM["w"] / 2) > 1e-4]
    steps = [
        {"cut": {"axis": "x", "at": xs, "abs": True}},                  # finger patches (2 cols each) + web gaps
        {"cut": {"axis": "z", "at": [0.0], "abs": True}},               # 2 rows -> 2x2 patch per finger = 8-sided ring
        {"cut": {"axis": "y", "at": [-0.03, -0.01, 0.012, 0.032], "abs": True}},
        # wedge: thick heel, thinner toward the knuckles
        {"select": "y>0.03", "mode": "verts"}, {"scale": [1, 1, KNUCKLE_T], "pivot": "origin", "falloff": 0.06},
    ]
    # knuckle arc (middle highest): rigid setback of each finger column's front verts BEFORE extruding
    for n, f in FINGERS.items():
        if f["back"]:
            x1 = PALM["w"] / 2 if n == "Little" else f["x"][1]     # the ulnar edge column follows the little finger
            steps += [{"select": f"y>{Y0 - 1e-4} and between(x,{f['x'][0] - 1e-4},{x1 + 1e-4})", "mode": "verts"},
                      {"move": [0, -f["back"], 0]}]
    for n, f in FINGERS.items():
        steps += finger_steps(n, f)
    # interdigital webs: pull the inner base-ring verts forward + palmar (palm skin runs ~1/3 up P1 on the palm side)
    names = list(FINGERS)
    for a, b in zip(names, names[1:]):
        gx0, gx1 = FINGERS[a]["x"][1], FINGERS[b]["x"][0]
        yb = Y0 - max(FINGERS[a]["back"], FINGERS[b]["back"])
        sel = f"between(x,{gx0 - 1e-4},{gx1 + 1e-4}) and between(y,{yb - 0.015},{yb + 0.002})"
        steps += [{"select": sel + " and z<-0.004", "mode": "verts"}, {"move": [0, 0.011, -0.001]},
                  {"select": sel + " and abs(z)<0.004", "mode": "verts"}, {"move": [0, 0.008, -0.002]},
                  {"select": sel + " and z>0.004", "mode": "verts"}, {"move": [0, 0.004, -0.004]}]
    # thumb out of the radial side face, low on the palm (2 y-rows x 2 z-rows = 8-sided ring)
    steps += [{"select": "nx<-0.9 and between(y,-0.031,0.013)"}]
    for i, (d, turn, sc, dz) in enumerate(THUMB):
        steps += [{"extrude": d}, {"scale": [1, 0.68 * sc, 0.95 * sc] if i == 0 else sc}]  # 4.3x3 cm patch -> thumb ring
        if turn:
            steps += [{"rotate": turn, "axis": "z"}]
        if dz:
            steps += [{"move": [0, 0, dz]}]
    # short wrist stub out of the heel: narrows to ~6 cm, oval, then a cut (cap) where the forearm would continue
    steps += [{"select": "ny<-0.9 and y<-0.049"},
              {"extrude": [0, -0.014, 0]}, {"scale": [0.68, 1, 1.1]},
              {"extrude": [0, -0.022, 0]}, {"scale": [1.0, 1, 1.0]},
              {"extrude": [0, -0.007, 0]}, {"scale": [0.8, 1, 0.75]},     # soft rounded cut
              {"extrude": [0, -0.003, 0]}, {"scale": [0.6, 1, 0.5]},
              {"select": "none"}]
    call("build", {"ops": [
        {"op": "add", "type": "cube", "name": "Hand", "size": [PALM["w"], PALM["l"], PALM["t"]]},
        {"op": "mesh", "obj": "Hand", "steps": steps},
        {"op": "mod", "obj": "Hand", "type": "SUBSURF", "levels": 2},
        {"op": "shade", "obj": "Hand"},
        {"op": "material", "name": "Skin", "color": "#d9a07f", "roughness": 0.5, "assign": "Hand"},
    ]}, show=False)
    call("look", {"obj": "Hand", "views": ["top", "right", "front", "bottom"], "size": 420, "save": SNAP + "hand_block.jpg"})


def shape():
    """Sculpt-by-selection: round the slab, dome the back, cup the palm, pads, thumb pronation."""
    T = "x<-0.048"                                   # thumb verts (palm's radial side is x=-0.043)
    steps = [
        # round the palm + wrist cross-section (Laplacian relax eats the box corners)
        {"select": "between(y,-0.1,0.034) and x>-0.0435", "mode": "verts"}, {"relax": 4, "factor": 0.5},
        # back of the hand: gentle side-to-side dome, slope down to the knuckle row
        {"select": "z>0.004 and between(x,-0.028,0.022) and between(y,-0.04,0.03)", "mode": "verts"}, {"move": [0, 0, 0.0025], "falloff": 0.03},
        # palm side: thenar mass (lower radial third, also bulging out sideways), hypothenar, heel; cupped centre
        {"select": "z<-0.003 and x<-0.022 and between(y,-0.05,0.008)", "mode": "verts"}, {"move": [-0.002, 0, -0.007], "falloff": 0.026},
        {"select": "z<-0.003 and x>0.026 and between(y,-0.05,0.02)", "mode": "verts"}, {"move": [0.0015, 0, -0.004], "falloff": 0.022},
        {"select": "z<-0.004 and between(x,-0.012,0.016) and between(y,-0.012,0.026)", "mode": "verts"}, {"move": [0, 0, 0.004], "falloff": 0.02},
        # distal palm pads under the finger bases
        {"select": "z<-0.004 and between(y,0.026,0.048) and x>-0.044", "mode": "verts"}, {"move": [0, 0, -0.0015], "falloff": 0.01},
        # thumb: thicker (~2.2 cm), sits lower (palmar) than the fingers
        {"select": T, "mode": "verts"}, {"scale": 1.1, "pivot": [-0.043, -0.009, -0.004]},
        {"move": [0, 0, -0.001], "falloff": 0.015},
        # lens-shaped palm section: pull the flat side walls in (ulnar edge; radial edge above + below the thumb root)
        {"select": "x>0.036 and between(y,-0.065,0.03)", "mode": "verts"}, {"scale": [0.97, 1, 0.72], "pivot": "median", "falloff": 0.008},
        {"select": "x<-0.037 and x>-0.0445 and (between(y,0.016,0.04) or between(y,-0.065,-0.033))", "mode": "verts"},
        {"scale": [1, 1, 0.75], "pivot": "median", "falloff": 0.006},
        # knuckle row: no ledge between the back of the hand and the fingers
        {"select": "between(y,0.022,0.062) and z>0.002 and x>-0.044", "mode": "verts"}, {"relax": 2, "factor": 0.5},
        # wrist: oval
        {"select": "y<-0.054", "mode": "verts"}, {"relax": 2, "factor": 0.4},
        {"select": "none"},
    ]
    call("build", {"ops": [{"op": "mesh", "obj": "Hand", "steps": steps}]})
    call("look", {"obj": "Hand", "views": ["top", "right", "bottom", "persp"], "size": 420, "save": SNAP + "hand_shape.jpg"})


import math
def thumb_joints():
    """Thumb centreline from the THUMB extrude table (+ the shape stage's scale/drop): CMC, MCP, IP, tip."""
    c, a, pts = [-0.043, -0.009, 0.0], 180.0, []
    for d, turn, sc, dz in THUMB:
        c = [c[0] + d * math.cos(math.radians(a)), c[1] + d * math.sin(math.radians(a)), c[2] + dz]
        a += turn
        pts.append(c)
    piv = (-0.043, -0.009, -0.004)
    pts = [[piv[i] + (q[i] - piv[i]) * 1.1 - (0.001 if i == 2 else 0) for i in range(3)] for q in pts]
    return [[-0.028, -0.034, -0.007], pts[2], pts[5], pts[-1]]

def thumb_tip_dir():
    j = thumb_joints()
    d = [j[3][i] - j[2][i] for i in range(3)]; n = math.sqrt(sum(v * v for v in d))
    return j[3], [v / n for v in d]


def beds():
    """Nail beds: dorsal faces of each distal phalanx -> inset (nail fold rim) -> pushed in. Material slot NailBed."""
    steps = []
    for n, f in FINGERS.items():
        x0, x1 = f["x"]
        yd = Y0 - f["back"] + f["ph"][0] + f["ph"][1]
        P3 = f["ph"][2]
        steps += [{"select": f"nz>0.6 and between(x,{x0 - 0.003},{x1 + 0.003}) and between(y,{yd + 0.45 * P3},{yd + 0.91 * P3})"},
                  {"inset": 0.0009}, {"extrude": -0.0005}, {"set_material": "NailBed"}]
    # measure (not model): thumb tip = cage vert farthest from the thumb root
    r = rpc("tools/call", {"name": "python", "arguments": {"code": "from mathutils import Vector\nr=Vector((-0.043,-0.009,0))\n"
        "t=max((v.co for v in D.objects['Hand'].data.vertices if v.co.x<-0.05), key=lambda c:(c-r).length)\n[round(c,5) for c in t]"}})
    tip = json.loads(r["result"]["content"][0]["text"])
    # thumb: top faces within the distal 4-17 mm from the tip (the thumb is a tube, the rig rolls the nail outward)
    dist = f"((x-{tip[0]})**2+(y-{tip[1]})**2+(z-{tip[2]})**2)**0.5"
    steps += [{"select": f"x<-0.05 and nz>0.45 and between({dist},0.004,0.016)"},
              {"inset": 0.0010}, {"extrude": -0.0005}, {"set_material": "NailBed"}, {"select": "none"}]
    call("build", {"ops": [
        {"op": "material", "name": "NailBed", "color": "#d8958a", "roughness": 0.35, "assign": "Hand", "faces": "nz>5"},
        {"op": "mesh", "obj": "Hand", "steps": steps}]})
    call("look", {"obj": "Hand", "views": ["top", "persp_top"], "size": 500, "save": SNAP + "hand_beds.jpg"})


def bones():
    B = [{"name": "Forearm", "head": [0, -0.11, 0], "tail": [0, -0.06, 0]},
         {"name": "Palm", "head": [0, -0.06, 0], "tail": [0, 0.035, 0], "parent": "Forearm", "connect": True}]
    for n, f in FINGERS.items():
        cx = (f["x"][0] + f["x"][1]) / 2
        yb, ph = Y0 - f["back"], f["ph"]
        ys = [yb - 0.007, yb + ph[0], yb + ph[0] + ph[1], yb + sum(ph) - 0.002]
        B.append({"names": [n + "1", n + "2", n + "3"], "chain": [[cx, y, 0.0] for y in ys], "parent": "Palm"})
    B.append({"names": ["Thumb0", "Thumb1", "Thumb2"], "chain": thumb_joints(), "parent": "Palm"})
    return B

def rig():
    call("build", {"ops": [
        {"op": "armature", "name": "Rig", "symmetric": False, "bones": bones()},
        {"op": "skin", "obj": "Hand", "to": "Rig"},
    ]})
    call("look", {"obj": "Rig", "views": ["top", "right"], "bones": True, "size": 450, "save": SNAP + "hand_bones.jpg"})


def nail_spots():
    """(name, bone, centre xy on the rest pose, width, length) per nail: cuticle at 50 % of P3, free edge ~1.5 mm past the tip."""
    out = []
    for n, f in FINGERS.items():
        x0, x1 = f["x"]
        yd = Y0 - f["back"] + f["ph"][0] + f["ph"][1]
        P3 = f["ph"][2]
        y0, y1 = yd + 0.45 * P3, yd + P3 + 0.0008
        out.append((n, n + "3", [(x0 + x1) / 2, (y0 + y1) / 2], 0.75 * (x1 - x0), y1 - y0))
    return out

def nails():
    """One nail modelled (plane -> curved across + along -> rounded corners -> SOLIDIFY + SUBSURF), linked copies per finger,
    snapped onto the final skin with `place` (Z = surface normal), rigidly parented to the distal bones."""
    W, L = 0.0125, 0.0125
    steps = [{"select": "all"}, {"subdivide": 3},
             # curved across the width, gently down toward the free edge
             {"select": f"abs(x)>{W * 0.2}", "mode": "verts"}, {"move": [0, 0, -0.00025], "falloff": W * 0.3},
             {"select": f"abs(x)>{W * 0.45}", "mode": "verts"}, {"move": [0, 0, -0.0003], "falloff": W * 0.2},
             {"select": f"y>{L * 0.3}", "mode": "verts"}, {"move": [0, 0, -0.0004], "falloff": L * 0.4},
             # rounded-rectangle outline: pull the four corners in; cuticle end a bit narrower
             {"select": f"abs(x)>{W * 0.45} and abs(y)>{L * 0.45}", "mode": "verts"}, {"scale": [0.86, 0.9, 1], "pivot": "origin"},
             {"select": f"y<{-L * 0.45}", "mode": "verts"}, {"scale": [0.92, 1, 1], "pivot": "origin"},
             {"select": "none"}]
    ops = [{"op": "add", "type": "plane", "name": "Nail", "size": [W, L, 1]},
           {"op": "mesh", "obj": "Nail", "steps": steps},
           {"op": "mod", "obj": "Nail", "type": "SOLIDIFY", "thickness": 0.0006, "offset": -1.0, "use_even_offset": True},
           {"op": "mod", "obj": "Nail", "type": "SUBSURF", "levels": 2},
           {"op": "shade", "obj": "Nail"},
           {"op": "pose", "obj": "Rig", "reset": True}]
    names = []
    for i, (n, bone, (x, y), w, l) in enumerate(nail_spots()):
        nm = "Nail" + n
        ops += [{"op": "dup", "obj": "Nail", "name": nm, "at": [x, y, 0.03]},
                {"op": "set", "obj": nm, "props": {"scale": [w / W, l / L, 1]}},
                # no align needed: rest-pose fingers are flat (align keeps yaw since the place fix)
                {"op": "place", "obj": nm, "on": "Hand", "from": "top", "offset": 0.0006},
                {"op": "skin", "obj": nm, "to": "Rig", "bone": bone}]
        names.append(nm)
    # thumb: wider nail on the thumb's dorsal faces (the pose rolls it sideways with the thumb)
    j = thumb_joints()
    tip, d = j[3], [j[3][i] - j[2][i] for i in range(3)]
    ln = math.sqrt(d[0] ** 2 + d[1] ** 2); ang = math.degrees(math.atan2(d[1], d[0])) - 90
    # the thumb mesh ends ~1 cm before the Thumb2 bone tip: anchor 12 mm back so the top-down ray hits the nail bed
    ctr = [tip[0] - d[0] / ln * 0.012, tip[1] - d[1] / ln * 0.012, 0.03]
    ops += [{"op": "dup", "obj": "Nail", "name": "NailThumb", "at": ctr, "rot": [0, 0, ang]},
            {"op": "set", "obj": "NailThumb", "props": {"scale": [1.2, 1.05, 1]}},
            # align: tilt onto the sloped thumb surface; keeps the yaw set by rot (fixed place behaviour)
            {"op": "place", "obj": "NailThumb", "on": "Hand", "from": "top", "offset": 0.0006, "align": True},
            {"op": "skin", "obj": "NailThumb", "to": "Rig", "bone": "Thumb2"},
            {"op": "set", "obj": "Nail", "props": {"hide_viewport": True, "hide_render": True}}]
    call("build", {"ops": ops})
    names.append("NailThumb")
    call("look", {"obj": ["Hand"] + names, "views": ["top", "right", "persp"], "size": 420, "save": SNAP + "hand_nails.jpg"})


# relaxed curl (deg about the bone X axis, - = flex toward the palm) increasing toward the little finger; small splay (Z)
CURL = {"Index": (-10, -16, -10, 4), "Middle": (-13, -20, -12, 0), "Ring": (-17, -26, -15, -3), "Little": (-23, -33, -19, -7)}

def pose():
    bones = {}
    for n, (a, b, c, spl) in CURL.items():
        bones[n + "1"] = {"rot": [a, 0, spl]}
        bones[n + "2"] = {"rot": [b, 0, 0]}
        bones[n + "3"] = {"rot": [c, 0, 0]}
    bones.update({"Thumb0": {"rot": THUMB_POSE[0]}, "Thumb1": {"rot": THUMB_POSE[1]}, "Thumb2": {"rot": THUMB_POSE[2]}})
    call("build", {"ops": [{"op": "pose", "obj": "Rig", "reset": True, "bones": bones}]})
    call("look", {"obj": ["Hand", "Nail?*"], "views": ["right", "front", "top", "persp"], "size": 420, "save": SNAP + "hand_pose.jpg"})

THUMB_POSE = ([-10, -25, 6], [-8, 0, 0], [-12, 0, 0])

def material():
    """Skin: SSS + pore bump + roughness variation (object-space noise, mm scale). Nails: glossy, pink over the bed -> white free edge."""
    call("build", {"ops": [
        {"op": "material", "name": "Skin", "color": "#d89c80", "roughness": 0.45,
         "inputs": {"Subsurface Weight": 0.4, "Subsurface Radius": [1.0, 0.38, 0.22], "Subsurface Scale": 0.004,
                    "Specular IOR Level": 0.45}},
        {"op": "material", "name": "NailBed", "color": "#d98d82", "roughness": 0.4,
         "inputs": {"Subsurface Weight": 0.4, "Subsurface Radius": [1.0, 0.38, 0.22], "Subsurface Scale": 0.003}},
        {"op": "material", "name": "NailPlate", "color": "#e9c9c0", "roughness": 0.2, "coat": 0.5,
         "inputs": {"Subsurface Weight": 0.2, "Subsurface Scale": 0.001, "Transmission Weight": 0.15}, "assign": "Nail*"},
    ]}, show=False)
    for mat in ("Skin", "NailBed"):
        call("nodes", {"tree": f"material:{mat}", "nodes": {
            "tc": {"type": "ShaderNodeTexCoord"},
            "pores": {"type": "ShaderNodeTexNoise", "in": {"Scale": 1400, "Detail": 4, "Roughness": 0.6}},
            "fine": {"type": "ShaderNodeTexVoronoi", "in": {"Scale": 600}},
            "mix": {"type": "ShaderNodeMath", "props": {"operation": "MULTIPLY_ADD"}, "in": {1: 0.5}},
            "bump": {"type": "ShaderNodeBump", "in": {"Strength": 0.18, "Distance": 0.0002}},
            "blot": {"type": "ShaderNodeTexNoise", "in": {"Scale": 90, "Detail": 3}},
            "rough": {"type": "ShaderNodeMapRange", "in": {"To Min": 0.36, "To Max": 0.55}},
            "tint": {"type": "ShaderNodeMixRGB", "props": {"blend_type": "MULTIPLY"}, "in": {"Fac": 0.25, "Color2": [0.92, 0.72, 0.68, 1]}},
        }, "links": ["tc.Object -> pores.Vector", "tc.Object -> fine.Vector", "pores.Fac -> mix.0", "fine.Distance -> mix.2",
                     "mix.0 -> bump.Height", "bump.Normal -> Principled BSDF.Normal",
                     "tc.Object -> blot.Vector", "blot.Fac -> rough.Value", "rough.Result -> Principled BSDF.Roughness",
                     "blot.Fac -> tint.Fac"]})
    # skin tone variation: blotchy redder patches (multiply), base colour fed through
    for mat, col in (("Skin", [0.69, 0.33, 0.21, 1]), ("NailBed", [0.69, 0.27, 0.22, 1])):
        call("nodes", {"tree": f"material:{mat}", "nodes": {"tint": {"in": {"Color1": col}}, "tintm": {"type": "ShaderNodeMath", "props": {"operation": "MULTIPLY"}, "in": {1: 0.5}}},
                       "links": ["blot.Fac -> tintm.0", "tintm.0 -> tint.Fac", "tint.Color -> Principled BSDF.Base Color"]})
    call("nodes", {"tree": "material:NailPlate", "nodes": {
        "tc": {"type": "ShaderNodeTexCoord"}, "sep": {"type": "ShaderNodeSeparateXYZ"},
        "ramp": {"type": "ShaderNodeValToRGB", "ramp": [[0.0, "#f1dcd4"], [0.1, "#e7bdb2"], [0.78, "#e9c3b8"], [0.9, "#efe1d9"], [1.0, "#f2e8e1"]]},
    }, "links": ["tc.Generated -> sep.Vector", "sep.Y -> ramp.Fac", "ramp.Color -> Principled BSDF.Base Color"]})


def scene():
    """Rest the posed hand on a neutral surface; soft studio light; camera 3/4 from the front-right."""
    call("python", {"code": """from mathutils import Vector
sc = C.scene; rig = D.objects['Rig']
rig.rotation_euler = (math.radians(7), 0, math.radians(20))
C.view_layer.update(); dg = C.evaluated_depsgraph_get()
def lowest():
    z = 1
    for o in D.objects:
        if o.type == 'MESH' and o.name not in ('Nail', 'Floor') and o.visible_get():
            e = o.evaluated_get(dg); m = e.to_mesh(); mw = o.matrix_world
            z = min(z, min((mw @ v.co).z for v in m.vertices)); e.to_mesh_clear()
    return z
rig.location.z -= lowest() - 0.0003; C.view_layer.update()
import bmesh
if 'Floor' not in D.objects:
    fl = D.objects.new('Floor', D.meshes.new('Floor')); sc.collection.objects.link(fl)
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=2); bm.to_mesh(fl.data)
    m = D.materials.new('Surface'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.25, 0.235, 0.22, 1); b.inputs['Roughness'].default_value = 0.55; fl.data.materials.append(m)
def light(n, e, loc, size, col, tgt=(0, 0.02, 0.02)):
    l = D.lights.get(n) or D.lights.new(n, 'AREA'); l.energy = e; l.size = size; l.color = col
    o = D.objects.get(n) or D.objects.new(n, l)
    if o.name not in sc.collection.objects: sc.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (Vector(tgt) - o.location).to_track_quat('-Z', 'Y').to_euler()
light('Key', 5.5, (-0.5, 0.1, 0.55), 0.6, (1, 0.95, 0.9))
light('Rim', 6, (0.35, -0.3, 0.22), 0.3, (0.8, 0.88, 1))
light('Fill', 1.2, (0.2, 0.6, 0.2), 0.8, (0.95, 0.97, 1))
w = sc.world or D.worlds.new('W'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.02, 0.02, 0.022, 1)
cam = D.objects.get('Cam') or D.objects.new('Cam', D.cameras.new('Cam'))
if cam.name not in sc.collection.objects: sc.collection.objects.link(cam)
cam.data.lens = 75; cam.location = (-0.30, 0.36, 0.24); sc.camera = cam
cam.rotation_euler = (Vector((-0.012, 0.02, 0.012)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
sc.view_settings.look = 'AgX - Punchy'
'ok'"""})
    call("look", {"mode": "render", "size": 600, "views": ["camera"] if False else ["persp"], "save": SNAP + "hand_scene.jpg"})


def render(engine="CYCLES"):
    out = HERE / "hand.png"
    call("python", {"code": f"""sc = C.scene; sc.render.engine = '{engine}'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1600, 1200, 100
if sc.render.engine == 'CYCLES':
    sc.cycles.samples = 160; sc.cycles.use_denoising = True
    try:
        p = C.preferences.addons['cycles'].preferences; p.compute_device_type = 'OPTIX'; p.get_devices()
        for d in p.devices: d.use = True
        sc.cycles.device = 'GPU'
    except Exception as e: print('cpu', e)
else:
    sc.eevee.taa_render_samples = 64
sc.render.filepath = r'{out}'
bpy.ops.render.render(write_still=True)
'ok'"""})
    call("session", {"action": "save", "path": str(HERE / "hand.blend"), "copy": True})


STAGES = {"block": block, "shape": shape, "beds": beds, "rig": rig, "nails": nails, "pose": pose, "material": material, "scene": scene, "render": render}
for s in (sys.argv[1:] or list(STAGES)):
    STAGES[s]()
