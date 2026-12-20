#!/usr/bin/env python3
"""Grand orrery: working gear train, gemstone planets and an armillary sphere on an astronomer's desk, lit by its own sun (Cycles).

Usage: ./orrery.py build room shot save      -> demo/orrery.jpg, orrery_wide.jpg, orrery.blend     (needs a running blender-mcp and a GPU)
       ./orrery.py loop                       -> demo/orrery_loop.mp4 + .gif         (renders the saved .blend, about 18 min)
The gears are real: every wheel/pinion pair shares the same axle distance and the turn ratio equals the tooth ratio, so teeth stay meshed
and after one loop every planet has made a whole number of turns."""
from common import *

LOOP = 360                                # frames per loop
SUN = 8.1                                 # height of the sun
# name, orbit radius, size, turns per loop, wheel teeth, pinion teeth, arm height, gear height, start angle
PLANETS = [("Mercury", 1.42, .17, 7, 42, 42, 7.25, 4.35, 200), ("Venus", 1.95, .25, 5, 49, 35, 7.02, 4.60, 318), ("Earth", 2.8, .31, 4, 49, 28, 6.79, 4.85, 255),
           ("Mars", 3.6, .2, 3, 56, 24, 6.56, 5.10, 20), ("Jupiter", 4.48, .47, 2, 63, 18, 6.33, 5.35, 292), ("Saturn", 5.57, .3, 1, 70, 10, 6.10, 5.60, 222)]

HELP = LATHE + '''
import random
def col(name):
    c = D.collections.get(name) or D.collections.new(name)
    if c.name not in C.scene.collection.children: C.scene.collection.children.link(c)
    return c
def put(name, me, mat, parent=None, loc=(0,0,0), rot=(0,0,0), coll="Orrery", bevel=0, segs=2, angle=35):
    o = D.objects.new(name, me); o.location = loc; o.rotation_euler = rot; col(coll).objects.link(o); o.parent = parent
    if mat: (me.materials.clear(), me.materials.append(D.materials[mat]))
    if bevel: b = o.modifiers.new("Bevel","BEVEL"); b.width = bevel; b.segments = segs; b.limit_method = "ANGLE"; b.angle_limit = math.radians(30); b.harden_normals = True
    if hasattr(me, "polygons"): me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(angle))
    return o
def empty(name, parent=None, loc=(0,0,0)):
    o = D.objects.new(name, None); o.location = loc; o.empty_display_size = .3; col("Orrery").objects.link(o); o.parent = parent; return o
def mesh(name, V, F): me = D.meshes.new(name); me.from_pydata(V, [], F); me.update(); return me
def turned(name, prof, mat, parent=None, loc=(0,0,0), n=96, coll="Orrery", **k):      # lathe, closed at r=0, crisp steps
    V=[(r*math.cos(2*math.pi*i/n), r*math.sin(2*math.pi*i/n), z) for r,z in prof for i in range(n)]
    F=[(j*n+i, j*n+(i+1)%n, (j+1)*n+(i+1)%n, (j+1)*n+i) for j in range(len(prof)-1) for i in range(n)]; me = mesh(name,V,F)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    return put(name, me, mat, parent, loc, coll=coll, **k)
def ball(name, r, mat, parent=None, loc=(0,0,0), u=64, coll="Orrery", **k):
    me = D.meshes.new(name); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=u//2, radius=r); bm.to_mesh(me); bm.free(); return put(name, me, mat, parent, loc, coll=coll, angle=80, **k)
def prism(outer, inner, z0, z1):                                                         # plate between two loops of equal length
    n=len(outer); V=[(*p,z) for z in (z0,z1) for L in (outer,inner) for p in L]; F=[]
    for i in range(n): j=(i+1)%n; F += [(i,j,2*n+j,2*n+i),(n+j,n+i,3*n+i,3*n+j),(2*n+i,2*n+j,3*n+j,3*n+i),(j,i,n+i,n+j)]
    return V,F
def join(parts):
    V=[];F=[]
    for v,f in parts: k=len(V); V+=v; F+=[tuple(k+i for i in q) for q in f]
    return V,F
def circ(r,n,ph=0): return [(r*math.cos(ph+2*math.pi*i/n), r*math.sin(ph+2*math.pi*i/n)) for i in range(n)]
def gear(name, N, rp, h, mat, spokes=5, bore=.1, phase=0):
    """trapezoid teeth, tooth 0 centred on angle `phase`; rim + curved spokes + hub"""
    m=2*rp/N; ro,ri=rp+.82*m,rp-1.15*m; p=2*math.pi/N; prof=[(ri,-.5),(ri,-.36),(rp,-.235),(ro,-.13),(ro,.13),(rp,.235),(ri,.36)]
    O=[(r*math.cos(phase+(k+a)*p), r*math.sin(phase+(k+a)*p)) for k in range(N) for r,a in prof]; n=len(O); ang=[math.atan2(y,x) for x,y in O]
    solid = rp < .55; rim = bore if solid else ri-max(.07,.09*rp); parts=[prism(O,[(rim*math.cos(a),rim*math.sin(a)) for a in ang],0,h)]
    if not solid:
        hub=bore+.13; parts.append(prism(circ(hub,64),circ(bore,64),-.02,h+.02))
        for s in range(spokes):
            a0=2*math.pi*s/spokes; K=10; L=[];Rr=[]
            for i in range(K+1):
                t=i/K; r=hub-.03+(rim+.03-hub+.03)*t; a=a0+.35*math.sin(t*math.pi/2); w=(.055+.035*(1-t)+.03*(2*t-1)**2)*max(.8,rp)*.75; L.append((r*math.cos(a)-w*math.sin(a+.2), r*math.sin(a)+w*math.cos(a+.2))); Rr.append((r*math.cos(a)+w*math.sin(a+.2), r*math.sin(a)-w*math.cos(a+.2)))
            loop=Rr+L[::-1]; q=len(loop); V=[(*c,z) for z in (.015,h-.015) for c in loop]; F=[(i,(i+1)%q,q+(i+1)%q,q+i) for i in range(q)]
            for i in range(K): a,b,c,d=i,i+1,q-2-i,q-1-i; F += [(d,c,b,a),(q+a,q+b,q+c,q+d)]
            parts.append((V,F))
    return mesh(name,*join(parts))
def tube(name, pts, r, mat, parent=None, coll="Orrery", spline="BEZIER", res=8, radii=None):
    cu=D.curves.new(name,"CURVE"); cu.dimensions="3D"; cu.bevel_depth=r; cu.bevel_resolution=res; cu.resolution_u=24; cu.use_fill_caps=True; sp=cu.splines.new(spline)
    if spline=="BEZIER":
        sp.bezier_points.add(len(pts)-1)
        for i,(q,p) in enumerate(zip(sp.bezier_points,pts)): q.co=p; q.handle_left_type=q.handle_right_type="AUTO"; q.radius=radii[i] if radii else 1
    else:
        sp.points.add(len(pts)-1)
        for i,(q,p) in enumerate(zip(sp.points,pts)): q.co=(*p,1); q.radius=radii[i] if radii else 1
    cu.materials.append(D.materials[mat]); o=D.objects.new(name,cu); col(coll).objects.link(o); o.parent=parent; return o
'''

