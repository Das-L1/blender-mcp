"""Shared helpers for the demo scripts (not runnable on its own): call, py, node shorthands, worn-surface and wood materials."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
HERE = pathlib.Path(__file__).resolve().parent

def call(name, args, show=False):
    r = rpc("tools/call", {"name": name, "arguments": args})
    if "error" in r: sys.exit(f"{name}: {r['error']}")
    r = r["result"]
    if show or r.get("isError"): print(name, "→", r["content"][0]["text"][-900:])
    if r.get("isError"): sys.exit(1)
    return r

def py(code, show=False): return call("python", {"code": code}, show)

MATH = lambda op, **i: {"type": "ShaderNodeMath", "props": {"operation": op}, "in": {k[1:]: v for k, v in i.items()}}
VM = lambda op, **i: {"type": "ShaderNodeVectorMath", "props": {"operation": op}, "in": {k[1:]: v for k, v in i.items()}}
NOISE = lambda **i: {"type": "ShaderNodeTexNoise", "in": {k.replace("_", " "): v for k, v in i.items()}}
MIXC = lambda **i: {"type": "ShaderNodeMix", "props": {"data_type": "RGBA"}, "in": i}
RANGE = lambda a, b, c=0.0, d=1.0: {"type": "ShaderNodeMapRange", "in": {"From Min": a, "From Max": b, "To Min": c, "To Max": d}}
RAMP = lambda *s: {"type": "ShaderNodeValToRGB", "ramp": [list(x) for x in s]}
BUMP = lambda s, d: {"type": "ShaderNodeBump", "in": {"Strength": s, "Distance": d}}
AO = lambda d, inside: {"type": "ShaderNodeAmbientOcclusion", "props": {"inside": inside, "samples": 16, "only_local": inside}, "in": {"Distance": d}}

def wood(name, scale, dark, mid, light, rough=0.45):
    """Planks: grain stretched along object X, every object shifted and toned differently."""
    call("build", {"ops": [{"op": "material", "name": name, "color": mid, "roughness": rough}]})
    call("nodes", {"tree": f"material:{name}", "nodes": {"tc": "ShaderNodeTexCoord", "info": "ShaderNodeObjectInfo", "seed": VM("ADD"), "map": {"type": "ShaderNodeMapping", "in": {"Scale": [scale * .08, scale, scale]}},
        "grain": NOISE(Scale=1.0, Detail=10, Roughness=0.62, Distortion=1.1), "fine": NOISE(Scale=7, Detail=6, Roughness=0.7), "col": RAMP([.3, dark], [.5, mid], [.72, light]),
        "val": RANGE(0, 1, .7, 1.2), "tone": "ShaderNodeHueSaturation", "r": RANGE(.3, .7, rough + .15, rough - .1), "b": BUMP(.35, .02), "b2": BUMP(.15, .005)},
        "links": ["tc.Object -> seed.0", "info.Location -> seed.1", "seed -> map", "map -> grain.Vector", "map -> fine.Vector", "grain.Factor -> col.Factor", "col.Color -> tone.Color", "info.Random -> val.Value", "val -> tone.Value",
                  "tone.Color -> Principled BSDF.Base Color", "grain.Factor -> r.Value", "r -> Principled BSDF.Roughness", "grain.Factor -> b.Height", "fine.Factor -> b2.Height", "b -> b2.Normal", "b2 -> Principled BSDF.Normal"]})

LATHE = '''
def lathe(name, prof, at, mat, steps=96, sub=2):
    """Half profile [(r,z)..] -> SCREW -> SUBSURF. Points at r=0 close the shape."""
    me = D.meshes.new(name); me.from_pydata([(r,0,z) for r,z in prof], [(i,i+1) for i in range(len(prof)-1)], [])
    o = D.objects.new(name, me); o.location = at; C.scene.collection.objects.link(o); me.materials.append(D.materials[mat])
    m = o.modifiers.new("Screw","SCREW"); m.steps = m.render_steps = steps//2; m.use_merge_vertices = True; m.merge_threshold = 1e-4; m.use_normal_calculate = True; m.use_smooth_shade = True
    if sub: s = o.modifiers.new("Subdivision","SUBSURF"); s.levels = s.render_levels = sub
    return o
'''

def render(name, w, h, exposure=0.0, look="AgX - Punchy", samples=96):
    py(f'''
import blender_mcp.overlay as ov
ov.S["capture"] = None
s = C.scene; s.render.engine = "BLENDER_EEVEE"; s.eevee.taa_render_samples = {samples}; s.eevee.use_raytracing = True
s.view_settings.look = {look!r}; s.view_settings.exposure = {exposure}
s.render.resolution_x, s.render.resolution_y = {w}, {h}; s.render.image_settings.file_format = {"'JPEG'" if name.endswith("jpg") else "'PNG'"}; s.render.image_settings.quality = 92
s.render.filepath = {str(HERE / name)!r}; bpy.ops.render.render(write_still=True)
"rendered {name}"''', True)

def world(color, strength):
    py(f'''
w = C.scene.world or D.worlds.new("World"); C.scene.world = w; w.use_nodes = True
b = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground"); b.inputs[0].default_value = {color}; b.inputs[1].default_value = {strength}
o = next((n for n in w.node_tree.nodes if n.type == "OUTPUT_WORLD"), None) or w.node_tree.nodes.new("ShaderNodeOutputWorld")
if not o.inputs[0].links: w.node_tree.links.new(b.outputs[0], o.inputs[0])
"ok"''')
