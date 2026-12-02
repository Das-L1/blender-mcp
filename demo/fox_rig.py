#!/usr/bin/env python3
"""Rigging + animation test: rig the fox from demo/character.py and give it a looping walk cycle.
Run after character.py:  ./character.py && ./fox_rig.py rig walk across render
Joint positions were measured on the evaluated mesh (python: slice the final verts), not guessed from the cage."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc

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
        # tail: curve → mesh so it can bend with the tail chain
        {"op": "convert", "obj": "Tail", "to": "MESH"},
        # converted curves come out as an open tube with a doubled seam: weld + cap (an open tip shows once it moves)
        {"op": "mesh", "obj": "Tail", "steps": [{"select": "all"}, {"merge": 0.0001}, {"select": "boundary", "mode": "edges"}, {"fill": True}, {"select": "none"}]},
        {"op": "skin", "obj": "Tail", "to": "Rig"},
        # hard parts ride rigidly on the head bone
        {"op": "skin", "obj": ["Head", "Eye*", "Nose"], "to": "Rig", "bone": "Head"},
    ]})
    call("look", {"obj": "Rig", "views": ["front", "right"], "bones": True, "size": 420, "save": "/tmp/blender-mcp/fox_bones.jpg"})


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
c = D.objects['Cam']; c.location = (2.3, -1.5, 0.8); c.data.lens = 32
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

STAGES = {"rig": rig, "walk": walk, "across": across, "render": render}
for s in (sys.argv[1:] or ["rig", "walk", "across"]):
    STAGES[s]()