def brass(name, light, dark, rough):
    """polished metal with smudges, fine scratches and dark patina in the corners"""
    call("build", {"ops": [{"op": "material", "name": name, "color": light, "metallic": 1.0, "roughness": rough}]})
    call("nodes", {"tree": f"material:{name}", "nodes": {"tc": "ShaderNodeNewGeometry", "n": NOISE(Scale=1.7, Detail=8, Roughness=.65), "f": NOISE(Scale=9, Detail=3, Roughness=.5), "r": RANGE(.35, .7, rough * .7, rough * 1.9), "ra": MATH("ADD"), "rp": MATH("MULTIPLY", _1=.28),
        "ao": {"type": "ShaderNodeAmbientOcclusion", "props": {"samples": 16}, "in": {"Distance": .16}}, "am": RANGE(.35, .95, 1, 0), "an": MATH("MULTIPLY"), "nr": RANGE(.3, .6, .55, 1), "mix": MIXC(A=light, B=dark), "b": BUMP(.03, .01)},
        "links": ["tc.Position -> n.Vector", "tc.Position -> f.Vector", "n.Factor -> r.Value", "ao.AO -> am.Value", "f.Factor -> nr.Value", "am -> an.0", "nr -> an.1", "an -> mix.Factor", "mix.Result -> Principled BSDF.Base Color",
                  "an -> rp.0", "r -> ra.0", "rp -> ra.1", "ra -> Principled BSDF.Roughness", "f.Factor -> b.Height", "b -> Principled BSDF.Normal"]})

