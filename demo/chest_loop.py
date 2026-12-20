#!/usr/bin/env python3
"""Looping chest: opens, cartridges rain in (rigid bodies, baked to keys), slams shut, repeat. Source: demo/chest.blend (not modified).

Usage: ./chest_loop.py open build sim save          builds the scene in a running blender-mcp -> demo/chest_loop.blend
       blender -b chest_loop.blend -o OUT/f_#### -a   renders the frames
The loop has no seam because frame 1 and the frame after the last one are the same: lid shut, so the contents can reset unseen."""
from common import *

FRAMES = 172                              # 7.2 s at 24 fps
OPEN0, OPEN1, DROP0, DROP1, CLOSE0, SLAM = 12, 34, 38, 99, 126, 143

def open_():
    py(f'bpy.ops.wm.open_mainfile(filepath={str(HERE / "chest.blend")!r}, load_ui=False); "opened"', True)

def build():
    py('''
import blender_mcp.overlay as ov
ov.S["capture"] = None
def shell(name, drop, t):                                   # solid block -> open box with wall thickness t (inward)
    o = D.objects[name]; bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[f for f in bm.faces if drop(f.normal)], context="FACES"); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    c = sum((v.co for v in bm.verts), Vector())/len(bm.verts); f = max(bm.faces, key=lambda f: f.calc_area())
    if (f.calc_center_median()-c).dot(f.normal) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(o.data); bm.free(); m = o.modifiers.new("Walls","SOLIDIFY"); m.thickness = t; m.offset = -1; m.use_even_offset = True
shell("Core", lambda n: n.z > .9, .03); shell("LidCore", lambda n: n.z < -.9, .03)
# the rim was a full plate: make it a frame
r = D.objects["Rim"]; me = r.data; mats = list(me.materials); me.clear_geometry()
X,Y,x,y,h = .5975,.381,.515,.295,.014; R=[(X,Y),(x,y)]; V=[(a*sx,b*sy,z) for a,b in R for z in (-h,h) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
F=[]
for i in range(4):
    j=(i+1)%4; F += [(i,j,4+j,4+i),(8+j,8+i,12+i,12+j),(4+i,4+j,12+j,12+i),(j,i,8+i,8+j)]
me.from_pydata(V,[],F); me.update()
# rig: Root (squash, shake) > body parts;  Root > Hinge (back edge) > lid parts
col = C.scene.collection
root = D.objects.new("Root", None); hinge = D.objects.new("Hinge", None); col.objects.link(root); col.objects.link(hinge); hinge.location = (0,.39,.6); hinge.parent = root; root.empty_display_size = hinge.empty_display_size = .2
C.view_layer.update()
lid = lambda o: o.name.startswith(("LidCore","PlankL","Strap.","Edge","Hasp")) or o.name == "Strap" or (o.name.startswith("Rivet") and o.matrix_world.translation.z > .6)
n = 0
for o in list(D.objects):
    if o.type not in ("MESH","CURVE") or o.name == "Floor": continue
    p = hinge if lid(o) else root; n += p is hinge; m = o.matrix_world.copy(); o.parent = p; o.matrix_parent_inverse = p.matrix_world.inverted(); o.matrix_world = m
for i,xx in enumerate((-.36,.36)):                           # hinge barrels: half sunk into strap and lid
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=.02, radius2=.02, depth=.13); me = D.meshes.new("Barrel"); bm.to_mesh(me); bm.free(); me.materials.append(D.materials["Iron"])
    b = D.objects.new(f"Barrel{i}", me); b.location = (xx,.39,.6); b.rotation_euler = (0,math.pi/2,0); b.parent = root; col.objects.link(b)
f"{n} lid parts"''', True)
    call("build", {"ops": [{"op": "material", "name": "CaseBrass", "color": "#d9a441", "metallic": 1.0, "roughness": 0.2}, {"op": "material", "name": "CopperTip", "color": "#c4683c", "metallic": 1.0, "roughness": 0.24}]})
    py(f'''
# lid: anticipation, swing, overshoot; then falls shut, small bounce
def key(o, path, idx, pts):
    for f,v,ip in pts:
        a = getattr(o, path); a[idx] = v; o.keyframe_insert(path, index=idx, frame=f)
    fc = [c for c in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if c.data_path == path and c.array_index == idx][0]
    for k,(f,v,ip) in zip(fc.keyframe_points, pts): k.interpolation = ip[0]; k.easing = ip[1]
    return fc
r = math.radians; E=("SINE","EASE_IN_OUT"); O=("QUAD","EASE_OUT"); I=("QUAD","EASE_IN")
h = D.objects["Hinge"]; q = D.objects["Root"]
key(h,"rotation_euler",0,[(1,0,E),({OPEN0-2},0,E),({OPEN0},r(0),("CUBIC","EASE_IN_OUT")),({OPEN1},r(-112),E),({OPEN1+5},r(-103),E),({OPEN1+9},r(-106),E),({CLOSE0-4},r(-106),E),({CLOSE0},r(-110),("CUBIC","EASE_IN")),({SLAM},0,O),({SLAM+3},r(-5),I),({SLAM+6},0,O),({SLAM+8},r(-1.2),I),({SLAM+10},0,E),({FRAMES+1},0,E)])
key(q,"scale",2,[(1,1,E),({OPEN0-6},1,E),({OPEN0-1},.965,E),({OPEN0+5},1.025,E),({OPEN0+11},1,E),({SLAM},1,O),({SLAM+2},.955,E),({SLAM+6},1.015,E),({SLAM+10},1,E),({FRAMES+1},1,E)])
for ax in (0,1): key(q,"scale",ax,[(1,1,E),({OPEN0-6},1,E),({OPEN0-1},1.012,E),({OPEN0+5},.992,E),({OPEN0+11},1,E),({SLAM},1,O),({SLAM+2},1.018,E),({SLAM+6},.995,E),({SLAM+10},1,E),({FRAMES+1},1,E)])
s = C.scene; s.frame_start = 1; s.frame_end = {FRAMES}; s.render.fps = 24
c = s.camera; c.location = (1.75,-3.35,2.35); c.data.lens = 59; c.rotation_euler = (Vector((.04,.1,.76))-c.location).to_track_quat("-Z","Y").to_euler()
s.render.resolution_x, s.render.resolution_y = 1080, 1080; s.render.resolution_percentage = 100; s.render.use_motion_blur = True; s.render.motion_blur_shutter = .4; s.eevee.motion_blur_steps = 4; s.eevee.taa_render_samples = 32
"rigged"''', True)

