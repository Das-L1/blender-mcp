"""Donut, last stage: baked dough with a pale ring, longer icing drips, lathed plate and mug, plank table, window light -> demo/donut.png
Run donut_1.py, donut_2.py and donut_3.py first (they start the scene)."""
from common import *

# icing: one finer level, then real drips = (angle, half width, length); the verts near the rim slide down and SHRINKWRAP keeps them on the dough
py('''
DRIPS = [(-2.05,.13,.30),(-1.62,.10,.17),(-1.2,.15,.36),(-.82,.09,.2),(-.42,.13,.31),(.05,.11,.2),(.5,.15,.33),(1.1,.12,.2),(1.7,.14,.3),(2.3,.12,.25),(2.9,.13,.32),(-2.55,.11,.22)]
me = D.objects["Icing"].data; bm = bmesh.new(); bm.from_mesh(me)
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True, smooth=1.0)
rim = [v.co.copy() for v in bm.verts if v.is_boundary and v.co.xy.length > 1.1]
for v in bm.verts:
    r = v.co.xy.length
    if r < 1.1: continue
    a = math.atan2(v.co.y, v.co.x); near = min(rim, key=lambda q: (q-v.co).length_squared); d = (near-v.co).length
    p = sum(L*math.exp(-(((a-c+math.pi)%(2*math.pi)-math.pi)/w)**4) for c,w,L in DRIPS)
    v.co.z -= p*max(0, 1-d/.3)**1.2
bm.to_mesh(me); bm.free(); me.update(); D.objects["Icing"].modifiers.keys()''', True)
call("build", {"ops": [
    {"op": "mod", "obj": "Icing", "type": "SOLIDIFY", "thickness": 0.06},
    {"op": "material", "name": "Icing", "color": "#f0689f", "roughness": 0.2, "coat": 0.35, "subsurface": 0.15, "inputs": {"Subsurface Radius": [1, 0.4, 0.4], "Subsurface Scale": 0.08}},
    {"op": "material", "name": "Porcelain", "color": "#e9ecea", "roughness": 0.14, "coat": 0.6},
    {"op": "material", "name": "MugGlaze", "color": "#3f7482", "roughness": 0.22, "coat": 0.8},
    {"op": "material", "name": "Coffee", "color": "#1c0b04", "roughness": 0.05}]})
# dough: golden crust, pale ring round the middle where it floated in the oil, crumbly bump
call("nodes", {"tree": "material:Dough", "nodes": {
    "tc": "ShaderNodeTexCoord", "sep": "ShaderNodeSeparateXYZ", "n": NOISE(Scale=3, Detail=6, Roughness=.6), "fine": NOISE(Scale=26, Detail=8, Roughness=.7), "pores": NOISE(Scale=70, Detail=3),
    "wob": MATH("MULTIPLY_ADD", _1=.22, _2=-.06), "z": MATH("ADD"), "az": MATH("ABSOLUTE"), "ring": RANGE(.03, .13, 1, 0),
    "crust": RAMP([.32, "#8a4717"], [.5, "#bb6d2a"], [.7, "#d58f45"]), "mix": MIXC(B="#eac88b"), "b": BUMP(.5, .03), "b2": BUMP(.3, .008)},
    "links": ["tc.Object -> sep", "tc.Object -> n.Vector", "tc.Object -> fine.Vector", "tc.Object -> pores.Vector", "n.Factor -> wob.0", "sep.Z -> z.0", "wob -> z.1", "z -> az.0", "az -> ring.Value",
              "n.Factor -> crust.Factor", "crust.Color -> mix.A", "ring -> mix.Factor", "mix.Result -> Principled BSDF.Base Color",
              "fine.Factor -> b.Height", "pores.Factor -> b2.Height", "b -> b2.Normal", "b2 -> Principled BSDF.Normal"]})