def build():
    call("session", {"action": "new", "empty": True})
    brass("Brass", "#e0ac55", "#4a2a10", .17); brass("OldBrass", "#b98642", "#2c1a0c", .27); brass("Silvered", "#d9d4c4", "#4a4234", .34); brass("Steel", "#aeb4ba", "#24211f", .2); brass("Copper", "#d08055", "#3a1a10", .2)
    call("build", {"ops": [{"op": "material", "name": "Enamel", "color": "#0b0a0c", "roughness": .25}, {"op": "material", "name": "Ebony", "color": "#1a0f0a", "roughness": .16, "coat": .8},
        {"op": "material", "name": "SunGlow", "color": "#000000", "emission": "#ffb45e", "emission_strength": 60}]})
    O = {"tc": "ShaderNodeTexCoord"}
    call("nodes", {"tree": "material:SunGlow", "nodes": {**O, "n": NOISE(Scale=3.2, Detail=8, Roughness=.65, Distortion=1.2), "c": RAMP([.3, "#ff6a14"], [.5, "#ffab4a"], [.68, "#ffe3a8"]), "s": RANGE(.3, .7, 2.2, 9), "lp": "ShaderNodeLightPath", "k": {"type": "ShaderNodeMix", "in": {"A": 230}}},
        "links": ["tc.Object -> n.Vector", "n.Factor -> c.Factor", "c.Color -> Principled BSDF.Emission Color", "n.Factor -> s.Value", "lp.Is Camera Ray -> k.Factor", "s -> k.B", "k.Result -> Principled BSDF.Emission Strength"]})
    def gem(name, nodes, links, rough=.12, metal=None):
        call("build", {"ops": [{"op": "material", "name": name, "color": "#888888", "roughness": rough, "coat": 1.0, "inputs": {"Coat Roughness": .03}}]})
        call("nodes", {"tree": f"material:{name}", "nodes": {**O, **nodes}, "links": links})
    BC = "Principled BSDF.Base Color"
    gem("Mercury", {"n": NOISE(Scale=16, Detail=10, Roughness=.7), "c": RAMP([.35, "#3b3633"], [.5, "#8d857c"], [.7, "#cfc6ba"])}, ["tc.Object -> n.Vector", "n.Factor -> c.Factor", f"c.Color -> {BC}"], .3)
    gem("Venus", {"m": VM("MULTIPLY", _1=[2, 2, 7]), "n": NOISE(Scale=1.6, Detail=9, Roughness=.6, Distortion=2.2), "c": RAMP([.3, "#7a3408"], [.48, "#d98a2b"], [.6, "#f6cf7d"], [.75, "#fff0c8"])}, ["tc.Object -> m.0", "m -> n.Vector", "n.Factor -> c.Factor", f"c.Color -> {BC}"])
    gem("Earth", {"n": NOISE(Scale=5.2, Detail=12, Roughness=.6, Distortion=.3), "land": RANGE(.54, .555), "sea": NOISE(Scale=14, Detail=8, Roughness=.75), "sc": RAMP([.35, "#04103f"], [.6, "#1138a8"], [.78, "#5e8be0"]), "mix": MIXC(B="#f0bd58"), "b": BUMP(.5, .02)},
        ["tc.Object -> n.Vector", "tc.Object -> sea.Vector", "n.Factor -> land.Value", "sea.Factor -> sc.Factor", "sc.Color -> mix.A", "land -> mix.Factor", f"mix.Result -> {BC}", "land -> Principled BSDF.Metallic", "land -> b.Height", "b -> Principled BSDF.Normal"])
    gem("Mars", {"n": NOISE(Scale=9, Detail=10, Roughness=.65, Distortion=.8), "c": RAMP([.3, "#3d0b05"], [.5, "#a52a12"], [.72, "#e2713c"])}, ["tc.Object -> n.Vector", "n.Factor -> c.Factor", f"c.Color -> {BC}"])
    for nm, sc, ramp in (("Jupiter", 10.5, ([.05, "#5a2c17"], [.25, "#c98e5e"], [.42, "#f3e2c6"], [.58, "#b4673a"], [.75, "#ecd0a4"], [.95, "#7b3f22"])), ("Saturn", 14, ([.05, "#a7803f"], [.35, "#e9cf95"], [.6, "#c9a35f"], [.9, "#f5e6bf"]))):
        gem(nm, {"sep": "ShaderNodeSeparateXYZ", "n": NOISE(Scale=4.5, Detail=8, Roughness=.6, Distortion=1.2), "w": MATH("MULTIPLY_ADD", _1=.22), "cmb": "ShaderNodeCombineXYZ", "bands": {"type": "ShaderNodeTexNoise", "props": {"noise_dimensions": "1D"}, "in": {"W": 0, "Scale": sc, "Detail": 3}}, "st": RANGE(.3, .7), "c": RAMP(*ramp)},
            ["tc.Object -> sep", "tc.Object -> n.Vector", "n.Factor -> w.0", "sep.Z -> w.2", "w -> bands.W", "bands.Factor -> st.Value", "st -> c.Factor", f"c.Color -> {BC}"])
    gem("Moon", {"n": NOISE(Scale=20, Detail=8), "c": RAMP([.3, "#8a8a90"], [.7, "#f2f0ea"])}, ["tc.Object -> n.Vector", "n.Factor -> c.Factor", f"c.Color -> {BC}"], .25)
    py(HELP + f'''
PL = {PLANETS!r}; LOOP = {LOOP}; Z = {SUN}; AX = math.radians(-62); DIST = 1.75
def spin(o, turns, phase=0):
    for f,a in ((1,phase),(LOOP+1,phase+turns*2*math.pi)): o.rotation_euler.z = a; o.keyframe_insert("rotation_euler", index=2, frame=f)
    for k in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves[0].keyframe_points: k.interpolation = "LINEAR"
# --- stand: ebony foot, brass mouldings, turned column
turned("Foot", [(0,-.02),(2.75,-.02),(2.8,.1),(2.72,.26),(2.5,.34),(2.42,.46),(2.0,.62),(1.5,.7),(0,.7)], "Ebony", bevel=.02)
turned("FootRing", [(2.45,.3),(2.62,.3),(2.66,.36),(2.62,.42),(2.4,.46)], "Brass"); 
turned("Column", [(0,.6),(1.2,.6),(1.22,.74),(1.02,.8),(.98,.92),(.62,1.05),(.42,1.3),(.36,1.6),(.5,1.72),(.5,1.86),(.36,1.95),(.4,2.3),(.6,2.65),(.66,2.9),(.52,3.15),(.34,3.3),(.32,3.42),(.5,3.5),(.5,3.6),(.4,3.68),(.46,3.84),(.9,3.98),(0,3.98)], "Brass", bevel=.012)
# --- gear cage: bottom plate, bridge, pillar
D_ = (math.cos(AX), math.sin(AX)); P_ = (math.cos(AX+math.pi), math.sin(AX+math.pi))
turned("BasePlate", [(0,3.96),(2.95,3.96),(3.0,4.0),(3.0,4.06),(2.95,4.1),(0,4.1)], "OldBrass", bevel=.01, angle=20)
V,F = prism(circ(2.8,160),circ(2.68,160),4.09,4.125); put("PlateInlay", mesh("PlateInlay",V,F), "Enamel")
def bar(name, r0, r1, w, z0, z1, ang, mat, parent=None, bevel=.015):
    c,s=math.cos(ang),math.sin(ang); V=[(r*c-k*w/2*s, r*s+k*w/2*c, z) for z in (z0,z1) for r,k in ((r0,-1),(r1,-1),(r1,1),(r0,1))]; return put(name, mesh(name,V,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]), mat, parent, bevel=bevel)
V,F = prism(circ(.72,96),circ(.5,96),5.84,5.94); put("BridgeEye", mesh("BridgeEye",V,F), "OldBrass", bevel=.01)
bar("Bridge", .62, 2.9, .34, 5.845, 5.935, AX, "OldBrass")
def pillar(a, r, z1): turned("Pillar", [(0,4.08),(.15,4.08),(.15,4.2),(.085,4.28),(.07,4.6),(.1,4.95),(.07,5.3),(.085,z1-.14),(.14,z1-.06),(.14,z1),(0,z1)], "Brass", None, (r*math.cos(a), r*math.sin(a), 0), n=40, bevel=.006)
pillar(AX, 2.78, 5.86)
for s in (-1,1): pillar(AX+s*2.1, 2.5, 5.86); bar("BridgeArm", .6, 2.62, .24, 5.845, 5.935, AX+s*2.1, "OldBrass")
def screw(x,y,z,r=.06): turned("Screw", [(0,z),(r,z),(r,z+.025),(r*.8,z+.045),(0,z+.045)], "Steel", None, (x,y,0), n=28, bevel=.004); bb=bar("ScrewSlot", -r*.85, r*.85, r*.22, z+.0445, z+.047, rnd.uniform(0,3), "Enamel", None, 0); bb.location=(x,y,0)
rnd = random.Random(1)
for a,r in ((AX,2.78),(AX+2.1,2.5),(AX-2.1,2.5)): screw(r*math.cos(a), r*math.sin(a), 5.93, .09)
for i in range(18): a=i*math.pi/9; screw(2.9*math.cos(a), 2.9*math.sin(a), 4.095, .045)
# --- countershaft with six pinions, meshing with six wheels on nested tubes
shaft = empty("Countershaft", None, (DIST*D_[0], DIST*D_[1], 0)); turned("Shaft", [(0,4.05),(.05,4.05),(.05,5.98),(.075,5.98),(.075,6.02),(0,6.05)], "Steel", shaft, n=32)
spin(shaft, -7)
root = empty("SunSpindle"); turned("Spindle", [(0,3.9),(.06,3.9),(.06,7.34),(.1,7.36),(.06,7.42),(.05,7.6),(0,7.6)], "Steel", root, n=32)
for i,(nm,R,sz,turns,Nw,Np,za,zg,start) in enumerate(PL):
    rw,rp = DIST*Nw/(Nw+Np), DIST*Np/(Nw+Np); tr = .10+.055*i; mats = ("Brass","Copper","Brass","OldBrass","Copper","Brass")
    orb = empty("Orbit_"+nm); spin(orb, turns, 0)
    put("Wheel_"+nm, gear("Wheel_"+nm,Nw,rw,.12,None,5+i%2,tr-.03,AX), mats[i], orb, (0,0,zg), bevel=.006)
    put("Pinion_"+nm, gear("Pinion_"+nm,Np,rp,.14,None,4,.045,AX+math.pi+math.pi/Np), "Steel" if rp<.6 else "OldBrass", shaft, (0,0,zg-.01), bevel=.005)
    V,F = prism(circ(tr,64),circ(tr-.048,64),zg-.03,za+.07); put("Tube_"+nm, mesh("Tube_"+nm,V,F), "Brass" if i%2 else "OldBrass", orb)
    V,F = prism(circ(tr+.14,64),circ(tr-.04,64),za-.075,za+.075); put("Collar_"+nm, mesh("Collar_"+nm,V,F), "Brass", orb, bevel=.012)
    arm = empty("Arm_"+nm, orb); arm.rotation_euler.z = math.radians(start)
    t0=tr+.08; tube("ArmRod_"+nm, [(t0,0,za),(R*.35,0,za),(R*.8,0,za),(R,0,za)], .045+.004*i, "Brass", arm, radii=[1.5,1.05,.85,.8]); tube("ArmTail_"+nm, [(-t0,0,za),(-t0-.25,0,za),(-t0-.5-.05*i,0,za)], .05, "Brass", arm, radii=[1.5,1,.8]); ball("Counter_"+nm, .125, "OldBrass", arm, (-t0-.55-.05*i,0,za), 40)
    ball("Knee_"+nm, .085, "Brass", arm, (R,0,za), 32)
    top = Z-sz*.95; turned("Post_"+nm, [(0,za),(.04,za),(.032,za+.1),(.026,top-.16),(.05,top-.1),(.05,top-.06),(.03,top-.03),(.09 if sz>.15 else .06,top+.02),(0,top+.05)], "Brass", arm, (R,0,0), n=32)
    pl = empty("Axis_"+nm, arm, (R,0,Z)); tilt={{"Earth":.41,"Saturn":.42,"Mars":.44}}.get(nm,.06); pl.rotation_euler=(tilt,.12,0)
    b = ball(nm, sz, nm, pl, u=96); spin(b, 6-i if i<5 else 3)
    if nm=="Saturn":
        for a_,b_,mt in ((.39,.47,"Brass"),(.485,.57,"OldBrass"),(.58,.61,"Brass")): V,F=prism(circ(b_,160),circ(a_,160),-.006,.006); put("SaturnRing", mesh("SaturnRing",V,F), mt, pl, bevel=.002)
        for k in range(4): a=k*math.pi/2; tube("RingPin",[(.28*math.cos(a),.28*math.sin(a),0),(.6*math.cos(a),.6*math.sin(a),0)],.008,"Brass",pl,spline="POLY",res=3)
    if nm=="Earth":
        lu = empty("Lunar", arm, (R,0,Z-.5)); spin(lu, 12); V,F=prism(circ(.075,40),circ(.02,40),-.03,.03); put("LunarCollar",mesh("LunarCollar",V,F),"Brass",lu,bevel=.006)
        tube("LunarArm",[(.05,0,0),(.28,0,-.02),(.43,0,.14),(.44,0,.44)],.015,"Brass",lu,res=5); ball("Moon",.072,"Moon",lu,(.44,0,.5),48)
# --- sun: glowing sphere on a cup, two tiers of rays
ball("Sun", .68, "SunGlow", None, (0,0,Z), 96); turned("SunCup", [(0,7.36),(.1,7.36),(.12,7.4),(.2,7.45),(.36,7.53),(.4,7.59),(.34,7.59),(0,7.48)], "Brass", None, n=64)
V=[];F=[]
for i in range(32):
    a=2*math.pi*i/32; long_=i%2==0; r0,r1,w=.6,(1.2 if long_ else .98),(.06 if long_ else .045); c,s=math.cos(a),math.sin(a); k=len(V)
    V+=[(r0*c-w*s,r0*s+w*c,0),(r0*c+w*s,r0*s-w*c,0),(r0*c,r0*s,.035),(r0*c,r0*s,-.035),(r1*c,r1*s,0)]; F+=[(k+2,k+4,k),(k+1,k+4,k+2),(k+3,k+4,k+1),(k,k+4,k+3)]
put("SunRays", mesh("SunRays",V,F), "Brass", None, (0,0,Z), angle=5)
# --- armillary sphere: horizon ring on four legs, meridian ring through the column collar, tilted ecliptic
hz = empty("Horizon", None, (0,0,Z)); V,F=prism(circ(7.22,256),circ(6.62,256),-.07,.07); put("HorizonRing",mesh("HorizonRing",V,F),"Brass",hz,bevel=.015)
V,F=prism(circ(7.2,256),circ(6.64,256),.06,.0735); put("Dial",mesh("Dial",V,F),"Silvered",hz)
for r in (7.18,6.94,6.66): V,F=prism(circ(r+.012,256),circ(r-.012,256),.068,.078); put("Line",mesh("Line",V,F),"Enamel",hz)
parts=[]
for i in range(360):
    a=math.radians(i); L=.21 if i%10==0 else (.15 if i%5==0 else .09); w=.011 if i%10==0 else .006; c,s=math.cos(a),math.sin(a); q=[(7.17,-w),(7.17-L,-w),(7.17-L,w),(7.17,w)]
    V=[(r*c-k*s,r*s+k*c,z) for z in (.067,.078) for r,k in q]; parts.append((V,[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]))
put("Ticks",mesh("Ticks",*join(parts)),"Enamel",hz)
font = D.fonts.load("/usr/share/fonts/liberation/LiberationSerif-Italic.ttf") if __import__("os").path.exists("/usr/share/fonts/liberation/LiberationSerif-Italic.ttf") else None
for i,t in enumerate(("ARIES","TAURUS","GEMINI","CANCER","LEO","VIRGO","LIBRA","SCORPIO","SAGITTARIUS","CAPRICORN","AQUARIUS","PISCES")):
    cu=D.curves.new("Sign","FONT"); cu.body=t; cu.size=.3; cu.align_x="CENTER"; cu.align_y="CENTER"; cu.extrude=.003; cu.space_character=1.15; a=math.radians(i*30+15); cu.materials.append(D.materials["Enamel"])
    if font: cu.font=font
    o=D.objects.new("Sign",cu); o.location=(6.8*math.cos(a),6.8*math.sin(a),.0765); o.rotation_euler=(0,0,a+math.pi/2); col("Orrery").objects.link(o); o.parent=hz
def ring(name,r1,r0,h,rot,mat): V,F=prism(circ(r1,256),circ(r0,256),-h/2,h/2); return put(name,mesh(name,V,F),mat,None,(0,0,Z),rot,bevel=.012)
MER = math.radians(38); ring("Meridian",6.66,6.4,.13,(math.pi/2,0,MER),"OldBrass"); ring("Ecliptic",6.4,6.24,.3,(math.radians(23.4),0,math.radians(20)),"Brass")
turned("MeridianCollar", [(0,1.32),(.66,1.32),(.72,1.38),(.72,1.8),(.66,1.86),(0,1.86)], "Brass", bevel=.01)
ball("Zenith", .17, "Brass", None, (0,0,Z+6.7)); turned("Finial", [(0,14.9),(.07,14.9),(.05,15.05),(.11,15.15),(.05,15.26),(.02,15.5),(0,15.65)], "Brass", n=32)
for k in range(4):
    a=MER+math.pi/4+k*math.pi/2; c,s=math.cos(a),math.sin(a); p=lambda r,z:(r*c,r*s,z)
    tube(f"Leg{{k}}", [p(1.9,.5),p(3.6,1.0),p(5.9,2.7),p(7.1,5.5),p(6.92,8.06)], .13, "Brass", radii=[1.5,1.05,.9,.85,.9]); ball("LegKnob",.2,"OldBrass",None,p(5.9,2.7),40); ball("LegCap",.17,"Brass",None,p(6.92,8.0),40)
C.scene.frame_start=1; C.scene.frame_end=LOOP; len(D.objects)''', True)