def sim(n=126, seed=3):
    py(f'''
import random
rnd = random.Random({seed}); s = C.scene
for o in list(D.objects):
    if o.name.startswith(("Cartridge","COL_")): D.objects.remove(o)
if s.rigidbody_world: bpy.ops.rigidbody.world_remove()
prof = [(0,0),(.036,0),(.04,.004),(.04,.014),(.033,.018),(.033,.024),(.04,.03),(.039,.135),(.029,.16),(.029,.178),(.0285,.18),(.027,.2),(.02,.225),(.009,.244),(0,.249)]; seg = 20   # rim, groove, case, neck | bullet
V=[]; F=[]; M=[]
for rr,z in prof[1:-1]: V += [(rr*math.cos(2*math.pi*i/seg), rr*math.sin(2*math.pi*i/seg), z-.115) for i in range(seg)]
k = len(prof)-2
for j in range(k-1):
    for i in range(seg): a=j*seg+i; b=j*seg+(i+1)%seg; F.append((a,b,b+seg,a+seg)); M.append(1 if j >= 9 else 0)
V += [(0,0,prof[-1][1]-.115)]; tip=len(V)-1
for i in range(seg): F.append(((k-1)*seg+i,(k-1)*seg+(i+1)%seg,tip)); M.append(1)
F.append(tuple(reversed(range(seg)))); M.append(0)
me = D.meshes.new("Cartridge"); me.from_pydata(V,[],F); me.materials.append(D.materials["CaseBrass"]); me.materials.append(D.materials["CopperTip"]); me.polygons.foreach_set("material_index",M); me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(38))
col = D.collections.get("Cartridges") or D.collections.new("Cartridges")
if col.name not in s.collection.children: s.collection.children.link(col)
bpy.ops.rigidbody.world_add(); w = s.rigidbody_world; w.substeps_per_frame = 24; w.solver_iterations = 40; w.point_cache.frame_start = 1; w.point_cache.frame_end = {CLOSE0+20}
def rb(o, kind, shape):
    with C.temp_override(object=o, active_object=o, selected_objects=[o]): bpy.ops.rigidbody.object_add(type=kind)
    b = o.rigid_body; b.collision_shape = shape; b.friction = .55; b.restitution = .18; b.use_margin = True; b.collision_margin = .001; return b
def wall(name, lo, hi):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=[b-a for a,b in zip(lo,hi)], verts=bm.verts); m = D.meshes.new(name); bm.to_mesh(m); bm.free()
    o = D.objects.new("COL_"+name, m); o.location = [(a+b)/2 for a,b in zip(lo,hi)]; s.collection.objects.link(o); rb(o,"PASSIVE","BOX")
wall("floor",(-.8,-.6,-.1),(.8,.6,.11)); wall("L",(-.9,-.7,0),(-.515,.7,.6)); wall("R",(.515,-.7,0),(.9,.7,.6)); wall("F",(-.9,-.8,0),(.9,-.295,.6)); wall("B",(-.9,.295,0),(.9,.8,.6)); wall("lid",(-.9,.43,.55),(.9,.9,1.6))
O=[]; rel=[]
for i in range({n}):
    o = D.objects.new(f"Cartridge{{i:03}}", me); col.objects.link(o); o.rotation_mode = "QUATERNION"; f = round({DROP0}+({DROP1}-{DROP0})*i/{n})
    # conveyor: 6 columns sink at 3 m/s, each cartridge lets go at z 2.7. No teleporting: a jump gives a kinematic body huge speed and kicks the others
    k = i % 6; x, y = (k%3-1)*.28+rnd.uniform(-.01,.01), (k//3-.5)*.27; e = [rnd.uniform(0,6.28) for _ in range(3)]
    for ff,z in ((1, 2.7+3.0*(f-1)/24), (f, 2.7)):
        o.location = (x,y,z); o.keyframe_insert("location",frame=ff)
    for ff in range(1,f+1): o.rotation_quaternion = Matrix.Rotation((ff-f)*.16,3,Vector((1,.4*(-1)**i,.2))).to_quaternion() @ Euler(e).to_quaternion(); o.keyframe_insert("rotation_quaternion",frame=ff)
    C.view_layer.update(); b = rb(o,"ACTIVE","CONVEX_HULL"); b.mass = .05; b.angular_damping = .15; b.linear_damping = .02
    for q in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for kp in q.keyframe_points: kp.interpolation = "LINEAR"
    b.kinematic = True; b.keyframe_insert("kinematic",frame=1); b.keyframe_insert("kinematic",frame=f-1); b.kinematic = False; b.keyframe_insert("kinematic",frame=f)
    O.append(o); rel.append(f)
rec = {{o.name: [] for o in O}}
for f in range(1, {CLOSE0+20}+1):
    s.frame_set(f)
    dg = C.evaluated_depsgraph_get()
    for o in O: rec[o.name].append(o.evaluated_get(dg).matrix_world.copy())
bpy.ops.rigidbody.world_remove()
for o in list(D.objects):
    if o.name.startswith("COL_"): D.objects.remove(o)
late = 0; out = []
for o,f0 in zip(O,rel):
    o.animation_data_clear(); prev = None
    for f in range(f0, {CLOSE0+20}+1):
        l,q,_ = rec[o.name][f-1].decompose()
        if prev: q.make_compatible(prev)
        prev = q; o.location = l; o.rotation_quaternion = q; o.keyframe_insert("location",frame=f); o.keyframe_insert("rotation_quaternion",frame=f)
    for f,hid in ((1,True),(f0,False),({SLAM+12},True)):      # reset happens behind the closed lid
        o.hide_render = o.hide_viewport = hid; o.keyframe_insert("hide_render",frame=f); o.keyframe_insert("hide_viewport",frame=f)
    e = rec[o.name][-1].translation; late = max(late, (e-rec[o.name][{CLOSE0}-2].translation).length)
    if abs(e.x) > .53 or abs(e.y) > .31 or e.z < .1: out.append((o.name, [round(v,2) for v in e]))
s.frame_set(1)
tops = sorted(rec[o.name][-1].translation.z for o in O)
f"escaped: {{out}} | pile top {{tops[-1]:.2f}} median {{tops[len(tops)//2]:.2f}} | max drift after settling {{late:.3f}}"''', True)

def save():
    py(f'bpy.ops.wm.save_as_mainfile(filepath={str(HERE / "chest_loop.blend")!r}, compress=True, relative_remap=True); "saved"', True)

if __name__ == "__main__":
    for s in sys.argv[1:]: {"open": open_, "build": build, "sim": sim, "save": save}[s]()