wood("TableWood", 2.6, "#2a160b", "#5e3820", "#8e6040")
py(LATHE + '''
import random
rnd = random.Random(4)
lathe("Plate", [(0,-.385),(1.2,-.385),(1.45,-.365),(2.02,-.225),(2.12,-.205),(2.15,-.225),(2.1,-.26),(1.5,-.42),(1.2,-.45),(1.16,-.52),(1.04,-.52),(1.0,-.45),(0,-.45)], (0,0,0), "Porcelain")
M = (-2.75, 1.75, -.5)
lathe("Mug", [(0,0),(.5,0),(.62,.04),(.7,.2),(.74,.7),(.76,1.32),(.75,1.38),(.71,1.38),(.69,1.3),(.67,.7),(.62,.2),(.45,.1),(0,.1)], M, "MugGlaze")
lathe("CoffeeSurface", [(0,1.12),(.5,1.12),(.695,1.12)], M, "Coffee", sub=0)
cu = D.curves.new("MugHandle","CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .075; cu.bevel_resolution = 6; sp = cu.splines.new("BEZIER"); sp.bezier_points.add(3)
for p,(x,z) in zip(sp.bezier_points, [(.69,1.12),(1.12,1.05),(1.1,.5),(.69,.34)]): p.co = (x,0,z); p.handle_left_type = p.handle_right_type = "AUTO"
h = D.objects.new("MugHandle", cu); h.location = M; h.rotation_euler = (0,0,math.radians(20)); cu.materials.append(D.materials["MugGlaze"]); C.scene.collection.objects.link(h)
for i in range(13):                                         # table boards, grain along X
    me = D.meshes.new("Board"); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=(22,1.17,.2), verts=bm.verts); bm.to_mesh(me); bm.free()
    o = D.objects.new(f"Board{i:02}", me); o.location = (rnd.uniform(-2,2), -6.5+1.185*i, -.61+rnd.uniform(-.004,.004)); me.materials.append(D.materials["TableWood"]); C.scene.collection.objects.link(o)
    b = o.modifiers.new("Bevel","BEVEL"); b.width = .02; b.segments = 3
src = [o for o in D.collections["Sprinkles"].objects]        # a few fell off: on the plate rim and the table
for i in range(26):
    a = rnd.uniform(0, 6.28); r = rnd.choice([rnd.uniform(1.55,2.0), rnd.uniform(2.3,3.1)])
    z = -.36+(r-1.45)*.245+.018 if r < 2.1 else -.51+.018
    o = D.objects.new(f"Loose{i:02}", rnd.choice(src).data); o.location = (r*math.cos(a), r*math.sin(a), z); o.rotation_euler = (0, 0, rnd.uniform(0,6.28)); C.scene.collection.objects.link(o)
    if r < 2.1: o.rotation_euler = (0, -.24, a)
    o.modifiers.new("Subdivision","SUBSURF").levels = 1
"ok"''')
call("build", {"ops": [
    {"op": "add", "type": "light", "name": "Window", "light": "AREA", "energy": 1500, "light_size": 4, "color": "#fff0dc", "at": [-4.2, 2.4, 4.6], "look_at": [0, 0, 0]},
    {"op": "add", "type": "light", "name": "Bounce", "light": "AREA", "energy": 420, "light_size": 5, "color": "#ffe9d6", "at": [4.5, -4, 2.5], "look_at": [0, 0, 0]},
    {"op": "add", "type": "camera", "name": "Cam", "lens": 60, "at": [2.9, -6.3, 4.3], "look_at": [-0.25, 0.15, -0.1]}]})
world((.05, .055, .07, 1), 1.0)
py('''
c = D.objects["Cam"]; C.scene.camera = c; c.data.dof.use_dof = True; c.data.dof.aperture_fstop = .5
c.data.dof.focus_distance = (c.location - Vector((.4,-1.2,.2))).length; "ok"''')
render("donut.png", 1280, 960, exposure=0.5)