def chart(path):
    "star chart on aged paper, drawn with PIL"
    import random, math
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import numpy as np
    rnd = random.Random(8); n = 2400; g = np.random.default_rng(2); a = np.zeros((n, n))
    for k in (4, 9, 22, 60, 200): a += np.asarray(Image.fromarray(g.random((k, k)).astype("f")).resize((n, n), Image.BICUBIC)) * (4 / k) ** .45
    a = (a - a.min()) / (a.max() - a.min()); yy, xx = np.mgrid[-1:1:n * 1j, -1:1:n * 1j]; edge = np.clip((np.maximum(abs(xx), abs(yy)) - .8) / .2, 0, 1) ** 2
    base = np.array([226, 200, 150]) * (1 - .3 * a[..., None]) * (1 - .4 * edge[..., None]); im = Image.fromarray(base.clip(0, 255).astype("uint8")); d = ImageDraw.Draw(im); c = n // 2; ink, red = (58, 36, 22), (134, 48, 30)
    for r, w in ((1130, 7), (1105, 2), (1030, 3), (800, 2), (560, 2), (320, 2)): d.ellipse((c - r, c - r, c + r, c + r), outline=ink, width=w)
    for i in range(360):
        t = math.radians(i); L = 60 if i % 30 == 0 else 34 if i % 10 == 0 else 16; d.line([(c + r * math.cos(t), c + r * math.sin(t)) for r in (1105, 1105 - L)], fill=ink, width=3 if i % 10 == 0 else 1)
        if i % 30 == 0: d.line([(c + r * math.cos(t), c + r * math.sin(t)) for r in (60, 1030)], fill=(140, 108, 70), width=2)
    d.ellipse((c - 560 + 130, c - 560, c + 560 + 130, c + 560), outline=red, width=4)
    for _ in range(26):                                                # constellations: short random walks with stars on the joints
        t, r = rnd.uniform(0, 6.28), rnd.uniform(150, 900); p = [(c + r * math.cos(t), c + r * math.sin(t))]; h = rnd.uniform(0, 6.28)
        for _ in range(rnd.randint(3, 7)): h += rnd.uniform(-1.1, 1.1); q = rnd.uniform(50, 130); p.append((p[-1][0] + q * math.cos(h), p[-1][1] + q * math.sin(h)))
        p = [q for q in p if math.hypot(q[0] - c, q[1] - c) < 1010]
        if len(p) > 1: d.line(p, fill=ink, width=3)
        for x, y in p: s = rnd.uniform(6, 15); d.polygon([(x + (s if k % 2 == 0 else s * .4) * math.sin(k * math.pi / 5), y - (s if k % 2 == 0 else s * .4) * math.cos(k * math.pi / 5)) for k in range(10)], fill=ink)
    for _ in range(900): t, r = rnd.uniform(0, 6.28), 1020 * math.sqrt(rnd.random()); x, y, s = c + r * math.cos(t), c + r * math.sin(t), rnd.choice((1, 1, 2, 3)); d.ellipse((x - s, y - s, x + s, y + s), fill=ink)
    im.filter(ImageFilter.GaussianBlur(.8)).save(path, quality=90)

