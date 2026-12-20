#!/usr/bin/env python3
"""Stylised fox: box-modelled body (mirror workflow), head fused from primitives, cupped ears, fur strands combed by a direction field.

Usage: ./character.py            model + fur (about 130k strands)
       ./fox_rig.py rig portrait  pose, forest floor, render -> demo/character.png"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
from common import MATH, NOISE, MIXC, RANGE, RAMP, BUMP, py
def call(name, args, show=True):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]
    t = r["content"][0]["text"]
    if show or r.get("isError"): print(name, "→", t[-900:])
    return r
call("session", {"action": "new", "empty": True}, show=False)

# ---- BODY: one box, half + mirror, limbs extruded out of it (height ≈ 1.0 incl. head → chibi, ~2.3 heads)
call("build", {"ops": [
    {"op": "add", "type": "cube", "name": "Body", "size": [0.34, 0.24, 0.32], "at": [0, 0, 0.42]},
    {"op": "mod", "obj": "Body", "type": "MIRROR", "axis": "X"},  # first: clipping keeps the centre seam closed while editing
    {"op": "mesh", "obj": "Body", "steps": [
        # topology first, EVENLY spaced (uneven loops = grooves under subsurf). Coordinates are object-local:
        # torso spans x ±0.17, y ±0.12, z ±0.16
        {"cut": {"axis": "x", "at": [0.5, 0.75]}},      # centre + x=0.085 (leg / crotch split)
        {"cut": {"axis": "y", "at": [0.3, 0.7]}},
        {"cut": {"axis": "z", "at": [0.33, 0.66]}},     # z=-0.054, 0.051 → shoulder band above
        {"half": "+x"},
        # legs: outer bottom face, two segments
        {"select": "nz<-0.9 and x>0.08 and abs(y)<0.05"},
        {"extrude": 0.1}, {"scale": [0.95, 0.95, 1]}, {"extrude": 0.1},
        # feet: front face of the lowest leg segment
        {"select": "ny<-0.9 and z<-0.3"}, {"extrude": 0.06}, {"scale": [1.05, 1, 0.8]},
        # arms: side face in the shoulder band, out + down
        {"select": "nx>0.9 and x>0.16 and z>0.05 and abs(y)<0.05"},
        {"extrude": 0.06}, {"scale": [1, 0.85, 0.85]}, {"extrude": 0.1}, {"move": [0, 0, -0.06]},
        # neck nub
        {"select": "nz>0.9 and x<0.08 and abs(y)<0.05 and z>0.15"}, {"extrude": 0.035}, {"scale": [0.85, 0.85, 1]},
        # shape: soft belly, narrower shoulders-to-neck
        {"select": "y<-0.11 and z<0.0 and z>-0.1 and x<0.09", "mode": "verts"}, {"move": [0, -0.02, 0], "falloff": 0.1},
        {"select": "z>0.15 and x>0.15", "mode": "verts"}, {"move": [-0.015, 0, -0.01], "falloff": 0.06},
        # bean/pear torso: taper the chest, round the box corners
        {"select": "z>0.1 and x<0.18 and abs(y)<0.13", "mode": "verts"}, {"scale": [0.88, 0.9, 1], "pivot": "origin"},
        {"select": "abs(y)>0.11 and x>0.08 and abs(z)<0.17", "mode": "verts"}, {"scale": [0.93, 0.9, 1], "pivot": "origin"},
        {"select": "none"}]},
    {"op": "mod", "obj": "Body", "type": "CAST", "factor": 0.35, "index": 1},  # round the box toward a sphere
    {"op": "mod", "obj": "Body", "type": "SUBSURF", "levels": 2},
    {"op": "shade", "obj": "Body"},
    {"op": "material", "name": "Fur", "color": "#d9752c", "roughness": 0.8, "assign": "Body"},
    {"op": "material", "name": "EyeBlack", "color": "#0d0b0c", "roughness": 0.06, "coat": 1.0},
    {"op": "material", "name": "NoseSkin", "color": "#17120f", "roughness": 0.3, "coat": 0.4},
    {"op": "ground", "obj": ["Body"]},   # soles on z=0 before anything is placed in world coordinates
]})

# ---- HEAD, EARS, TAIL: overlapping primitives fused by a voxel remesh, then smoothed (one skin, no seams)
py('''
import numpy as np
def ell(bm, c, r, rot=None):
    M = Matrix.Translation(c) @ (rot or Matrix()) @ Matrix.Diagonal((*r,1)); bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=1, matrix=M)
def obj(name, me, mat="Fur"):
    me.materials.append(D.materials[mat]); o = D.objects.new(name, me); C.scene.collection.objects.link(o); return o
def bake(o):                                                  # modifiers -> real mesh: fur needs stable vertex indices
    me = D.meshes.new_from_object(o.evaluated_get(C.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = me; me.shade_smooth(); return o
b = bake(D.objects["Body"])                                   # box torso -> egg: pull the cross-section to an ellipse, narrow the chest
sm = lambda a,b,x: (lambda t: t*t*(3-2*t))(min(max((x-a)/(b-a),0),1))
for v in b.data.vertices:
    c = v.co+b.location; w = (1-sm(.15,.2,abs(c.x)))*sm(.13,.2,c.z); A,B = .165,.15; e = math.hypot(c.x/A,c.y/B)
    if e > 1e-4: k = 1+w*.85*(max(abs(c.x)/A,abs(c.y)/B)/e-1); v.co.x *= k; v.co.y *= k
    k = 1-.2*w*sm(.28,.5,c.z); v.co.x *= k; v.co.y *= k
    if c.z > .46 and abs(c.x) < .1: v.co.z += .05*sm(.46,.5,c.z)   # neck reaches well into the head
b.data.transform(Matrix.Translation(b.location)); b.location = (0,0,0); lo = min(v.co.z for v in b.data.vertices)
for v in b.data.vertices: v.co.z -= (lo+.003)*(1-sm(.03,.12,v.co.z))   # soles 3 mm into the ground
bm = bmesh.new()
ell(bm, (0,-.005,.67), (.2,.17,.165)); ell(bm, (0,-.165,.622), (.064,.1,.048), Matrix.Rotation(math.radians(6),4,"X"))
ell(bm, (0,-.1,.632), (.115,.11,.078))                          # bridge between skull and muzzle
for s in (-1,1): ell(bm, (s*.108,-.045,.618), (.104,.11,.084), Matrix.Rotation(s*-.35,4,"Y"))
me = D.meshes.new("Head"); bm.to_mesh(me); bm.free(); h = obj("Head", me)
m = h.modifiers.new("Fuse","REMESH"); m.mode = "VOXEL"; m.voxel_size = .009; m = h.modifiers.new("Soft","SMOOTH"); m.factor = .6; m.iterations = 9
bake(h)
for s,tag in ((1,""),(-1,".001")):                            # ears: cupped triangle + thickness, base sunk into the skull
    nu,nv = 17,18; V=[]; F=[]
    for j in range(nv):
        v=j/(nv-1); w=.088*(1-v)**.62+.002
        for i in range(nu): u=2*i/(nu-1)-1; V.append((u*w, .045*(1-u*u)*(1-v*.7)-.02*v, v*.2))
    F=[(j*nu+i,j*nu+i+1,(j+1)*nu+i+1,(j+1)*nu+i) for j in range(nv-1) for i in range(nu-1)]
    me = D.meshes.new("Ear"); me.from_pydata(V,[],F); o = obj("Ear"+tag, me); m = o.modifiers.new("T","SOLIDIFY"); m.thickness = .014; m.offset = 0; m = o.modifiers.new("S","SUBSURF"); m.levels = 1
    o.matrix_world = Matrix.Translation((s*.108,-.012,.762)) @ Matrix.Rotation(s*.42,4,"Y") @ Matrix.Rotation(s*.28,4,"Z") @ Matrix.Rotation(.06,4,"X"); C.view_layer.update(); bake(o)
    o.data.transform(o.matrix_world); o.matrix_world = Matrix()
P = [Vector(p) for p in ((0,.07,.195),(0,.15,.18),(0,.25,.2),(0,.335,.3),(0,.36,.42),(0,.335,.55),(0,.30,.63))]; R = [.026,.045,.072,.092,.09,.058,.004]
def path(t):                                                  # Catmull-Rom through the rig's tail chain
    t=min(max(t,0),.9999)*(len(P)-1); i=int(t); f=t-i; q=[min(max(k,0),len(P)-1) for k in (i-1,i,i+1,i+2)]
    g=lambda a,b,c,d: .5*(2*b+(c-a)*f+(2*a-5*b+4*c-d)*f*f+(3*b-a-3*c+d)*f**3)
    return g(*[P[k] for k in q]), max(g(*[R[k] for k in q]),.002)
V=[]; n=20; L=36
for j in range(L):
    p,r=path(j/(L-1)); q,_=path(j/(L-1)+.01); t=(q-p if j<L-1 else p-path(.98)[0]).normalized(); a=Vector((1,0,0)); b=t.cross(a)
    V += [p+(a*math.cos(2*math.pi*i/n)+b*math.sin(2*math.pi*i/n))*r for i in range(n)]
F=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(L-1) for i in range(n)]+[tuple(range(n))[::-1],tuple(range((L-1)*n,L*n))]
me = D.meshes.new("Tail"); me.from_pydata(V,[],F); obj("Tail", me); me.shade_smooth()
for n_ in ("Body","Head","Ear","Ear.001","Tail"):
    b=bmesh.new(); b.from_mesh(D.objects[n_].data); bmesh.ops.recalc_face_normals(b, faces=b.faces[:]); b.to_mesh(D.objects[n_].data); b.free()
"shapes"''', True)
# ---- FACE: raycast onto the finished head
py('''
def hit(x, z, name="Head"):
    ok,loc,nor,_ = D.objects[name].ray_cast(Vector((x,-1,z)), Vector((0,1,0))); return loc, nor
EYES=[]
for s,tag in ((1,""),(-1,".001")):
    loc,nor = hit(s*.092,.668); me = D.meshes.new("Eye"); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=40,v_segments=24,radius=1); bm.to_mesh(me); bm.free(); me.shade_smooth()
    e = obj("Eye"+tag, me, "EyeBlack"); e.matrix_world = Matrix.Translation(loc-nor*.012) @ nor.to_track_quat("-Y","Z").to_matrix().to_4x4() @ Matrix.Diagonal((.034,.024,.041,1)); EYES.append(loc)
    for k,(dx,dz,r) in enumerate(((.011,.015,.0085),(-.010,-.014,.004))):     # catch lights, same side on both eyes
        g = D.meshes.new("Glint"); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=16,v_segments=10,radius=r); bm.to_mesh(g); bm.free(); g.shade_smooth()
        C.view_layer.update(); ok,l,nn,_ = e.ray_cast(e.matrix_world.inverted() @ (loc+Vector((dx,-.3,dz))), (e.matrix_world.inverted().to_3x3() @ Vector((0,1,0))).normalized())
        o = obj(f"EyeGlint{tag}{k}", g, "Glint"); o.location = e.matrix_world @ l; o.scale = (1,.35,1)
tip = min((v.co for v in D.objects["Head"].data.vertices), key=lambda c: c.y).copy()
me = D.meshes.new("Nose"); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=32,v_segments=20,radius=1)
for v in bm.verts: v.co.x *= 1+.35*v.co.z                     # wider on top: rounded triangle
bm.to_mesh(me); bm.free(); me.shade_smooth(); o = obj("Nose", me, "NoseSkin"); o.location = tip+Vector((0,.006,.012)); o.scale = (.021,.016,.015); NOSE = o.location.copy()
def line(name, pts, r):                                       # mouth: follows the muzzle surface, half sunk
    cu = D.curves.new(name,"CURVE"); cu.dimensions="3D"; cu.bevel_depth=r; cu.bevel_resolution=3; sp=cu.splines.new("POLY"); sp.points.add(len(pts)-1)
    for q,(x,z) in zip(sp.points,pts): l,_=hit(x,z); q.co=(*l,1)
    cu.materials.append(D.materials["NoseSkin"]); o=D.objects.new(name,cu); C.scene.collection.objects.link(o)
z0 = NOSE.z-.012
line("Mouth1", [(0,z0-.014*i/6) for i in range(7)], .0022)
line("Mouth2", [(x:=-.036+.072*i/24, z0-.014-.011*math.sin(abs(x)/.036*math.pi)*1.0+.010*(abs(x)/.036)**2) for i in range(25)], .0024)
"face"''' .replace('EYES=[]','g_=D.materials.new("Glint"); b_=g_.node_tree.nodes["Principled BSDF"]; b_.inputs["Emission Color"].default_value=(1,1,1,1); b_.inputs["Emission Strength"].default_value=1.6\nEYES=[]'), True)

# ---- FUR: one mesh of tapered strands. Colour zones + comb direction are functions of position, so skin and fur always match
py('''
lin = lambda h: np.array([((c/255+.055)/1.055)**2.4 if c>10 else c/255/12.92 for c in bytes.fromhex(h[1:])])
ORANGE,DEEP,CREAM,DARK,TIP = map(lin,("#d8661c","#a8410f","#fbefdf","#2c1710","#fffaf0"))
ss = lambda a,b,x: (lambda t: t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
mix = lambda a,b,t: a*(1-t[:,None])+b*t[:,None]
NT = np.array(NOSE); TP = np.array([path(i/60)[0] for i in range(61)])
def tail_t(P): return np.argmin(((P[:,None,:]-TP[None])**2).sum(2),1)/60
def look(part, P, N, rnd):                                    # -> colour, comb direction, length, lift
    n=len(P); x,y,z=P.T; ax=abs(x); col=np.tile(ORANGE,(n,1)); j=rnd.normal(0,.008,n); lift=np.full(n,.38)
    if part=="Head":
        line=.625+.42*np.maximum(ax-.035,0); cream=ss(-.012,.012,line-z+j)*ss(.05,-.03,y+j); col=mix(mix(col,DEEP,.55*ss(.72,.83,z)),CREAM,cream)
        D_=P-(NT+np.array([0,-.02,.01])); D_[:,2]-=.25*cream*np.linalg.norm(D_,axis=1)
        d=np.linalg.norm(P-NT,axis=1); L=.0085+.0175*ss(.06,.2,d)+.022*cream*ss(.1,.16,ax); lift=.3+.08*ss(.08,.18,d)
        for e in EYES: q=np.linalg.norm((P-np.array(e))*np.array([1,.6,.85]),axis=1); L*=.42+.58*ss(.04,.085,q); lift=lift*(.7+.3*ss(.04,.08,q)); L[q<.0345]=0
        L[(d<.026)]=0; L[(abs(z-(NOSE.z-.026))<.012)&(ax<.038)&(y<NT[1]+.05)]*=.35
    elif part=="Ear":
        inner=ss(.2,.7,-N[:,1]); up=ss(.78,.95,z); col=mix(mix(col,DARK,ss(.45,.75,up)),CREAM,inner*(1-ss(.6,.85,up))); D_=np.stack([np.sign(x)*.35,.15-.3*inner,np.ones(n)],1); L=.012+.018*inner*(1-up); lift=.3+.25*inner
    elif part=="Tail":
        t=tail_t(P); col=mix(mix(col,DEEP,.5*ss(.25,.6,t)),TIP,ss(.70,.76,t+j*3)); D_=TP[np.minimum((t*60).astype(int)+3,60)]-TP[np.maximum((t*60).astype(int)-1,0)]; L=.02+.04*ss(.1,.4,t); L*=1-.35*ss(.9,1,t); lift=np.full(n,.42)
    else:
        front=ss(.02,-.05,y+j)*ss(.105,.07,ax+j-.02*ss(.35,.45,z))*ss(.16,.2,z); col=mix(col,CREAM,front); col=mix(col,DARK,np.maximum(ss(.105,.08,z+j),ss(.215,.24,ax+j)))
        arm=ss(.15,.19,ax)*ss(.3,.34,z); D_=np.stack([arm*np.sign(x)*1.2,np.zeros(n),-np.ones(n)],1); ruff=front*ss(.36,.46,z); L=.017+.028*ruff; L*=1-.5*np.maximum(ss(.13,.08,z),ss(.2,.26,ax)); L[z<.02]=0
    return col, D_, L, lift
def furry(name, part, count, seed=0, width=.0019):
    o=D.objects[name]; me=o.data; me.calc_loop_triangles(); nt=len(me.loop_triangles); T=np.empty(nt*3,"i"); me.loop_triangles.foreach_get("vertices",T); T=T.reshape(-1,3)
    V=np.empty(len(me.vertices)*3,"f"); me.vertices.foreach_get("co",V); V=V.reshape(-1,3); VN=np.empty(len(me.vertices)*3,"f"); me.vertices.foreach_get("normal",VN); VN=VN.reshape(-1,3); r=np.random.default_rng(seed)
    c,_,_,_=look(part,V,VN,r); a=me.color_attributes.new("Col","FLOAT_COLOR","POINT"); a.data.foreach_set("color",np.c_[c*(.85 if part=="Head" else .6),np.ones(len(V))].astype("f").ravel())     # undercoat: same zones, darker
    A=V[T]; ar=np.linalg.norm(np.cross(A[:,1]-A[:,0],A[:,2]-A[:,0]),axis=1); tri=r.choice(nt,count,p=ar/ar.sum()); u=np.sqrt(r.random(count)); w=r.random(count); B=np.stack([1-u,u*(1-w),u*w],1)
    P=(A[tri]*B[:,:,None]).sum(1); N=(VN[T[tri]]*B[:,:,None]).sum(1); N/=np.linalg.norm(N,axis=1)[:,None]
    col,D_,L,lift=look(part,P,N,r); k=L>.001; P,N,col,D_,L,lift,tri,B=[q[k] for q in (P,N,col,D_,L,lift,tri,B)]; n=len(P)
    t=D_-(D_*N).sum(1)[:,None]*N; t/=np.linalg.norm(t,axis=1)[:,None]+1e-9; clump=np.stack([np.sin(P@np.array([91,37,53.])),np.sin(P@np.array([41,83,67.])),np.sin(P@np.array([59,71,29.]))],1)
    t+=r.normal(0,.16,(n,3))+clump*.16; t-=(t*N).sum(1)[:,None]*N; t/=np.linalg.norm(t,axis=1)[:,None]+1e-9; S_=np.cross(t,N); L=L*r.uniform(.6,1.15,n)
    X=[];H=[0,.38,.72,1.0]; W=[1,.9,.6]
    for h,wd in zip(H,W+[0]):
        c=P-N*np.minimum(.002,L*.06)[:,None]+(t*(h*L)[:,None])+N*((lift*L)*(h*1.25-h*h*.55))[:,None]           # leaves the skin steeply, then lies down
        if wd: X+=[c-S_*(width*wd/2),c+S_*(width*wd/2)]
        else: X+=[c]
    X=np.stack(X,1).reshape(-1,3); b=np.arange(n)[:,None]*7; Q=np.concatenate([b+np.array([0,1,3,2]),b+np.array([2,3,5,4])],1).reshape(-1,4); TR=(b+np.array([4,5,6])).reshape(-1,3)
    f=D.meshes.new(name+"Fur"); f.vertices.add(len(X)); f.vertices.foreach_set("co",X.astype("f").ravel()); loops=np.concatenate([Q.ravel(),TR.ravel()]).astype("i"); f.loops.add(len(loops)); f.loops.foreach_set("vertex_index",loops)
    st=np.concatenate([np.arange(len(Q))*4,len(Q)*4+np.arange(len(TR))*3]).astype("i"); f.polygons.add(len(st)); f.polygons.foreach_set("loop_start",st); f.update(calc_edges=True); f.shade_smooth()
    tone=r.uniform(.78,1.18,n)[:,None]; cc=np.repeat(col*tone,7,0)*np.tile(np.array([.5,.5,.85,.85,1.05,1.05,1.2]),n)[:,None]; a=f.color_attributes.new("Col","FLOAT_COLOR","POINT"); a.data.foreach_set("color",np.c_[cc,np.ones(len(cc))].astype("f").ravel())
    f.normals_split_custom_set_from_vertices(np.repeat((N*1.0+t*.25)/np.linalg.norm(N+t*.25,axis=1)[:,None],7,0).astype("f"))    # shade with the skin normal: soft fur instead of noisy ribbons
    f.materials.append(D.materials["Strands"]); h=D.objects.new(name+"Fur",f); C.scene.collection.objects.link(h); FUR[name]=(T[tri],B,len(me.vertices)); return n
FUR={}
for nm,rough in (("Strands",.62),("Fur",.9)):
    m=D.materials.get(nm) or D.materials.new(nm); nt=m.node_tree; b=nt.nodes["Principled BSDF"]; a=nt.nodes.new("ShaderNodeVertexColor"); a.layer_name="Col"; nt.links.new(a.outputs[0],b.inputs["Base Color"]); b.inputs["Roughness"].default_value=rough; b.inputs["Specular IOR Level"].default_value=.25
    b.inputs["Sheen Weight"].default_value=.25 if nm=="Strands" else 0
[furry("Head","Head",95000,1),furry("Body","Body",48000,2),furry("Tail","Tail",34000,3,.0024),furry("Ear","Ear",11000,4),furry("Ear.001","Ear",11000,5)]''', True)
