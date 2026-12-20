#!/usr/bin/env python3
"""Jungle ravine: every recipe in the skill's references/environments.md, in one scene.

Usage: python3 demo/environment.py [STAGE ...]     stages: rock moss water plants tree air planks verify shot
No arguments = all stages in order. The first stage (rock) starts a NEW scene. Needs a running blender-mcp."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc

def call(name, args):
    r = rpc("tools/call", {"name": name, "arguments": args})
    if "error" in r: sys.exit(f"{name}: {r['error']}")
    r = r["result"]
    print(name, "→", r["content"][0]["text"][-500:])
    if r.get("isError"): sys.exit(1)

# Measure the FINAL surface instead of guessing: probe(object, from, direction) -> hit point or None
PROBE = '''
def probe(name, o, d):
    ob = D.objects[name].evaluated_get(C.evaluated_depsgraph_get()); hit, loc, *_ = ob.ray_cast(Vector(o), Vector(d)); return loc if hit else None
def ground(x, y, rad=0): return min((h.z for dx in (-rad,0,rad) for dy in (-rad,0,rad) if (h := probe("Bank", (x+dx,y+dy,20), (0,0,-1)))), default=None)
'''
def py(code): call("python", {"code": code})

MATH = lambda op, **i: {"type": "ShaderNodeMath", "props": {"operation": op}, "in": {k[1:]: v for k, v in i.items()}}
NOISE = lambda **i: {"type": "ShaderNodeTexNoise", "in": {k.replace("_", " "): v for k, v in i.items()}}
MIXC = lambda **i: {"type": "ShaderNodeMix", "props": {"data_type": "RGBA"}, "in": i}
RANGE = lambda a, b, c=0.0, d=1.0: {"type": "ShaderNodeMapRange", "in": {"From Min": a, "From Max": b, "To Min": c, "To Max": d}}

VM = lambda op, **i: {"type": "ShaderNodeVectorMath", "props": {"operation": op}, "in": {k[1:]: v for k, v in i.items()}}

# Faceted rock: every Voronoi cell gets a random tilt, height = dot(p - cell centre, tilt). Soft noise alone looks like dough.
def facet(n, scale):
    return ({f"vor{n}": {"type": "ShaderNodeTexVoronoi", "in": {"Scale": scale}},
             f"cell{n}": VM("SUBTRACT"), f"tilt{n}": VM("SUBTRACT", _1=[0.5, 0.5, 0.5]), f"dot{n}": VM("DOT_PRODUCT"),
             f"amt{n}": MATH("MULTIPLY")},
            [f"warped -> vor{n}.Vector", f"warped -> cell{n}.0", f"vor{n}.Position -> cell{n}.1", f"vor{n}.Color -> tilt{n}.0",
             f"cell{n} -> dot{n}.0", f"tilt{n} -> dot{n}.1", f"dot{n}.Value -> amt{n}.0"])
_f1, _f2 = facet(1, 0.55), facet(2, 1.7)
FACET_NODES = {
    "pos": "GeometryNodeInputPosition", "nor": "GeometryNodeInputNormal",
    "stretch": VM("MULTIPLY", _1=[1, 1, 0.62]),                  # < 1 = tall blocks, > 1 = flat ledges
    "warp": NOISE(Scale=0.9, Detail=5, Roughness=0.6), "warpc": VM("SUBTRACT", _1=[0.5, 0.5, 0.5]),
    "warped": VM("MULTIPLY_ADD", _1=[0.8, 0.8, 0.8]),            # breaks the straight cell borders
    "big": NOISE(Scale=0.3, Detail=3), "bigc": MATH("SUBTRACT", _1=0.5), "bigm": MATH("MULTIPLY"),
    "fine": NOISE(Scale=3.5, Detail=6, Roughness=0.6), "finec": MATH("SUBTRACT", _1=0.5), "finem": MATH("MULTIPLY"),
    **_f1[0], **_f2[0], "s1": MATH("ADD"), "s2": MATH("ADD"), "s3": MATH("ADD"),
    "off": VM("SCALE"), "set": "GeometryNodeSetPosition"}
FACET_LINKS = ["pos -> stretch.0", "pos -> warp.Vector", "pos -> big.Vector", "pos -> fine.Vector", "warp.Color -> warpc.0", "warpc -> warped.0", "stretch -> warped.2",
    *_f1[1], *_f2[1], "big.Factor -> bigc.0", "bigc -> bigm.0", "Group Input.Big -> bigm.1", "Group Input.Small -> amt1.1", "Group Input.Small -> amt2.1",
    "fine.Factor -> finec.0", "finec -> finem.0", "Group Input.Fine -> finem.1",
    "bigm -> s1.0", "amt1 -> s1.1", "s1 -> s2.0", "amt2 -> s2.1", "s2 -> s3.0", "finem -> s3.1",
    "nor -> off.0", "s3 -> off.Scale", "off -> set.Offset", "Group Input.Geometry -> set.Geometry", "set -> Group Output.Geometry"]


def rock():
    """Displacement mapping: plain sheets -> cliffs, real geometry in two octaves, fine detail left to bump."""
    call("session", {"action": "new", "empty": True})
    py('''
def sheet(name, f, nu, nv):
    me = D.meshes.new(name)
    vs = [f(i/(nu-1), j/(nv-1)) for j in range(nv) for i in range(nu)]
    fs = [(j*nu+i, j*nu+i+1, (j+1)*nu+i+1, (j+1)*nu+i) for j in range(nv-1) for i in range(nu-1)]
    me.from_pydata(vs, [], fs); me.shade_smooth()
    o = D.objects.new(name, me); C.scene.collection.objects.link(o); return o
def cliff(u, v):                       # U-shaped wall around the pool, leaning back, open to the camera (-Y)
    a = math.radians(-35 + 250*u); g = math.exp(-((math.degrees(a)-75)/11)**2)   # g = notch for the waterfall: lower rim, vertical face
    r = 5.2 + 1.6*v*(1-g)
    return (r*1.05*math.cos(a), 1.5 + r*math.sin(a), -1.5 + 9.5*v*(1 - .2*g))
def bank(u, v):                        # ground ring sloping into the pool
    a = math.radians(-60 + 300*u); g = math.exp(-((math.degrees(a)-75)/22)**2); r0 = 2.5 + 3.1*g; r = r0 + (6.7-r0)*v   # bay: the pool reaches under the fall
    return (r*1.15*math.cos(a), 1.0 + r*math.sin(a), -0.9 + (1.7*min(1, v*2.2)**0.7 + 0.5*v) * min(1, 14*u, 14*(1-u)))
sheet("Cliff", cliff, 420, 170); sheet("Bank", bank, 300, 90)
[o.name for o in D.objects]''')
    for obj, big, small, fine in (("Cliff", 2.2, 1.05, 0.2), ("Bank", 0.7, 0.4, 0.1)):
        call("nodes", {"tree": f"geo:{obj}", "modifier": "Rock", "group": f"Rock_{obj}",
            "interface": [{"name": "Big", "type": "float", "default": big}, {"name": "Small", "type": "float", "default": small}, {"name": "Fine", "type": "float", "default": fine}],
            "nodes": FACET_NODES, "links": FACET_LINKS})
    # normals of the sheets must face the pool, or everything displaces backwards
    py('''
for n in ("Cliff","Bank"):
    me=D.objects[n].data; p=me.polygons[len(me.polygons)//2]; c=p.center
    good = (Vector((0,1.5,c.z))-c).dot(p.normal)>0 if n=="Cliff" else p.normal.z>0
    if not good: me.flip_normals()
"ok"''')
    call("build", {"ops": [{"op": "add", "type": "camera", "name": "Cam", "lens": 30, "at": [0.4, -10.5, 2.2], "look_at": [0, 2, 2.3]},
                           {"op": "add", "type": "light", "name": "Sun", "light": "SUN", "energy": 22, "color": "#ffdfa8", "at": [-5, 4, 11], "look_at": [0.5, 1, 0]}]})
    py('''
s=C.scene; s.camera=D.objects["Cam"]; s.render.resolution_x, s.render.resolution_y = 1280, 960
s.render.engine="BLENDER_EEVEE"; s.eevee.taa_render_samples=48; s.eevee.use_raytracing=True; s.view_settings.look="AgX - Punchy"
w=s.world or D.worlds.new("World"); s.world=w; w.use_nodes=True
b=w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground"); b.inputs[0].default_value=(0.25,0.42,0.45,1); b.inputs[1].default_value=0.4
"ok"''')


def moss():
    """Texture splatting: rock + moss mixed by a mask (up-facing + noise), plus a wet band at the waterline."""
    N = {"tc": "ShaderNodeNewGeometry", "sepn": "ShaderNodeSeparateXYZ", "sepp": "ShaderNodeSeparateXYZ",
         "patch": NOISE(Scale=0.9, Detail=8, Roughness=0.65), "patchm": MATH("MULTIPLY", _1=1.3), "mask": MATH("ADD"),
         "splat": RANGE(0.92, 1.12),                               # narrow range = crisp patches, wide = airbrushed
         "rockn": NOISE(Scale=1.6, Detail=10, Roughness=0.68, Distortion=0.6),
         "rockc": {"type": "ShaderNodeValToRGB", "ramp": [[0.3, "#3a3d35"], [0.5, "#7d7c70"], [0.72, "#b8b09a"]]},
         "mossn": NOISE(Scale=9, Detail=8, Roughness=0.7),
         "mossc": {"type": "ShaderNodeValToRGB", "ramp": [[0.3, "#1c3310"], [0.52, "#4a7024"], [0.75, "#8aa63a"]]},
         "col": MIXC(), "wet": RANGE(-0.25, 0.35, 1.0, 0.0), "wetc": MIXC(B="#0a0f0c"), "wetf": MATH("MULTIPLY", _1=0.65),
         "rough": RANGE(0, 1, 0.9, 0.35),
         "crack": NOISE(Scale=6, Detail=12, Roughness=0.72), "wet2": {"type": "ShaderNodeMath", "props": {"operation": "MULTIPLY", "use_clamp": True}, "in": {"1": 3.0}}, "dry": MATH("SUBTRACT", _0=1.0), "fuzzs": MATH("MULTIPLY"), "fuzz": NOISE(Scale=45, Detail=4, Roughness=0.8),
         "b1": {"type": "ShaderNodeBump", "in": {"Strength": 0.7, "Distance": 0.12}},
         "b2": {"type": "ShaderNodeBump", "in": {"Distance": 0.05}}}
    L = ["tc.Normal -> sepn", "tc.Position -> sepp", *[f"tc.Position -> {n}.Vector" for n in ("patch", "rockn", "mossn", "crack", "fuzz")],
         "patch.Factor -> patchm.0", "patchm -> mask.0", "sepn.Z -> mask.1", "mask -> splat.Value",
         "rockn.Factor -> rockc.Factor", "mossn.Factor -> mossc.Factor", "splat -> col.Factor", "rockc.Color -> col.A", "mossc.Color -> col.B",
         "sepp.Z -> wet.Value", "wet -> wetf.0", "wetf -> wetc.Factor", "col.Result -> wetc.A", "wetc.Result -> Principled BSDF.Base Color",
         "wet -> rough.Value", "rough -> Principled BSDF.Roughness",
         "crack.Factor -> b1.Height", "fuzz.Factor -> b2.Height", "wet -> wet2.0", "wet2 -> dry.1", "splat -> fuzzs.0", "dry -> fuzzs.1", "fuzzs -> b2.Strength", "b1 -> b2.Normal", "b2 -> Principled BSDF.Normal"]
    call("build", {"ops": [{"op": "material", "name": "MossyRock", "color": "#5a5a50", "assign": ["Cliff", "Bank"]}]})
    call("nodes", {"tree": "material:MossyRock", "nodes": N, "links": L})



LEAF_PY = '''
import random
def cards(name, n, length, width, droop, lift, mat, seed=1, segs=10):
    """One plant = n bent cards around a stem. UV: u across, v base->tip; the alpha mask cuts the leaf out of the card."""
    rnd = random.Random(seed); vs=[]; fs=[]; uvs=[]
    for k in range(n):
        yaw = 2*math.pi*(k/n) + rnd.uniform(-.35,.35); L = length*rnd.uniform(.65,1.1); d = droop*rnd.uniform(.7,1.3); a0 = lift*rnd.uniform(.8,1.15)
        R = Matrix.Rotation(yaw, 3, "Z"); p = Vector((0.02,0,0)); b = len(vs)
        for j in range(segs+1):
            t = j/segs; ang = a0 - d*t
            for sx in (-1,0,1):
                vs.append(R @ (p + Vector((0, sx*width/2, abs(sx)*width*0.16))))
                uvs.append(((sx+1)/2, t))
            p = p + Vector((math.cos(ang),0,math.sin(ang)))*L/segs
        for j in range(segs):
            for c in (0,1):
                i=b+j*3+c; fs.append((i,i+1,i+4,i+3))
    me=D.meshes.new(name); me.from_pydata(vs,[],fs); me.shade_smooth()
    uv=me.uv_layers.new(name="UVMap")
    for l in me.loops: uv.data[l.index].uv = uvs[l.vertex_index]
    me.materials.append(D.materials[mat]); o=D.objects.new(name,me); return o
def coll(name, objs):
    c=D.collections.get(name) or D.collections.new(name)
    if c.name not in C.scene.collection.children: C.scene.collection.children.link(c)
    for o in objs: c.objects.link(o)
    c.hide_viewport=True; c.hide_render=True
'''

def leaf_material(name, dark, light, leaflets, width):
    """Alpha mask + thin-leaf scattering. leaflets 0 = plain blade, 14+ = fern. width = half width of the leaf in UV."""
    N = {"uv": "ShaderNodeTexCoord", "sep": "ShaderNodeSeparateXYZ", "cen": MATH("SUBTRACT", _1=0.5), "u": MATH("ABSOLUTE"),
         # outline: width * sin(pi * v^0.6) -> widest near the base, pointed tip
         "vp": MATH("POWER", _1=0.6), "vpi": MATH("MULTIPLY", _1=3.1416), "env": MATH("SINE"), "envw": MATH("MULTIPLY", _1=width), "body": MATH("LESS_THAN"),
         # leaflets: stripes slanted toward the tip; the midrib always stays
         "slant": MATH("MULTIPLY", _1=0.35), "vs": MATH("SUBTRACT"), "freq": MATH("MULTIPLY", _1=leaflets * 6.2832), "wave": MATH("SINE"),
         "gap": MATH("GREATER_THAN", _1=-0.45 if leaflets else -2.0), "rib": MATH("LESS_THAN", _1=0.018), "lf": MATH("MAXIMUM"), "alpha": MATH("MULTIPLY"),
         "info": "ShaderNodeObjectInfo", "col": MIXC(A=dark, B=light), "tcol": MIXC(A=light, B="#c9d84a"),
         "trans": "ShaderNodeBsdfTranslucent", "thin": {"type": "ShaderNodeMixShader", "in": {"0": 0.45}}, "hole": "ShaderNodeBsdfTransparent", "cut": "ShaderNodeMixShader"}
    L = ["uv.UV -> sep", "sep.X -> cen.0", "cen -> u.0", "sep.Y -> vp.0", "vp -> vpi.0", "vpi -> env.0", "env -> envw.0", "u -> body.0", "envw -> body.1",
         "u -> slant.0", "sep.Y -> vs.0", "slant -> vs.1", "vs -> freq.0", "freq -> wave.0", "wave -> gap.0", "u -> rib.0", "gap -> lf.0", "rib -> lf.1", "lf -> alpha.0", "body -> alpha.1",
         "info.Random -> col.Factor", "col.Result -> Principled BSDF.Base Color", "info.Random -> tcol.Factor", "tcol.Result -> trans.Color",
         "Principled BSDF -> thin.1", "trans -> thin.2", "alpha -> cut.0", "hole -> cut.1", "thin -> cut.2", "cut -> Material Output.Surface"]
    call("build", {"ops": [{"op": "material", "name": name, "color": dark, "roughness": 0.5}]})
    call("nodes", {"tree": f"material:{name}", "nodes": N, "links": L})

def scatter(obj, coll, dist, zmin, up, scale, clump, seed):
    """Poisson disk sampling: minimum distance, only where the surface is flat enough and above water, thinned into clumps by noise."""
    call("nodes", {"tree": f"geo:{obj}", "modifier": coll, "group": f"Scatter_{obj}_{coll}",
        "nodes": {
            "dist": {"type": "GeometryNodeDistributePointsOnFaces", "props": {"distribute_method": "POISSON"}, "in": {"Distance Min": dist, "Density Max": 3 / dist**2, "Seed": seed}},
            "pos": "GeometryNodeInputPosition", "nor": "GeometryNodeInputNormal", "sn": "ShaderNodeSeparateXYZ", "sp": "ShaderNodeSeparateXYZ",
            "flat": MATH("GREATER_THAN", _1=up), "dry": MATH("GREATER_THAN", _1=zmin), "both": MATH("MULTIPLY"),
            "xy": VM("MULTIPLY", _1=[1, 1, 0]), "dfall": VM("DISTANCE", _1=[1.4, 6.0, 0]), "clear": MATH("GREATER_THAN", _1=1.7), "both2": MATH("MULTIPLY"),
            "clump": NOISE(Scale=0.9, Detail=2), "clumpr": RANGE(clump, clump + 0.12), "dens": MATH("MULTIPLY"),
            "half": {"type": "ShaderNodeMix", "props": {"data_type": "VECTOR"}, "in": {"Factor": 0.35, "A": [0, 0, 1]}},   # plants grow up, only lean with the slope
            "align": {"type": "FunctionNodeAlignRotationToVector", "props": {"axis": "Z"}},
            "spin": {"type": "FunctionNodeRandomValue", "props": {"data_type": "FLOAT"}, "in": {"Max": 6.283}}, "comb": "ShaderNodeCombineXYZ", "eul": "FunctionNodeEulerToRotation",
            "rot": {"type": "FunctionNodeRotateRotation", "props": {"rotation_space": "LOCAL"}},
            "size": {"type": "FunctionNodeRandomValue", "props": {"data_type": "FLOAT"}, "in": {"Min": scale[0], "Max": scale[1], "Seed": 5}},
            "coll": {"type": "GeometryNodeCollectionInfo", "in": {"Collection": coll, "Separate Children": True, "Reset Children": True}},
            "pick": {"type": "FunctionNodeRandomValue", "props": {"data_type": "INT"}, "in": {"Max": 9, "Seed": 7}},
            "inst": {"type": "GeometryNodeInstanceOnPoints", "in": {"Pick Instance": True}}, "join": "GeometryNodeJoinGeometry"},
        "links": ["Group Input.Geometry -> dist.Mesh", "nor -> sn", "pos -> sp", "sn.Z -> flat.0", "sp.Z -> dry.0", "flat -> both.0", "dry -> both.1",
                  "pos -> clump.Vector", "clump.Factor -> clumpr.Value", "clumpr -> dens.0", "pos -> xy.0", "xy -> dfall.0", "dfall.Value -> clear.0", "both -> both2.0", "clear -> both2.1", "both2 -> dens.1", "dens -> dist.Density Factor",
                  "dist.Normal -> half.B", "half.Result -> align.Vector", "spin.Value -> comb.Z", "comb -> eul", "align -> rot.Rotation", "eul -> rot.Rotate By",
                  "dist.Points -> inst.Points", "coll -> inst.Instance", "pick.Value -> inst.Instance Index", "rot -> inst.Rotation", "size.Value -> inst.Scale",
                  "Group Input.Geometry -> join", "inst -> join", "join -> Group Output.Geometry"]})

def plants():
    """Alpha-masked leaf cards, thin-leaf scattering, Poisson scatter in two size layers."""
    leaf_material("Fern", "#2c5a1c", "#5f8f2e", 16, 0.46)
    leaf_material("Blade", "#1f4d22", "#3f7a2c", 0, 0.34)
    py(LEAF_PY + '''
coll("Ferns", [cards(f"Fern{i}", 8+i, .9, .30, 1.5+.2*i, 1.15, "Fern", i) for i in range(4)])
coll("Broad", [cards(f"Broad{i}", 6+i, .6, .26, 1.3, 1.0, "Blade", 20+i) for i in range(3)])
"ok"''')
    scatter("Bank", "Ferns", 0.42, 0.25, 0.45, (0.6, 1.25), 0.42, 1)
    scatter("Bank", "Broad", 0.22, 0.12, 0.35, (0.35, 0.8), 0.45, 4)
    scatter("Cliff", "Ferns", 0.5, 0.6, 0.3, (0.5, 1.0), 0.42, 2)


def tree():
    """Fractal tree: recursive branches as one bevelled curve (radius per point), leaves instanced on the twig ends."""
    leaf_material("Leaf", "#24501a", "#4c7c26", 0, 0.4)
    call("build", {"ops": [{"op": "material", "name": "Bark", "color": "#3d2c1f", "roughness": 0.9}]})
    call("nodes", {"tree": "material:Bark", "nodes": {"tc": "ShaderNodeTexCoord", "map": {"type": "ShaderNodeMapping", "in": {"Scale": [7, 7, 1.2]}}, "n": NOISE(Scale=1.6, Detail=10, Roughness=0.65, Distortion=0.8),
        "r": {"type": "ShaderNodeValToRGB", "ramp": [[0.35, "#1d140d"], [0.6, "#6b5440"]]}, "b": {"type": "ShaderNodeBump", "in": {"Strength": 0.9, "Distance": 0.06}}},
        "links": ["tc.Object -> map", "map -> n.Vector", "n.Factor -> r.Factor", "r.Color -> Principled BSDF.Base Color", "n.Factor -> b.Height", "b -> Principled BSDF.Normal"]})
    py(PROBE + LEAF_PY + '''
def grow(name, base, seed, length=3.0, radius=.3, depth=6, lean=(0,0,1)):
    rnd=random.Random(seed); cu=D.curves.new(name,"CURVE"); cu.dimensions="3D"; cu.bevel_depth=1; cu.bevel_resolution=3; tips=[]
    def branch(p,d,L,r,lv):
        n=5; pts=[(p.copy(),r)]
        for i in range(n):                                   # wander a little every step, bend up toward the light
            d=(d+Vector([rnd.gauss(0,.13) for _ in range(3)])+Vector((0,0,.05))).normalized(); p=p+d*L/n; pts.append((p.copy(), r*(1-.35*(i+1)/n)))
            if lv<=2: tips.append((p.copy(),d.copy()))
        s=cu.splines.new("POLY"); s.points.add(len(pts)-1)
        for q,(a,b) in zip(s.points,pts): q.co=(*a,1); q.radius=b
        if lv==0: return
        for k in range(3 if lv<5 else 2):                    # children: shorter, thinner, 30-55 deg off the parent
            side=d.orthogonal().normalized(); side.rotate(Matrix.Rotation(2.4*k+rnd.uniform(0,1.5),3,d)); a=math.radians(rnd.uniform(28,55))
            branch(p-d*.02, (d*math.cos(a)+side*math.sin(a)).normalized(), L*rnd.uniform(.62,.82), r*.65*rnd.uniform(.75,1), lv-1)
    base=(base[0],base[1],ground(base[0],base[1],radius)-.35)   # lowest ground under the whole trunk, then sunk in
    branch(Vector((0,0,0)),Vector(lean).normalized(),length,radius,depth-1)
    o=D.objects.new(name,cu); o.location=base; C.scene.collection.objects.link(o); cu.materials.append(D.materials["Bark"])
    me=D.meshes.new(name+"_Leaves"); me.from_pydata([t[0] for t in tips],[],[]); at=me.attributes.new("dir","FLOAT_VECTOR","POINT")
    for i,t in enumerate(tips): at.data[i].vector=t[1]
    l=D.objects.new(name+"_Leaves",me); l.parent=o; C.scene.collection.objects.link(l); return len(tips)
coll("LeafTufts",[cards(f"Tuft{i}",5,.28,.15,.8,.5,"Leaf",40+i,4) for i in range(3)])
a=grow("TreeL",(-4.6,.2,.8),3,lean=(.25,-.05,1)); b=grow("TreeR",(5.0,2.0,.8),8,length=2.8,lean=(-.25,-.1,1))
(a,b)''')
    for t in ("TreeL", "TreeR"):
        call("nodes", {"tree": f"geo:{t}_Leaves", "modifier": "Leaves", "group": f"{t}_GN", "nodes": {
            "dir": {"type": "GeometryNodeInputNamedAttribute", "props": {"data_type": "FLOAT_VECTOR"}, "in": {"Name": "dir"}},
            "align": {"type": "FunctionNodeAlignRotationToVector", "props": {"axis": "Z"}},
            "size": {"type": "FunctionNodeRandomValue", "props": {"data_type": "FLOAT"}, "in": {"Min": 0.6, "Max": 1.3}},
            "coll": {"type": "GeometryNodeCollectionInfo", "in": {"Collection": "LeafTufts", "Separate Children": True, "Reset Children": True}},
            "pick": {"type": "FunctionNodeRandomValue", "props": {"data_type": "INT"}, "in": {"Max": 9}},
            "inst": {"type": "GeometryNodeInstanceOnPoints", "in": {"Pick Instance": True}}},
            "links": ["Group Input.Geometry -> inst.Points", "dir.Attribute -> align.Vector", "align -> inst.Rotation", "size.Value -> inst.Scale", "coll -> inst.Instance", "pick.Value -> inst.Instance Index", "inst -> Group Output.Geometry"]})


def water():
    """Pool: dark, smooth, two ripple scales, foam near the fall. Waterfall: layered sheets cut into strands by stretched noise. Both animated."""
    py(PROBE + '''
me=D.meshes.new("Water"); me.from_pydata([(-40,-40,-.2),(40,-40,-.2),(40,40,-.2),(-40,40,-.2)],[],[(0,1,2,3)]); o=D.objects.new("Water",me); C.scene.collection.objects.link(o)
X=1.4; xs=[X+d for d in (-.8,-.4,0,.4,.8)]
rim=max(h.z for x in xs for y in np.arange(5.5,8.5,.1) if (h:=probe("Cliff",(x,y,20),(0,0,-1))))          # highest rock the water must clear
face=min(h.y for x in xs for z in np.arange(.2,rim,.25) if (h:=probe("Cliff",(x,0,z),(0,1,0))) and h.y<8.5)   # nearest rock it must not cut through
C.scene["fall"]=(X,face-.45,rim)
def fall(name,x,w,gap,seed,nu=10,nv=48):
    """starts behind the rim, bends over it, drops clear of the face, ends 0.4 m under the water"""
    yb=face+3.0; yf=face-gap; vs=[];uvs=[]
    path=[(yb,rim+.12),(face+.6,rim+.1)]+[(yf+(face+.6-yf)*(1-math.sin(q)),rim+.1-.55*(1-math.cos(q))) for q in np.linspace(.15,math.pi/2,8)]+[(yf,-.6)]
    P=[Vector((0,*q)) for q in path]; D_=[0]
    for a,b in zip(P,P[1:]): D_.append(D_[-1]+(b-a).length)
    for j in range(nv+1):
        d=D_[-1]*j/nv; k=max(i for i in range(len(P)-1) if D_[i]<=d+1e-6); q=P[k].lerp(P[k+1],(d-D_[k])/(D_[k+1]-D_[k])); t=j/nv
        for i in range(nu+1):
            u=i/nu; vs.append((x+(u-.5)*w*(.8+.35*t)+.05*math.sin(5*t+seed), q.y+.07*math.sin(u*7+seed), q.z)); uvs.append((u,t))
    fs=[(j*(nu+1)+i,j*(nu+1)+i+1,(j+1)*(nu+1)+i+1,(j+1)*(nu+1)+i) for j in range(nv) for i in range(nu)]
    me=D.meshes.new(name); me.from_pydata(vs,[],fs); me.shade_smooth(); uv=me.uv_layers.new(name="UVMap")
    for l in me.loops: uv.data[l.index].uv=uvs[l.vertex_index]
    o=D.objects.new(name,me); C.scene.collection.objects.link(o)
fall("Fall1",X,1.3,.3,0); fall("Fall2",X+.08,1.0,.48,2); fall("Fall3",X-.12,.6,.66,5)
"rim %.2f face %.2f" % (rim,face)''')
    call("build", {"ops": [{"op": "material", "name": "Pool", "color": "#031210", "roughness": 0.04, "assign": "Water"},
                           {"op": "material", "name": "Falls", "color": "#dcebea", "roughness": 0.35, "assign": "Fall*"}]})
    call("nodes", {"tree": "material:Pool", "nodes": {"geo": "ShaderNodeNewGeometry", "flow": {"type": "ShaderNodeMapping", "in": {"Scale": [1, 0.55, 1]}},
        "r1": NOISE(Scale=1.6, Detail=3, Distortion=0.8), "r2": NOISE(Scale=9, Detail=3, Distortion=0.4),
        "b1": {"type": "ShaderNodeBump", "in": {"Strength": 0.35, "Distance": 0.1}}, "b2": {"type": "ShaderNodeBump", "in": {"Strength": 0.25, "Distance": 0.02}},
        "dist": VM("DISTANCE", _1=[1.35, 4.1, -0.2]), "ring": RANGE(0.5, 2.6, 0.62, 0.0), "fn": NOISE(Scale=5, Detail=8, Roughness=0.7, Distortion=1.2), "fadd": MATH("ADD"), "foam": RANGE(0.78, 0.98),
        "col": MIXC(A="#031210", B="#d5e6e2"), "rough": RANGE(0, 1, 0.04, 0.7)},
        "links": ["geo.Position -> flow", "flow -> r1.Vector", "flow -> r2.Vector", "flow -> fn.Vector", "r1.Factor -> b1.Height", "r2.Factor -> b2.Height", "b1 -> b2.Normal", "b2 -> Principled BSDF.Normal",
                  "geo.Position -> dist.0", "dist.Value -> ring.Value", "ring -> fadd.0", "fn.Factor -> fadd.1", "fadd -> foam.Value", "foam -> col.Factor", "col.Result -> Principled BSDF.Base Color", "foam -> rough.Value", "rough -> Principled BSDF.Roughness"]})
    call("nodes", {"tree": "material:Falls", "nodes": {"tc": "ShaderNodeTexCoord", "info": "ShaderNodeObjectInfo", "seed": MATH("MULTIPLY", _1=37.0), "flow": {"type": "ShaderNodeMapping", "in": {"Scale": [14, 0.9, 1]}},
        "warp": NOISE(Scale=2.5, Detail=2), "wadd": {"type": "ShaderNodeVectorMath", "props": {"operation": "MULTIPLY_ADD"}, "in": {"1": [0.05, 0.0, 0.0]}},
        "n": {"type": "ShaderNodeTexNoise", "props": {"noise_dimensions": "4D"}, "in": {"Scale": 1.0, "Detail": 7, "Roughness": 0.62}},
        "sep": "ShaderNodeSeparateXYZ", "c": MATH("SUBTRACT", _1=0.5), "ab": MATH("ABSOLUTE"), "edge": RANGE(0.2, 0.5, 0.03, -0.25), "sum": MATH("ADD"), "strand": RANGE(0.47, 0.6),
        "hole": "ShaderNodeBsdfTransparent", "cut": "ShaderNodeMixShader"},
        "links": ["tc.UV -> warp.Vector", "warp.Color -> wadd.0", "tc.UV -> wadd.2", "wadd -> flow", "flow -> n.Vector", "info.Random -> seed.0", "seed -> n.W", "tc.UV -> sep", "sep.X -> c.0", "c -> ab.0", "ab -> edge.Value",
                  "n.Factor -> sum.0", "edge -> sum.1", "sum -> strand.Value", "strand -> cut.0", "hole -> cut.1", "Principled BSDF -> cut.2", "cut -> Material Output.Surface"]})
    py('''
f=C.scene["fall"]; D.materials["Pool"].node_tree.nodes["dist"].inputs[1].default_value=(f[0],f[1],-.2)   # foam sits where the water lands
for m,ax,expr in (("Pool",1,"frame*0.012"),("Falls",1,"-frame*0.05")):      # flow: scroll the mapping
    f=D.materials[m].node_tree.nodes["flow"].inputs["Location"].driver_add("default_value",ax); f.driver.expression=expr
"ok"''')


def air():
    """Volumetric light: thin haze + sun through a holed gobo = god rays. Mist: dense noisy volume at the foot of the fall."""
    call("build", {"ops": [{"op": "add", "type": "cube", "name": "Haze", "size": [18, 19, 13], "at": [0, 0.5, 5]},
                           {"op": "add", "type": "uv_sphere", "name": "Mist", "radius": 1, "at": [1.4, 4.7, 0.5]},
                           {"op": "apply_transform", "obj": "Mist"},
                           {"op": "add", "type": "grid", "name": "Gobo", "size": [16, 16, 0], "at": [-3.5, 3, 10.4]},
                           {"op": "material", "name": "HazeVol", "assign": "Haze"}, {"op": "material", "name": "MistVol", "assign": "Mist"}, {"op": "material", "name": "GoboHoles", "color": "#000000", "assign": "Gobo"},
                           {"op": "set", "obj": "Mist", "props": {"scale": [2.6, 1.8, 1.5]}}, {"op": "set", "obj": "Gobo", "props": {"visible_camera": False}},
                           {"op": "set", "obj": "Haze", "props": {"display_type": "BOUNDS"}}]})
    call("nodes", {"tree": "material:HazeVol", "clear": True, "nodes": {"v": {"type": "ShaderNodeVolumeScatter", "in": {"Color": "#dfe9dc", "Density": 0.007, "Anisotropy": 0.3}}}, "links": ["v -> Material Output.Volume"]})
    call("nodes", {"tree": "material:MistVol", "clear": True, "nodes": {"tc": "ShaderNodeTexCoord", "len": VM("LENGTH"), "fall": RANGE(0.15, 1.0, 1.0, 0.0), "n": NOISE(Scale=1.8, Detail=5, Roughness=0.6, Distortion=0.5), "nr": RANGE(0.42, 0.7),
        "m": MATH("MULTIPLY"), "d": MATH("MULTIPLY", _1=2.2), "v": {"type": "ShaderNodeVolumeScatter", "in": {"Color": "#eef5f3", "Anisotropy": 0.2}}},
        "links": ["tc.Object -> len.0", "len.Value -> fall.Value", "tc.Object -> n.Vector", "n.Factor -> nr.Value", "fall -> m.0", "nr -> m.1", "m -> d.0", "d -> v.Density", "v -> Material Output.Volume"]})
    call("nodes", {"tree": "material:GoboHoles", "nodes": {"geo": "ShaderNodeNewGeometry", "n": NOISE(Scale=0.8, Detail=1), "hole": RANGE(0.49, 0.53), "t": "ShaderNodeBsdfTransparent", "mix": "ShaderNodeMixShader"},
        "links": ["geo.Position -> n.Vector", "n.Factor -> hole.Value", "hole -> mix.0", "Principled BSDF -> mix.1", "t -> mix.2", "mix -> Material Output.Surface"]})
    py('''
e=C.scene.eevee; e.use_volumetric_shadows=True; e.volumetric_tile_size="4"; e.volumetric_samples=128; e.volumetric_end=30; e.use_volume_custom_range=True
"ok"''')


def planks():
    """Edge wear: chipped silhouette from geometry nodes, pale worn edges from an inside-AO mask, every plank different."""
    call("build", {"ops": [{"op": "material", "name": "OldWood", "color": "#6b4a30", "roughness": 0.8}, {"op": "material", "name": "Rope", "color": "#a88a5a", "roughness": 0.95}]})
    py(PROBE + '''
import random
rnd=random.Random(5); c=D.collections.new("Bridge"); C.scene.collection.children.link(c)
def box(name,size,loc,rot=(0,0,0)):
    bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1); bmesh.ops.scale(bm,vec=size,verts=bm.verts); me=D.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(D.materials["OldWood"]); o=D.objects.new(name,me); o.location=loc; o.rotation_euler=rot; c.objects.link(o); return o
Y=-2.6; n=31; W=9.8
gz={s: max(ground(s*W/2,Y,.0),ground(s*W/2,Y-.6),ground(s*W/2,Y+.6)) for s in (-1,1)}              # bank height under each end
sag=lambda x: .5+(gz[1 if x>0 else -1]+.03-.5)*(abs(x)/(W/2))**2                                  # deck ends lie on the bank
for i in range(n):
    x=-W/2+W*i/(n-1); box(f"Plank{i:02}",(.285*rnd.uniform(.9,1.02),1.25*rnd.uniform(.93,1.06),.07),(x,Y+rnd.uniform(-.04,.04),sag(x)+rnd.uniform(-.012,.012)),(rnd.uniform(-.02,.02),-math.atan((sag(x+.01)-sag(x-.01))/.02)+rnd.uniform(-.03,.03),rnd.uniform(-.035,.035)))
for s in (-1,1):                                                                                  # two beams carry the planks and cross every post
    for i in range(14):
        a,b=-W/2-.3+(W+.6)*i/14,-W/2-.3+(W+.6)*(i+1)/14; za,zb=sag(a)-.085,sag(b)-.085
        box(f"Beam{'F' if s<0 else 'B'}{i:02}",(math.hypot(b-a,zb-za)+.06,.12,.14),((a+b)/2,Y+s*.56,(za+zb)/2),(0,-math.atan2(zb-za,b-a),0))
for e in (-1,1):                                                                                  # sills: the bank slopes, so fill down to it
    for s in (-1,1):
        x=e*(W/2+.1); top=sag(x)-.08; lo=ground(x,Y+s*.56,.15)-.3; box(f"Sill{'L' if e<0 else 'R'}{'F' if s<0 else 'B'}",(.3,.34,top-lo),(x,Y+s*.56,(top+lo)/2))
xs=[-4.5,-3,-1.5,0,1.5,3,4.5]
for k,x in enumerate(xs):
    for s in (-1,1): 
        lo=sag(x)-.22; gr=ground(x,Y+s*.6)
        if abs(x)>4: lo=min(lo,gr-.35)                                                            # end posts are driven into the bank
        hi=sag(x)+.82; box(f"Post{k}{'F' if s<0 else 'B'}",(.12,.12,hi-lo),(x,Y+s*.6,(lo+hi)/2),(rnd.uniform(-.02,.02),rnd.uniform(-.02,.02),rnd.uniform(0,1)))
def rope(name,path,r,strands=3,twist=26):
    cu=D.curves.new(name,"CURVE"); cu.dimensions="3D"; cu.bevel_depth=r*.62; cu.bevel_resolution=2; L=0; P=[Vector(p) for p in path]
    for k in range(strands):
        s=cu.splines.new("POLY"); s.points.add(len(P)-1); L=0
        for i,p in enumerate(P):
            if i: L+=(P[i]-P[i-1]).length
            t=(P[min(i+1,len(P)-1)]-P[max(i-1,0)]).normalized(); a=t.cross(Vector((0,1,0))).normalized(); b=t.cross(a); g=twist*L+2*math.pi*k/strands
            s.points[i].co=(*(p+(a*math.cos(g)+b*math.sin(g))*r*.55),1)
    cu.materials.append(D.materials["Rope"]); o=D.objects.new(name,cu); c.objects.link(o)
for s,tag in ((-1,"F"),(1,"B")):
    for h,hn in ((.72,"Top"),(.4,"Low")):
        pts=[]
        for a,b in zip(xs,xs[1:]):
            for j in range(48): t=j/48; x=a+(b-a)*t; pts.append((x,Y+s*.6-s*.0,(sag(a)*(1-t)+sag(b)*t)+h-.42*t*(1-t)))
        rope(f"Rope{hn}{tag}",pts,.034)
        for k,x in enumerate(xs): rope(f"Knot{hn}{tag}{k}",[(x+.085*math.cos(q*.35),Y+s*.6+.085*math.sin(q*.35),sag(x)+h-.05+.0018*q) for q in range(56)],.018,2,40)
"ok"''')
    call("nodes", {"tree": "group:Chipped", "interface": [{"name": "Geometry", "type": "geometry"}, {"name": "Geometry", "type": "geometry", "out": True}, {"name": "Chip", "type": "float", "default": 0.035}], "nodes": {
        "tri": {"type": "GeometryNodeSubdivideMesh", "in": {"Level": 5}}, "pos": "GeometryNodeInputPosition", "self": "GeometryNodeSelfObject", "oi": "GeometryNodeObjectInfo", "seed": VM("ADD"),
        "str": VM("MULTIPLY", _1=[9, 2.2, 9]), "n": NOISE(Scale=1.0, Detail=4, Roughness=0.65), "bite": RANGE(0.5, 0.8), "amt": MATH("MULTIPLY"), "nor": "GeometryNodeInputNormal", "neg": MATH("MULTIPLY", _1=-1.0),
        "off": VM("SCALE"), "set": "GeometryNodeSetPosition"},
        "links": ["Group Input.Geometry -> tri.Mesh", "self -> oi.Object", "pos -> seed.0", "oi.Location -> seed.1", "seed -> str.0", "str -> n.Vector", "n.Factor -> bite.Value", "bite -> amt.0", "Group Input.Chip -> amt.1", "amt -> neg.0",
                  "nor -> off.0", "neg -> off.Scale", "tri -> set.Geometry", "off -> set.Offset", "set -> Group Output.Geometry"]})
    call("build", {"ops": [{"op": "mod", "obj": ["Plank*", "Post*", "Beam*", "Sill*"], "type": "NODES", "group": "Chipped"}]})
    call("nodes", {"tree": "material:OldWood", "nodes": {"tc": "ShaderNodeTexCoord", "info": "ShaderNodeObjectInfo", "seed": VM("ADD"), "map": {"type": "ShaderNodeMapping", "in": {"Scale": [9, 0.8, 9]}},
        "grain": NOISE(Scale=2.2, Detail=9, Roughness=0.65, Distortion=0.6), "wood": {"type": "ShaderNodeValToRGB", "ramp": [[0.3, "#2c1c11"], [0.5, "#6a4a31"], [0.72, "#9a7a58"]]},
        "val": RANGE(0, 1, 0.65, 1.25), "tone": {"type": "ShaderNodeHueSaturation"},
        "ao": {"type": "ShaderNodeAmbientOcclusion", "props": {"inside": True, "samples": 16, "only_local": True}, "in": {"Distance": 0.035}}, "brk": MATH("MULTIPLY_ADD", _1=0.6, _2=-0.3), "sub": MATH("ADD"), "edge": RANGE(0.35, 0.75, 1.0, 0.0),
        "worn": MIXC(B="#c2a680"), "bump": {"type": "ShaderNodeBump", "in": {"Strength": 0.6, "Distance": 0.02}}},
        "links": ["tc.Object -> seed.0", "info.Location -> seed.1", "seed -> map", "map -> grain.Vector", "grain.Factor -> wood.Factor", "wood.Color -> tone.Color", "info.Random -> val.Value", "val -> tone.Value",
                  "grain.Factor -> brk.0", "ao.AO -> sub.0", "brk -> sub.1", "sub -> edge.Value", "edge -> worn.Factor", "tone.Color -> worn.A", "worn.Result -> Principled BSDF.Base Color", "grain.Factor -> bump.Height", "bump -> Principled BSDF.Normal"]})


def verify():
    """Contact check on the FINAL geometry: what must touch touches, what must not cut through doesn't."""
    py(PROBE + '''
from mathutils.bvhtree import BVHTree
dg=C.evaluated_depsgraph_get(); T={}
def tree(n, keep=None):
    if (n,keep is None) in T: return T[n,True]
    e=D.objects[n].evaluated_get(dg); me=e.to_mesh(); M=e.matrix_world; v=[M@q.co for q in me.vertices]
    f=[tuple(p.vertices) for p in me.polygons if keep is None or keep(M@p.center)]; b=BVHTree.FromPolygons(v,f); e.to_mesh_clear()
    if keep is None: T[n,True]=b
    return b
def touch(a,b): return bool(tree(a).overlap(tree(b)))
bad=[]; names=[o.name for o in D.collections["Bridge"].objects]; g=lambda p:[n for n in names if n.startswith(p)]
for n in g("Plank"):
    if not any(touch(n,b) for b in g("BeamF")) or not any(touch(n,b) for b in g("BeamB")): bad.append(n+" rests on no beam")
for n in g("Post"):
    if not any(touch(n,b) for b in g("Beam")): bad.append(n+" misses the beam")
    k=n[4:-1]; t=n[-1]
    for h in ("Top","Low"):
        if not touch(f"Knot{h}{t}{k}",f"Rope{h}{t}"): bad.append(f"Knot{h}{t}{k} does not hold the rope")
        if not touch(f"Knot{h}{t}{k}",n): bad.append(f"Knot{h}{t}{k} floats around the post")
    if k in "06" and not touch(n,"Bank"): bad.append(n+" not in the ground")
for n,q in (("BeamF00","SillLF"),("BeamB00","SillLB"),("BeamF13","SillRF"),("BeamB13","SillRB")):
    if not touch(n,q): bad.append(n+" misses its sill")
    if not touch(q,"Bank"): bad.append(q+" not in the ground")
for n in ("TreeL","TreeR"):
    o=D.objects[n]; p=o.matrix_world@o.data.splines[0].points[0].co.xyz
    if p.z>ground(p.x,p.y,.3)-.1: bad.append(n+" floats")
rim=C.scene["fall"][2]
for n in ("Fall1","Fall2","Fall3"):
    drop=tree(n,lambda c:c.z<rim-.3)
    for r in ("Cliff","Bank"):
        h=drop.overlap(tree(r))
        if h: bad.append(f"{n} cuts through {r} ({len(h)} face pairs)")
    vs=[v.co for v in D.objects[n].data.vertices]
    if min(v.z for v in vs)>-.3: bad.append(n+" stops above the water")
    foot=[v for v in vs if v.z<-.5]
    if any((z:=ground(v.x,v.y)) is not None and z>-.2 for v in foot): bad.append(n+" lands on the bank, not in the pool")
    back=[v for v in vs if v.y>C.scene["fall"][1]+3.3]
    if any((h:=probe("Cliff",(v.x,v.y,20),(0,0,-1))) and h.z>v.z for v in back): bad.append(n+" source buried in rock")
bad or "all contacts ok"''')


def shot():
    """Light balance: a soft fill that skips the haze (volume_factor 0), then exposure. Renders to demo/environment.png."""
    call("build", {"ops": [{"op": "add", "type": "light", "name": "Fill", "light": "AREA", "energy": 900, "light_size": 9, "color": "#cfe6e4", "at": [2, -11, 8], "look_at": [0, 3, 1.5]}]})
    out = pathlib.Path(__file__).resolve().parent / "environment.png"
    py(f'''
import blender_mcp.overlay as ov
ov.S["capture"] = None
D.objects["Fill"].data.volume_factor = 0
s = C.scene; s.view_settings.exposure = 0.9; s.frame_end = 120
for a in C.screen.areas if C.screen else []:
    if a.type == "VIEW_3D": a.spaces[0].region_3d.view_perspective = "CAMERA"; a.spaces[0].shading.type = "RENDERED"
s.render.filepath = {str(out)!r}; bpy.ops.render.render(write_still=True)
"rendered"''')


STAGES = {k: globals()[k] for k in ("rock", "moss", "water", "plants", "tree", "air", "planks", "verify", "shot") if k in globals()}
if __name__ == "__main__":
    for s in sys.argv[1:] or STAGES:
        print("==", s); STAGES[s]()