def room():
    "the desk, books, candles, a moonlit window, bookshelves out of focus, dust in the light"
    chart(HERE / "orrery_chart.jpg")
    wood("Walnut", 1.1, "#140a05", "#3c2112", "#6b4226", .3); wood("ShelfWood", 1.0, "#120904", "#2c180d", "#4a2c1a", .5)
    call("build", {"ops": [{"op": "material", "name": "Wax", "color": "#f1e3c6", "roughness": .4, "subsurface": .6, "inputs": {"Subsurface Radius": [1, .5, .25], "Subsurface Scale": .25}}, {"op": "material", "name": "Wick", "color": "#120c08", "roughness": .9},
        {"op": "material", "name": "Flame", "color": "#000000", "emission": "#ff9a3a", "emission_strength": 22}, {"op": "material", "name": "Pages", "color": "#d9c8a2", "roughness": .85}, {"op": "material", "name": "Chart", "color": "#d8bd8a", "roughness": .7},
        {"op": "material", "name": "Leather", "color": "#5a1f16", "roughness": .42}, {"op": "material", "name": "Dust", "color": "#000000", "emission": "#ffc98a", "emission_strength": 2.2}, {"op": "material", "name": "MoonLit", "color": "#000000", "emission": "#f2ead2", "emission_strength": 3.5}, {"op": "material", "name": "Night", "color": "#000000", "emission": "#22417c", "emission_strength": 1.0}]})
    call("nodes", {"tree": "material:Leather", "nodes": {"i": "ShaderNodeObjectInfo", "tc": "ShaderNodeTexCoord", "s": "ShaderNodeSeparateXYZ", "c": {"type": "ShaderNodeValToRGB", "ramp": [[0, "#4a120d"], [.18, "#1a2c20"], [.36, "#3a2210"], [.52, "#15203a"], [.68, "#5b3a17"], [.84, "#2b0f1c"]]},
        "n": NOISE(Scale=3, Detail=10, Roughness=.7), "g": NOISE(Scale=26, Detail=5), "d": RANGE(.35, .7, .6, 1.35), "h": "ShaderNodeHueSaturation", "b": BUMP(.25, .03),
        "z1": MATH("SUBTRACT", _1=.5), "z2": MATH("ABSOLUTE"), "b1": MATH("COMPARE", _1=.37, _2=.012), "b2": MATH("COMPARE", _1=.24, _2=.006), "bs": MATH("MAXIMUM"), "gold": MIXC(B="#d9a441")},
        "links": ["i.Random -> c.Factor", "tc.Object -> n.Vector", "tc.Object -> g.Vector", "n.Factor -> d.Value", "c.Color -> h.Color", "d -> h.Value", "tc.Generated -> s", "s.Z -> z1.0", "z1 -> z2.0", "z2 -> b1.0", "z2 -> b2.0", "b1 -> bs.0", "b2 -> bs.1",
                  "h.Color -> gold.A", "bs -> gold.Factor", "gold.Result -> Principled BSDF.Base Color", "bs -> Principled BSDF.Metallic", "g.Factor -> b.Height", "b -> Principled BSDF.Normal"]})
    call("nodes", {"tree": "material:Night", "nodes": {"tc": "ShaderNodeTexCoord", "s": "ShaderNodeSeparateXYZ", "g": RAMP([0, "#3f5f9c"], [.45, "#1c3568"], [1, "#070f2a"]), "n": NOISE(Scale=.35, Detail=9, Roughness=.62, Distortion=.6), "cl": RANGE(.48, .75, 0, .55), "m": MIXC(B="#8ea3c8"),
        "v": {"type": "ShaderNodeTexVoronoi", "in": {"Scale": 1.6}}, "st": RANGE(.03, .06, 9, 0), "a": MATH("ADD", _1=1.0)},
        "links": ["tc.Generated -> s", "s.Z -> g.Factor", "tc.Object -> n.Vector", "n.Factor -> cl.Value", "g.Color -> m.A", "cl -> m.Factor", "m.Result -> Principled BSDF.Emission Color", "tc.Object -> v.Vector", "v.Distance -> st.Value", "st -> a.0", "a -> Principled BSDF.Emission Strength"]})
    py(HELP + f'''
m = D.materials["Chart"].node_tree; t = m.nodes.new("ShaderNodeTexImage"); t.image = D.images.load({str(HERE / "orrery_chart.jpg")!r}); t.image.pack(); m.links.new(t.outputs[0], m.nodes["Principled BSDF"].inputs["Base Color"])
rnd = random.Random(5)
def box(name, size, loc, mat, rot=(0,0,0), bevel=.02, parent=None):
    bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1); bmesh.ops.scale(bm,vec=size,verts=bm.verts); me=D.meshes.new(name); bm.to_mesh(me); bm.free(); return put(name,me,mat,parent,loc,rot,coll="Room",bevel=bevel)
for i in range(9): box(f"Desk{{i}}", (46,2.98,.6), (rnd.uniform(-2,2),-12.6+3*i,-.3+rnd.uniform(-.004,.004)), "Walnut", bevel=.025)
def sheet(name, w, h, loc, rot, curl, mat):                          # paper: lies flat in the middle, corners lift
    n=40; V=[(w*(i/n-.5),h*(j/n-.5),.012+curl*max(0,abs(i/n-.5)*2-.55)**2*(.4+j/n)+curl*.8*max(0,abs(j/n-.5)*2-.7)**2) for j in range(n+1) for i in range(n+1)]; me=mesh(name,V,[(j*(n+1)+i,j*(n+1)+i+1,(j+1)*(n+1)+i+1,(j+1)*(n+1)+i) for j in range(n) for i in range(n)])
    u=me.uv_layers.new(name="UVMap"); [setattr(u.data[l.index],"uv",((l.vertex_index%(n+1))/n,(l.vertex_index//(n+1))/n)) for l in me.loops]; return put(name,me,mat,None,loc,rot,coll="Room",angle=90)
sheet("StarChart", 8.4, 8.4, (8.3,-4.4,0), (0,0,.28), 1.0, "Chart")
def book(x,y,z,w,d,h,rot):                                            # lying: two covers, spine, page block; everything overlaps
    e=D.objects.new("Book",None); e.location=(x,y,z); e.rotation_euler=(0,0,rot); col("Room").objects.link(e); s_=rnd.random()
    box("Cover",(w,d,h),(0,0,h/2),"Leather",bevel=.04,parent=e); box("PageBlock",(w-.1,d-.1+.12,h-.2),(0,-.1,h/2),"Pages",bevel=.01,parent=e); box("PageSide",(w+.012,d-.5,h-.2),(0,-.05,h/2),"Pages",bevel=.01,parent=e); return h
z=0
for w,d,h,rt in ((5.2,3.8,.85,.25),(4.6,3.4,.6,.05),(4.8,3.3,.95,.42),(3.7,2.7,.5,-.1)): z+=book(-10.2,1.2,z,w,d,h,rt)-.004
z=0
for w,d,h,rt in ((5,3.6,.7,-.35),(4.3,3.2,.9,-.1)): z+=book(11.4,4.2,z,w,d,h,rt)-.004
def candle(x,y,z,h,r=.34):
    turned("Candlestick",[(0,0),(1.0,0),(1.05,.08),(.95,.16),(.4,.26),(.2,.42),(.16,.7),(.3,.85),(.3,.95),(.16,1.08),(.2,1.3),(.62,1.4),(.66,1.48),(.6,1.5),(0,1.46)],"OldBrass",None,(x,y,z),n=48,coll="Room",bevel=.012)
    turned("Candle",[(0,1.42),(r,1.42),(r*1.02,1.42+h*.5),(r,1.42+h-.05),(r*.9,1.42+h),(r*.6,1.42+h-.07),(0,1.42+h-.1)],"Wax",None,(x,y,z),n=40,coll="Room",angle=60); t=1.42+h
    for k in range(5): a=rnd.uniform(0,6.28); L=rnd.uniform(.3,h*.7); tube("Drip",[(x+r*.97*math.cos(a),y+r*.97*math.sin(a),z+t-.03),(x+r*1.0*math.cos(a+.05),y+r*1.0*math.sin(a+.05),z+t-L)],.055,"Wax",None,"Room",res=4,radii=[.8,1.3])
    tube("WickT",[(x,y,z+t-.14),(x+.02,y,z+t+.16)],.022,"Wick",None,"Room",res=3)
    turned("Flame",[(0,t+.06),(.07,t+.12),(.115,t+.26),(.1,t+.44),(.05,t+.66),(0,t+.86)],"Flame",None,(x,y,z),n=24,coll="Room",angle=180).visible_shadow=False
    l=D.lights.new("CandleLight","POINT"); l.energy=260; l.color=(1,.55,.22); l.shadow_soft_size=.12; o=D.objects.new("CandleLight",l); o.location=(x,y,z+t+.4); col("Room").objects.link(o)
candle(-9.6,-3.2,0,2.6); candle(-11.6,-1.9,0,1.5); candle(15.2,-.4,0,3.1); candle(11.6,4.3,1.59,1.3)
# dividers lying on the chart: hinge, two legs touching the paper
hx,hy=10.4,-5.2; ball("DividerHinge",.2,"Brass",None,(hx,hy,.21),32,coll="Room")
for a in (2.25,2.75): tube("DividerLeg",[(hx,hy,.21),(hx+1.5*math.cos(a),hy+1.5*math.sin(a),.15),(hx+3.1*math.cos(a),hy+3.1*math.sin(a),.045)],.075,"Brass",None,"Room",radii=[1.1,.9,.25])
# shelves full of books behind the desk
Y0=15
for k in range(7): box("Shelf",(52,3.4,.35),(0,Y0,-8+4.6*k),"ShelfWood",bevel=.03)
for x in (-26,-15.5,-5,5.5,16,26): box("Upright",(.5,3.5,34),(x,Y0,7),"ShelfWood",bevel=.03)
box("ShelfBack",(54,.3,36),(0,Y0+1.8,7),"ShelfWood",bevel=0)
protos=[]
for k in range(6):
    X=-25.6+rnd.random()*.3
for lev in range(6):
    zb=-8+4.6*lev+.17
    for a,b in ((-26,-15.5),(-15.5,-5),(-5,5.5),(5.5,16),(16,26)):
        x=a+.3
        while x<b-.9:
            w=rnd.uniform(.35,.95); h=rnd.uniform(2.5,3.9); d=rnd.uniform(2,2.8)
            if rnd.random()<.06: x+=rnd.uniform(.4,1.4); continue
            if x+w>b-.28: break
            box("ShelfBook",(w,d,h),(x+w/2,Y0-1.5+d/2-rnd.uniform(0,.25),zb+h/2-.01),"Leather",bevel=.05); x+=w+.015
# tall window on the left: night sky, lead bars, moonlight
wx,wy=-19,9.5; e=D.objects.new("Window",None); e.location=(wx,wy,8); e.rotation_euler=(0,0,math.radians(48)); col("Room").objects.link(e)
box("Sky",(9,.1,20),(0,.5,0),"Night",bevel=0,parent=e); box("WallL",(8,.9,40),(-8.4,.2,0),"ShelfWood",bevel=0,parent=e)
for i in range(5): box("Bar",(.22,.4,20.4),(-4.5+2.25*i,.2,0),"ShelfWood",bevel=.03,parent=e)
for i in range(8): box("BarH",(9.2,.36,.18),(0,.2,-10+2.86*i),"ShelfWood",bevel=.03,parent=e)
ball("MoonDisc",.85,"MoonLit",e,(1.1,.3,3.4),48,coll="Room").visible_shadow=False
V=[];F=[]
for i in range(150):                                                  # dust: tiny glowing specks, denser near the sun
    a=rnd.uniform(0,6.28); q=rnd.uniform(1.5,15)**1; p=Vector((q*math.cos(a),q*math.sin(a)-1,rnd.uniform(1,15))); s_=rnd.uniform(.005,.012); k=len(V)
    V+=[p+Vector(v)*s_ for v in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1))]; F+=[(k+x,k+y,k+z_) for x in (0,1) for y in (2,3) for z_ in (4,5)]
put("Dust",mesh("Dust",V,F),"Dust",coll="Room").visible_shadow=False
for n,e_,loc,sz,c,to in (("Moonlight",9000,(-17,4,17),7,(.38,.58,1),(0,0,5)),("RimBack",3800,(15,7,17),5,(.45,.62,1),(0,0,7)),("SoftFront",3600,(10,-19,21),10,(1,.80,.58),(0,0,5)),("TopStrip",1700,(-5,-3,23),6,(1,.86,.7),(0,0,5))):
    l=D.lights.new(n,"AREA"); l.energy=e_; l.shape="DISK"; l.size=sz; l.color=c; o=D.objects.new(n,l); o.location=loc; o.rotation_euler=(Vector(to)-Vector(loc)).to_track_quat("-Z","Y").to_euler(); col("Room").objects.link(o); o.visible_camera=False
len(D.objects)''', True)

