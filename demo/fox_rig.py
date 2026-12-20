#!/usr/bin/env python3
"""Rigging + animation test: rig the fox from demo/character.py and give it a looping walk cycle.
Run after character.py:  ./character.py && ./fox_rig.py rig forest portrait walk across render
Joint positions were measured on the evaluated mesh (python: slice the final verts), not guessed from the cage."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
from common import MATH, VM, NOISE, MIXC, RANGE, RAMP, BUMP, py

def call(name, args, show=True):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]
    if show or r.get("isError"): print(name, "→", r["content"][0]["text"][-1500:])
    return r

def rig():
    call("build", {"ops": [
        # one side only: every *.L bone gets its *.R twin automatically
        {"op": "armature", "name": "Rig", "bones": [
            {"name": "Root", "head": [0, 0, 0], "tail": [0, 0.15, 0], "deform": False},
            {"names": ["Hips", "Chest"], "chain": [[0, 0, 0.17], [0, 0, 0.32], [0, 0, 0.48]], "parent": "Root"},
            {"name": "Head", "head": [0, -0.01, 0.5], "tail": [0, -0.01, 0.85], "parent": "Chest"},
            # legs: 2-bone IK chain (knee slightly forward = bend direction), foot rides on the IK target so it stays flat
            {"name": "FootIK.L", "head": [0.115, 0, 0.035], "tail": [0.115, -0.07, 0.035], "parent": "Root", "deform": False},
            {"names": ["Thigh.L", "Shin.L"], "chain": [[0.115, 0, 0.2], [0.12, -0.015, 0.1], [0.115, 0, 0.035]], "parent": "Hips",
             "ik": {"target": "FootIK.L", "chain": 2}},
            {"name": "Foot.L", "head": [0.115, -0.005, 0.035], "tail": [0.115, -0.085, 0.03], "parent": "FootIK.L"},
            {"names": ["UpperArm.L", "Forearm.L"], "chain": [[0.15, 0, 0.42], [0.22, 0, 0.40], [0.29, 0, 0.36]], "parent": "Chest"},
            {"names": ["Tail1", "Tail2", "Tail3"], "chain": [[0, 0.08, 0.195], [0, 0.24, 0.195], [0, 0.34, 0.345], [0, 0.32, 0.515]], "parent": "Hips"},
        ]},
        # organic body: automatic weights (the MIRROR modifier maps the .L groups to the other half)
        {"op": "skin", "obj": "Body", "to": "Rig"},
        {"op": "skin", "obj": "Tail", "to": "Rig"},
        # hard parts ride rigidly on the head bone
        {"op": "skin", "obj": ["Head", "HeadFur", "Ear*", "Eye*", "Nose", "Mouth*"], "to": "Rig", "bone": "Head"},
    ]})
    # fur rides on the skin: every strand copies the blended weights of the skin triangle it grows from (one weight per strand, so it never shears)
    py('''
out=[]
for nm in ("Body","Tail"):
    o=D.objects[nm]; f=D.objects[nm+"Fur"]; T,B,nv=FUR[nm]; names=[g.name for g in o.vertex_groups]; W=np.zeros((nv,len(names)))
    for v in o.data.vertices:
        for g in v.groups: W[v.index,g.group]=g.weight
    S_=(W[T]*B[:,:,None]).sum(1); S_/=np.maximum(S_.sum(1),1e-6)[:,None]; Q=np.round(S_*40).astype(int)
    for gi,g in enumerate(names):
        vg=f.vertex_groups.new(name=g)
        for lv in np.unique(Q[:,gi]):
            if lv: vg.add((np.nonzero(Q[:,gi]==lv)[0][:,None]*7+np.arange(7)).ravel().tolist(), lv/40, "REPLACE")
    m=f.modifiers.new("Armature","ARMATURE"); m.object=D.objects["Rig"]; f.parent=D.objects["Rig"]; out.append((nm,int((Q.sum(1)==0).sum())))
f"strands without weights: {out}"''', True)
    call("look", {"obj": "Rig", "views": ["front", "right"], "bones": True, "size": 420, "save": "/tmp/blender-mcp/fox_bones.jpg"})


def forest():
    """set: mossy floor with a trodden path, grass, fallen leaves, mushrooms, blurred trunks fading into haze, warm back light"""
    call("build", {"ops": [{"op": "material", "name": n, "color": c, "roughness": r} for n, c, r in
        (("Moss", "#3c4a1e", .95), ("Trunk", "#4a3626", .9), ("GrassBlade", "#5d7d2a", .6), ("DryLeaf", "#b5641f", .6), ("CapRed", "#b3261c", .3), ("StemWhite", "#e8dfcc", .7))]}, show=False)
    HAZE = {"cd": "ShaderNodeCameraData", "hz": RANGE(3.2, 11, 0, 1), "he": {"type": "ShaderNodeEmission", "in": {"Color": "#c3cf9a", "Strength": .75}}, "hm": "ShaderNodeMixShader"}
    HL = ["cd.View Distance -> hz.Value", "hz -> hm.0", "Principled BSDF -> hm.1", "he -> hm.2", "hm -> Material Output.Surface"]
    call("nodes", {"tree": "material:Moss", "nodes": {"g": "ShaderNodeNewGeometry", "s": "ShaderNodeSeparateXYZ", "ax": MATH("ABSOLUTE"), "n": NOISE(Scale=7, Detail=10, Roughness=.7), "w": MATH("MULTIPLY_ADD", _1=.3, _2=-.15), "pa": MATH("ADD"), "pm": RANGE(.2, .36, 1, 0),
        "c": RAMP([.3, "#1f2a0e"], [.55, "#46591f"], [.8, "#75813a"]), "e": RAMP([.3, "#2b1d12"], [.7, "#6d5036"]), "m": MIXC(), "b": BUMP(.9, .03), **HAZE},
        "links": ["g.Position -> n.Vector", "g.Position -> s", "s.X -> ax.0", "n.Factor -> w.0", "ax -> pa.0", "w -> pa.1", "pa -> pm.Value", "n.Factor -> c.Factor", "n.Factor -> e.Factor", "c.Color -> m.A", "e.Color -> m.B", "pm -> m.Factor", "m.Result -> Principled BSDF.Base Color", "n.Factor -> b.Height", "b -> Principled BSDF.Normal", *HL]}, show=False)
    call("nodes", {"tree": "material:Trunk", "nodes": {"g": "ShaderNodeNewGeometry", "st": VM("MULTIPLY", _1=[9, 9, 1.3]), "n": NOISE(Scale=1, Detail=9, Roughness=.65, Distortion=.6), "c": RAMP([.35, "#1d140d"], [.65, "#6f5640"]), "b": BUMP(1, .05), **HAZE},
        "links": ["g.Position -> st.0", "st -> n.Vector", "n.Factor -> c.Factor", "c.Color -> Principled BSDF.Base Color", "n.Factor -> b.Height", "b -> Principled BSDF.Normal", *HL]}, show=False)
    py('''
import random
rnd=random.Random(11); col=D.collections.new("Forest"); C.scene.collection.children.link(col)
def add(name,V,F,mat,loc=(0,0,0)):
    me=D.meshes.new(name); me.from_pydata(V,[],F); me.materials.append(D.materials[mat]); me.shade_smooth(); o=D.objects.new(name,me); o.location=loc; col.objects.link(o); return o
add("Ground",[(-40,-40,0),(40,-40,0),(40,40,0),(-40,40,0)],[(0,1,2,3)],"Moss")
V=[];F=[]                                                     # grass: dense at the path edge, none on it
for i in range(42000):
    a=rnd.uniform(0,6.283); d=3.4*math.sqrt(rnd.random()); x,y=d*math.cos(a),d*math.sin(a); e=abs(x)+.05*math.sin(y*7)+rnd.gauss(0,.02)
    if e<.31 or math.sin(x*5+1)*math.sin(y*4.3)+rnd.gauss(0,.5)<-.35: continue
    h=rnd.uniform(.03,.1)*min(1,.35+(e-.31)*2.2); w=rnd.uniform(.0025,.005); b=rnd.uniform(0,6.283); dx,dy=math.cos(b),math.sin(b); l=h*rnd.uniform(.2,.7); k=len(V)
    V+=[(x-dy*w,y+dx*w,-.004),(x+dy*w,y-dx*w,-.004),(x+dx*l*.35-dy*w*.7,y+dy*l*.35+dx*w*.7,h*.6),(x+dx*l*.35+dy*w*.7,y+dy*l*.35-dx*w*.7,h*.6),(x+dx*l,y+dy*l,h)]; F+=[(k,k+1,k+3,k+2),(k+2,k+3,k+4)]
add("Grass",V,F,"GrassBlade")
V=[];F=[]
for i in range(230):                                          # fallen leaves: small folded quads lying flat
    a=rnd.uniform(0,6.283); d=2.8*math.sqrt(rnd.random()); x,y=d*math.cos(a),d*math.sin(a); s_=rnd.uniform(.014,.028); r_=rnd.uniform(0,6.283); k=len(V); u=Vector((math.cos(r_),math.sin(r_),rnd.uniform(-.15,.15)))*s_; v=Vector((-u.y,u.x,0))*.6; c=Vector((x,y,.006 if abs(x)<.33 else .03)); 
    V+=[c-u,c-u*.2+v+Vector((0,0,s_*.35)),c+u*1.2,c-u*.2-v+Vector((0,0,s_*.35))]; F+=[(k,k+1,k+2),(k,k+2,k+3)]
add("Leaves",V,F,"DryLeaf")
def lathe(name,prof,mat,loc,sc,n=28):
    V=[(r*math.cos(6.2832*i/n)*sc,r*math.sin(6.2832*i/n)*sc,z*sc) for r,z in prof for i in range(n)]; F=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(prof)-1) for i in range(n)]; return add(name,V,F,mat,loc)
for x,y,sc in ((-.52,.12,1),(-.6,.2,.65),(-.47,.24,.5),(.55,.5,.8),(-.66,-.62,.7)):
    lathe("Stem",[(.02,-.02),(.016,.03),(.013,.075),(.013,.1)],"StemWhite",(x,y,0),sc); lathe("Cap",[(.001,.082),(.04,.08),(.056,.084),(.058,.092),(.048,.112),(.028,.126),(.001,.131)],"CapRed",(x,y,0),sc)
    for _ in range(9): a=rnd.uniform(0,6.283); t=rnd.uniform(.15,.8); lathe("Dot",[(.0045,-.003),(.004,.0015),(.0001,.0025)],"StemWhite",(x+math.cos(a)*.052*t*sc,y+math.sin(a)*.052*t*sc,(.131-.036*t**2.2)*sc),sc*1.3,10)
for i in range(70):                                           # trunks only where the cameras look
    a=math.radians(rnd.uniform(62,205)); d=rnd.uniform(2.9,11); R_=rnd.uniform(.11,.26); n=14; x,y=d*math.cos(a),d*math.sin(a); lx,ly=rnd.gauss(0,.05),rnd.gauss(0,.05)
    prof=[(1.9,-.05),(1.35,.12),(1.08,.4),(1,1),(.9,2.5),(.75,6)]; V=[(x+lx*z+R_*q*math.cos(6.2832*k/n)*(1+.14*math.sin(k*2.1+i)),y+ly*z+R_*q*math.sin(6.2832*k/n)*(1+.14*math.sin(k*2.1+i)),z) for q,z in prof for k in range(n)]
    add("Tree",V,[(j*n+k,j*n+(k+1)%n,(j+1)*n+(k+1)%n,(j+1)*n+k) for j in range(len(prof)-1) for k in range(n)],"Trunk")
s=C.scene
for n,kind,e,loc,sz,c in (("Key","AREA",85,(-.6,-2.2,2.0),1.3,(1,.93,.82)),("Rim","AREA",150,(-1.6,1.7,1.9),.8,(1,.82,.55)),("Fill","AREA",22,(2.4,-1.4,.9),2,(.82,.92,1))):
    l=D.lights.new(n,kind); l.energy=e; l.size=sz; l.color=c; o=D.objects.new(n,l); s.collection.objects.link(o); o.location=loc; o.rotation_euler=(Vector((0,0,.5))-o.location).to_track_quat("-Z","Y").to_euler()
w=s.world or D.worlds.new("W"); s.world=w; w.use_nodes=True; b=w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground"); b.inputs[0].default_value=(.546,.624,.323,1); b.inputs[1].default_value=.75   # = the haze colour, or the horizon shows as a hard edge
c=D.objects.new("Cam",D.cameras.new("Cam")); s.collection.objects.link(c); s.camera=c; c.data.dof.use_dof=True
s.render.engine="BLENDER_EEVEE"; s.eevee.use_raytracing=True; s.eevee.taa_render_samples=64; s.view_settings.look="AgX - Punchy"; s.view_settings.exposure=.3
"forest"''', True)

def portrait(out=pathlib.Path(__file__).resolve().parent / "character.png"):
    """waving pose + still (the pose is reset afterwards so it does not leak into the walk)"""
    call("build", {"ops": [{"op": "pose", "obj": "Rig", "bones": {"Head": {"wrot": [0, 7, -6]}, "Chest": {"wrot": [0, -3, 0]}, "UpperArm.L": {"wrot": [0, -62, 10]}, "Forearm.L": {"wrot": [0, -28, 0]}, "UpperArm.R": {"wrot": [0, -22, 0]},
        "Tail1": {"wrot": [0, 0, -22]}, "Tail2": {"wrot": [0, -8, -14]}}}]})
    py(f'''
c=D.objects["Cam"]; c.location=(.85,-2.25,.72); c.data.lens=62; c.rotation_euler=(Vector((.0,.02,.49))-c.location).to_track_quat("-Z","Y").to_euler(); c.data.dof.focus_distance=(c.location-Vector((.05,-.17,.62))).length; c.data.dof.aperture_fstop=.9
s=C.scene; s.render.resolution_x=s.render.resolution_y=1200; s.render.resolution_percentage=100; s.render.image_settings.file_format="PNG"; s.render.filepath={str(out)!r}; bpy.ops.render.render(write_still=True); "portrait"''', True)
    call("build", {"ops": [{"op": "pose", "obj": "Rig", "reset": True, "bones": {}}]})


# Walk cycle, 24 frames. Feet: IK targets keyed along the classic path (contact → passing → toe-off → lifted swing),
# the right foot is the left one shifted half a cycle. Body: summed sine waves. Tail bones point back → rot Z sways.
A, H = 0.05, 0.04          # half stride, foot lift (m)
FEET = {1: [0, -A, 0], 7: [0, 0, 0], 13: [0, A, 0], 16: [0, 0.6 * A, 0.8 * H], 19: [0, 0, H], 22: [0, -0.8 * A, 0.5 * H]}
WALK = [
    {"bone": "UpperArm.L", "rot": [0, 0, 22], "phase": 0.25},                        # arms swing against the legs
    {"bone": "Hips", "wloc": [0, 0, 0.01], "harmonic": 2, "phase": 0.75},           # bob: lowest at contact
    {"bone": "Hips", "rot": [0, 7, 0]},                                              # pelvis twist
    {"bone": "Chest", "rot": [0, -10, 0]},                                           # shoulders counter-twist
    {"bone": "Head", "rot": [4, 0, 0], "harmonic": 2, "phase": 0.25},                # head nods against the bob
    {"bone": "Head", "rot": [0, 4, 0]},
    {"bone": "Tail1", "rot": [0, 0, 10], "phase": 0.1},                              # tail: the same sway, delayed down the chain
    {"bone": "Tail2", "rot": [0, 0, 14], "phase": 0.2},
    {"bone": "Tail3", "rot": [0, 0, 18], "phase": 0.3},
]

def walk():
    call("build", {"ops": [
        {"op": "anim", "obj": "Rig", "length": 24, "fps": 24, "mirror": True, "waves": WALK},
        # planted foot moves at constant speed (LINEAR) so root motion can match it exactly
        {"op": "anim", "obj": "Rig", "length": 24, "clear": False, "cycle": True, "interpolation": "LINEAR", "mirror": True, "mirror_shift": 12,
         "keys": {f: {"FootIK.L": {"wloc": p}} for f, p in FEET.items()}},
    ]})
    call("look", {"obj": "Rig", "frames": [1, 7, 13, 19], "views": ["right"], "size": 360, "cols": 4, "save": "/tmp/blender-mcp/fox_walk_side.jpg"})
    call("look", {"obj": "Rig", "frames": [1, 7, 13, 19], "views": ["front"], "size": 360, "cols": 4, "save": "/tmp/blender-mcp/fox_walk_front.jpg"})

def across(loops=4):
    """root motion: stance foot covers 2A per 12 frames → move the root exactly that fast, no foot sliding"""
    n = 24 * loops
    call("build", {"ops": [{"op": "anim", "obj": "Rig", "start": 1, "length": n, "clear": False, "cycle": False, "interpolation": "LINEAR",
                            "keys": {1: {"Root": {"wloc": [0, 0.4, 0]}}, 1 + n: {"Root": {"wloc": [0, 0.4 - 2 * A / 12 * n, 0]}}}}]})

def render(out=pathlib.Path(__file__).resolve().parent):
    call("python", {"code": f"""from mathutils import Vector
c = D.objects['Cam']; c.location = (2.1, -1.45, 0.62); c.data.lens = 38; c.data.dof.focus_distance = 2.5; c.data.dof.aperture_fstop = 1.6
c.rotation_euler = (Vector((0, -0.05, 0.42)) - c.location).to_track_quat('-Z', 'Y').to_euler()
sc = C.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1280, 720, 100
sc.eevee.taa_render_samples = 32
sc.frame_start, sc.frame_end = 1, 96
sc.render.image_settings.file_format = 'PNG'
sc.render.filepath = '/tmp/blender-mcp/walk/'
bpy.ops.render.render(animation=True)
sc.frame_set(1)"""})
    import subprocess
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "24", "-i", "/tmp/blender-mcp/walk/%04d.png",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(out / "fox_walk.mp4")], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "24", "-i", "/tmp/blender-mcp/walk/%04d.png", "-vf",
                    "scale=640:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
                    str(out / "fox_walk.gif")], check=True)

STAGES = {"rig": rig, "walk": walk, "across": across, "render": render, "forest": forest, "portrait": portrait}
for s in (sys.argv[1:] or ["rig", "walk", "across"]):
    STAGES[s]()
