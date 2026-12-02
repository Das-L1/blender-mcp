#!/usr/bin/env python3
"""Character test: box-modelled stylised creature (mirror workflow) -> demo/character.png"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
def call(name, args, show=True):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]
    t = r["content"][0]["text"]
    if show or r.get("isError"): print(name, "→", t[-900:])
    return r
STAGE = sys.argv[1] if len(sys.argv) > 1 else "all"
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
    {"op": "material", "name": "Fur", "color": "#e8955a", "roughness": 0.7, "assign": "Body"},
]})
# ---- HEAD: separate rounded box (big head = cute), same mirror workflow
call("build", {"ops": [
    {"op": "add", "type": "cube", "name": "Head", "size": [0.42, 0.36, 0.34], "at": [0, -0.01, 0.78]},
    {"op": "mod", "obj": "Head", "type": "MIRROR", "axis": "X"},
    {"op": "mesh", "obj": "Head", "steps": [
        {"cut": {"axis": "x", "at": [0.5, 0.75]}}, {"cut": {"axis": "y", "at": [0.33, 0.66]}}, {"cut": {"axis": "z", "at": [0.33, 0.66]}},
        {"half": "+x"},
        # ears: outer-middle top face, two tapering segments, tips leaning out
        {"select": "nz>0.9 and x>0.1 and abs(y)<0.06"},
        {"extrude": 0.09}, {"scale": [0.75, 0.45, 1]}, {"move": [0.02, 0, 0]},
        {"extrude": 0.08}, {"scale": [0.25, 0.3, 1]}, {"move": [0.025, 0, 0]},
        # muzzle: front lower centre face pushed out
        {"select": "ny<-0.9 and x<0.08 and z<-0.05"}, {"extrude": 0.06}, {"scale": [0.85, 1, 0.8]},
        # eye sockets: front outer middle face, inset + push in
        {"select": "ny<-0.9 and x>0.08 and abs(z)<0.05"}, {"inset": 0.012}, {"extrude": -0.015},
        {"select": "none"}]},
    {"op": "mod", "obj": "Head", "type": "CAST", "factor": 0.55, "index": 1},
    {"op": "mod", "obj": "Head", "type": "SUBSURF", "levels": 2},
    {"op": "shade", "obj": "Head"},
    {"op": "material", "name": "Fur", "assign": "Head"},
    {"op": "material", "name": "FurLight", "color": "#f6e3cf", "roughness": 0.75, "assign": "Head", "faces": "y<-0.185 and z<0.0"},
    # eyes + nose: one eye modelled, linked mirror copy
    {"op": "add", "type": "uv_sphere", "name": "Eye", "radius": 0.038, "segments": 24, "rings": 12, "at": [0.125, -0.165, 0.785], "smooth": True,
     "material": "EyeBlack"},
    {"op": "material", "name": "EyeBlack", "color": "#111014", "roughness": 0.08, "coat": 1.0, "assign": "Eye"},
    {"op": "place", "obj": "Eye", "on": "Head", "from": "front", "offset": -0.012},   # sit on the smoothed face, slightly sunk
    {"op": "dup", "obj": "Eye", "mirror": "x"},
    {"op": "add", "type": "uv_sphere", "name": "Nose", "radius": 0.022, "segments": 16, "rings": 8, "at": [0, -0.232, 0.695], "scale": [1.3, 1, 0.9], "smooth": True},
    {"op": "material", "name": "EyeBlack", "assign": "Nose"},
    {"op": "place", "obj": "Nose", "on": "Head", "from": "front", "offset": -0.006},
    # tail: bezier curve + bevel, root sunk into the body
    {"op": "add", "type": "curve", "name": "Tail", "points": [[0, 0.08, 0.3], [0, 0.24, 0.3], [0, 0.34, 0.45], [0, 0.32, 0.62]], "bevel": 0.045},
    {"op": "material", "name": "Fur", "assign": "Tail"},
    {"op": "ground", "obj": ["Body", "Head", "Eye*", "Nose", "Tail"]},   # CAST/SUBSURF lifted the soles: put feet on z=0
]})
call("check", {"obj": ["Body", "Head"]})
call("look", {"views": ["front", "right", "persp"], "size": 380, "save": "/tmp/blender-mcp/char_body.jpg"})

# ---- render
call("python", {"code": """sc=C.scene
for n,(e,loc,sz,col) in {'Key':(90,(1.2,-1.6,1.9),1.5,(1,0.96,0.9)),'Rim':(60,(-1.3,1.2,1.4),1.2,(0.75,0.85,1))}.items():
    l=D.lights.new(n,'AREA'); l.energy=e; l.size=sz; l.color=col; o=D.objects.new(n,l); sc.collection.objects.link(o); o.location=loc
    o.rotation_euler=(Vector((0,0,0.5))-o.location).to_track_quat('-Z','Y').to_euler()
cam=D.objects.new('Cam',D.cameras.new('Cam')); cam.data.lens=60; sc.collection.objects.link(cam); cam.location=(1.15,-2.35,1.0)
cam.rotation_euler=(Vector((0,0,0.5))-cam.location).to_track_quat('-Z','Y').to_euler(); sc.camera=cam
import bmesh
fl=D.objects.new('Floor',D.meshes.new('Floor')); sc.collection.objects.link(fl)
bm=bmesh.new(); bmesh.ops.create_grid(bm,x_segments=1,y_segments=1,size=30); bm.to_mesh(fl.data)
m=D.materials.new('FloorMat'); m.diffuse_color=(0.55,0.6,0.65,1); m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(0.33,0.38,0.45,1); fl.data.materials.append(m)
w=sc.world or D.worlds.new('W'); sc.world=w; w.node_tree.nodes['Background'].inputs[0].default_value=(0.2,0.22,0.26,1)
sc.render.engine='BLENDER_EEVEE'; sc.eevee.taa_render_samples=48; sc.view_settings.look='AgX - Punchy'
sc.render.resolution_x=1000; sc.render.resolution_y=1000; sc.render.filepath='%s'
bpy.ops.render.render(write_still=True); 'ok'""" % str(pathlib.Path(__file__).resolve().parent / "character.png")}, show=False)