VIEWS = {"hero": ((8.2, -28.6, 15.6), (.7, -.4, 7.05), 43.5, .16), "close": ((4.4, -12.6, 12.4), (-.35, -.4, 7.2), 46, .42)}

def setup(samples=256):
    py(f'''
s=C.scene; p=C.preferences.addons["cycles"].preferences; p.compute_device_type="OPTIX"; p.get_devices()
for d in p.devices: d.use = d.type=="OPTIX"
s.render.engine="CYCLES"; s.cycles.device="GPU"; s.cycles.samples={samples}; s.cycles.use_denoising=True; s.cycles.denoiser="OPTIX"; s.cycles.max_bounces=8; s.cycles.sample_clamp_indirect=8; s.cycles.caustics_reflective=False; s.cycles.caustics_refractive=False
s.view_settings.look="AgX - Punchy"
cam=D.objects.get("Cam") or D.objects.new("Cam",D.cameras.new("Cam"))
if cam.name not in s.collection.objects: s.collection.objects.link(cam)
s.camera=cam; cam.data.clip_end=200; cam.data.dof.use_dof=True; cam.data.dof.aperture_blades=8
w=s.world or D.worlds.new("W"); s.world=w; w.use_nodes=True; b=w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground"); b.inputs[0].default_value=(.03,.045,.09,1); b.inputs[1].default_value=.8
t=D.node_groups.get("Glow")
if not t:                                                             # bloom around sun and flames
    t=D.node_groups.new("Glow","CompositorNodeTree"); t.interface.new_socket("Image",in_out="OUTPUT",socket_type="NodeSocketColor"); a=t.nodes.new("CompositorNodeRLayers"); g=t.nodes.new("CompositorNodeGlare"); o_=t.nodes.new("NodeGroupOutput")
    t.links.new(a.outputs["Image"],g.inputs["Image"]); t.links.new(g.outputs["Image"],o_.inputs[0])
    for k,v in (("Type","Bloom"),("Quality","High"),("Threshold",1.6),("Strength",.55),("Size",.62),("Smoothness",.3)):
        try: g.inputs[k].default_value=v
        except Exception as e: print("glare",k,e)
s.compositing_node_group=t; s.view_settings.exposure=.25; s.render.use_compositing=True
[(i.name,getattr(i,"default_value",None)) for i in t.nodes["Glare"].inputs if i.name in ("Type","Threshold","Strength","Size")]''', True)

