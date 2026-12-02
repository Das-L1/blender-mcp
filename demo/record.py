#!/usr/bin/env python3
"""Record the AI building a mug in a running GUI Blender (overlay capture) -> demo/mug_build.mp4"""
import sys, os, json, shutil, subprocess, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from mcpc import rpc
CAP = sys.argv[1] if len(sys.argv) > 1 else "/tmp/blender-mcp/cap"
OUT = pathlib.Path(__file__).resolve().parent / "mug_build.mp4"
shutil.rmtree(CAP, ignore_errors=True)

def call(name, args):
    r = rpc("tools/call", {"name": name, "arguments": args})["result"]
    print(r["content"][0]["text"][-300:])

call("python", {"code": f"""import blender_mcp.overlay as ov
from mathutils import Euler
ov.S['capture'] = {CAP!r}
for o in list(D.objects):
    if o.type == 'MESH' or o.type == 'CURVE': bpy.data.objects.remove(o)
for w in C.window_manager.windows:
    for a in w.screen.areas:
        if a.type == 'VIEW_3D':
            r = a.spaces[0].region_3d; r.view_distance = 3.2; r.view_location = (0.1, 0, 0.45)
            r.view_rotation = Euler((1.15, 0, 0.6)).to_quaternion()
'ok'"""})
call("build", {"ops": [
    {"op": "add", "type": "cylinder", "name": "Mug", "radius": 0.4, "depth": 1, "segments": 24, "at": [0, 0, 0.5]},
    {"op": "mesh", "obj": "Mug", "steps": [{"select": "nz>0.9"}, {"inset": 0.05}, {"extrude": -0.85}, {"inset": 0.15},
                                          {"cut": {"axis": "z", "at": [0.06, 0.94]}}]},
    {"op": "mod", "obj": "Mug", "type": "BEVEL", "width": 0.015, "segments": 2},
    {"op": "mod", "obj": "Mug", "type": "SUBSURF", "levels": 2},
    {"op": "shade", "obj": "Mug", "angle": 60},
    {"op": "add", "type": "curve", "name": "Handle", "points": [[0.38, 0, 0.8], [0.65, 0, 0.75], [0.68, 0, 0.35], [0.38, 0, 0.25]], "bevel": 0.05},
    {"op": "material", "name": "Ceramic", "color": "#d9774a", "roughness": 0.3, "assign": ["Mug", "Handle"]}]})
call("python", {"code": "import blender_mcp.overlay as ov\nov.S['capture'] = None\nov.S['cap_n'] = 0\n'ok'"})
n = len(os.listdir(CAP))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "22", "-pattern_type", "glob", "-i", f"{CAP}/f*.png",
                "-vf", "crop=iw:ih*0.5:0:ih*0.27,scale=-2:600,tpad=stop_mode=clone:stop_duration=1.5",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(OUT)], check=True)
print(f"{n} frames -> {OUT}")