def view(name, path, w, h, focus=(1.2, -3.6, 8.1)):
    at, to, lens, f = VIEWS[name]
    py(f'''
cam=C.scene.camera; cam.location={at}; cam.rotation_euler=(Vector({to})-Vector({at})).to_track_quat("-Z","Y").to_euler(); cam.data.lens={lens}; cam.data.dof.aperture_fstop={f}
cam.data.dof.focus_distance=(cam.matrix_basis.inverted() @ Vector({focus})).z*-1
s=C.scene; s.render.resolution_x,s.render.resolution_y={w},{h}; s.render.resolution_percentage=100; s.render.image_settings.file_format={"'JPEG'" if str(path).endswith("jpg") else "'PNG'"}; s.render.image_settings.quality=93; s.render.filepath={str(path)!r}; bpy.ops.render.render(write_still=True); "ok"''')

def verify():
    """whole loop: planets, arms and moon must not touch each other or the frame; meshing teeth may only graze"""
    py("""
from mathutils.bvhtree import BVHTree
dg=C.evaluated_depsgraph_get(); cache={}
def geo(o):
    if o.name not in cache:
        e=o.evaluated_get(dg); me=e.to_mesh(); cache[o.name]=(np.array([v.co for v in me.vertices]),[tuple(p.vertices) for p in me.polygons]); e.to_mesh_clear()
    return cache[o.name]
def bvh(objs):
    V=[];F=[]
    for o in objs: v,f=geo(o); M=np.array(o.matrix_world); k=len(V); V.extend((v@M[:3,:3].T+M[:3,3]).tolist()); F.extend(tuple(k+i for i in q) for q in f)
    return BVHTree.FromPolygons(V,F)
solid=lambda o:o.type in("MESH","CURVE")
arms={p[0]:[o for o in D.objects["Arm_"+p[0]].children_recursive if solid(o)] for p in PL}
frame=[o for o in D.objects if solid(o) and o.name.startswith(("Ecliptic","Meridian","HorizonRing","Leg","Pillar","Bridge","SunRays","Sun","Screw"))]
hits={}; teeth={}; fr=bvh(frame)
for f in range(1,LOOP+1):
    C.scene.frame_set(f); B={k:bvh(v) for k,v in arms.items()}; ks=list(B)
    for i,a in enumerate(ks):
        if B[a].overlap(fr): hits.setdefault(a+" x frame",[]).append(f)
        for b in ks[i+1:]:
            if B[a].overlap(B[b]): hits.setdefault(a+" x "+b,[]).append(f)
for f in range(1,LOOP+1,17):
    C.scene.frame_set(f)
    for k in arms:
        n=len(bvh([D.objects["Wheel_"+k]]).overlap(bvh([D.objects["Pinion_"+k]]))); teeth[k]=max(teeth.get(k,0),n)
C.scene.frame_set(1)
f"collisions: {({k:(len(v),v[:4]) for k,v in hits.items()}) or 'none'} | worst tooth overlaps (face pairs): {teeth}" """, True)

def shot():
    setup(700); view("close", HERE / "orrery.jpg", 2560, 1600); view("hero", HERE / "orrery_wide.jpg", 2560, 1600)

def save():
    py(f'C.scene.frame_set(1); bpy.ops.wm.save_as_mainfile(filepath={str(HERE / "orrery.blend")!r}, compress=True); "saved"', True)

def loop(first=1, last=LOOP, out=None):
    """render the saved orrery.blend in its own background Blender (about 3 s per frame on an RTX 5060), then encode mp4 + gif"""
    import subprocess, tempfile
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="orrery_")); out = pathlib.Path(out or HERE); at, to, lens, f = VIEWS["close"]
    code = f"""
import bpy
from mathutils import Vector
p=bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type="OPTIX"; p.get_devices()
for d in p.devices: d.use = d.type=="OPTIX"
s=bpy.context.scene; s.cycles.samples=72; s.cycles.use_animated_seed=False; s.render.use_persistent_data=True; s.render.use_motion_blur=True; s.render.motion_blur_shutter=.5
c=s.camera; a=Vector({at}); c.location=a; c.rotation_euler=(Vector({to})-a).to_track_quat("-Z","Y").to_euler(); c.data.lens={lens}; c.data.dof.aperture_fstop={f}
bpy.context.view_layer.update(); c.data.dof.focus_distance=-(c.matrix_world.inverted() @ Vector((1.2,-3.6,8.1))).z
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1280, 800, 100; s.render.image_settings.file_format="PNG"
s.frame_start, s.frame_end = {first}, {last}; s.render.filepath={str(tmp / "f_####")!r}; bpy.ops.render.render(animation=True)
"""
    subprocess.run(["blender", "-b", str(HERE / "orrery.blend"), "--python-exit-code", "1", "--python-expr", code], check=True, stdout=subprocess.DEVNULL)
    src = ["ffmpeg", "-loglevel", "error", "-y", "-framerate", "24", "-start_number", str(first), "-i", str(tmp / "f_%04d.png")]
    subprocess.run(src + ["-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out / "orrery_loop.mp4")], check=True)
    subprocess.run(src + ["-vf", "fps=12,scale=560:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", "-loop", "0", str(out / "orrery_loop.gif")], check=True)
    print("frames in", tmp)

STAGES = {k: globals()[k] for k in ("build", "room", "verify", "shot", "save", "loop") if k in globals()}
if __name__ == "__main__":
    for s in sys.argv[1:]: STAGES[s]()
