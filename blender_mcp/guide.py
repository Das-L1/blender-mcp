"""Server instructions (the modelling mindset) and tool schemas. Shared by every MCP client."""

INSTRUCTIONS = """Blender MCP: you are modelling inside a live Blender session. Model the way a skilled Blender artist does, not like a vertex-list generator.

MINDSET
- Never type out vertex coordinate lists to make a shape. Start from a primitive, then shape it with modifiers and a few edit steps. A good model is typically 5-30 operations, not 500 numbers.
- Non-destructive first: MIRROR (symmetry, clip on) > edit cage > BEVEL (crisp hard edges, segments 2-3) > SUBSURF (smooth organic forms) > SOLIDIFY/ARRAY/CURVE/SCREW/BOOLEAN for structure. Keep the stack editable; apply only when necessary.
- Symmetric object: mesh {"half":"+x"} then mod MIRROR axis X. Model one side only.
- Repetition = ARRAY (offset / along a curve / around an empty) or linked duplicates (build dup with at:[[..],[..]]) or collection instances. Never copy-paste geometry.
- Lathe shapes (vase, bottle, wheel): mesh profile (a few points) + spin, or SCREW modifier.
- Pipes/cables/rails: a curve with bevel depth. Panels/shells: plane + SOLIDIFY.
- Crisp-but-smooth (product/hard-surface): low-poly cage + BEVEL before SUBSURF, or support loops (mesh cut) / crease.
- Organic: subdivided cage + proportional moves (falloff) + relax. Never sculpt by numbers.
- Attachments (eyes, buttons, screws, handles) go ON the final surface: `build place` raycasts onto the evaluated mesh. Never eyeball contact from cage coordinates.\n- Size things in real units (metres). Apply scale before BEVEL/SOLIDIFY (build apply_transform). Smooth-shade curved surfaces (build shade angle 30).
- Set materials with a colour early: it makes renders readable.
- Rigging: `build armature` from joint points measured on the FINAL mesh (chains, *.L auto-mirrored, ik), `skin` organic meshes (auto weights) and parent hard parts rigidly to bones. Animate cycles with `anim` waves (a walk is ~10 sine channels) and IK feet on keyed paths; check with `look frames:[…]`.

LOOP: change → look → fix. Call `look` after every meaningful step (it returns the image to you) and `check` before calling something done. Be honest about what the render shows; compare against the target, fix proportions first, details last.

PACING: work in stages, not in one shot.
- Plan the whole model first, then build it stage by stage: main shape → secondary parts → details → materials → light. One stage = one `build` batch of roughly 3-15 related ops, then `look`, then fix, then the next stage.
- Don't send the whole model as one huge batch or `python` script. A wrong proportion in step 2 ruins everything placed on it later, and you only see it at the end. A batch that fails halfway leaves the earlier ops applied: read what went through and continue from there, don't resend everything.
- Don't go one op per call either. Ops that belong together and need no look in between go in one batch.
- Go smaller when the result is hard to predict (organic shapes, booleans, placement, posing). Go bigger when it is already proven: repeating a checked part, renaming, materials, export.
- `python` scripts are for routine work and things the tools lack, not for modelling a whole object blind.
- When the model is finished: `build cleanup` with sensible groups, so the file is pleasant to open.
- Before a risky stage (apply, join, boolean, decimate): `session` save with copy:true.

CONVENTIONS: Z is up, front view looks along +Y (object faces -Y). Angles are DEGREES everywhere. Colours accept "#rrggbb". Object names are exact; errors list close matches. "$" = the last object created in a build call.
Use `api` to look up exact names of modifier props, nodes and operators for THIS Blender version instead of guessing. `python` is the escape hatch for anything else (bpy, bmesh, D, C, Vector preloaded; last expression is returned).
"""

TOOLS = [
    {
        "name": "scene",
        "description": "Compact outline of the file: collections, objects (type, transform, dimensions, poly counts, modifier stack, materials), selection, bounds. Start here.",
        "inputSchema": {"type": "object", "properties": {
            "filter": {"type": "string", "description": "glob on object names, e.g. 'Chair*'"},
            "limit": {"type": "integer"}, "tris": {"type": "boolean", "description": "evaluate final tri counts (default true)"}}},
    },
    {
        "name": "inspect",
        "description": "Details of one object: transform, world bounds, mesh stats (tris/ngons/smooth), every modifier with its non-default settings, geometry-node inputs, materials, uv/vgroups/shapekeys. verts:true dumps coordinates of small meshes.",
        "inputSchema": {"type": "object", "properties": {"obj": {"type": "string"}, "verts": {"type": "boolean"}}, "required": ["obj"]},
    },
    {
        "name": "build",
        "description": """Run a batch of object-level ops in one call (one undo step). Stops at the first error and reports what was applied. Each op is {"op": ..., ...}:
add: type cube|uv_sphere|ico_sphere|cylinder|cone|circle|plane|grid|torus|monkey|empty_mesh|curve|text|empty|light|camera, name, size (dimensions, number or [x,y,z]; scales the MESH so object scale stays 1), radius, radius2 (cone/cylinder top radius: truncated cone), depth, segments, rings, at, rot, scale, parent, collection, material, smooth, replace. curve: points [[x,y,z]..], spline bezier|poly|nurbs, cyclic, bevel, bevel_res. text: body, extrude. light: light POINT|SUN|AREA|SPOT, energy, color. camera: lens, look_at.
mod: obj, type (MIRROR SUBSURF BEVEL ARRAY SOLIDIFY BOOLEAN CURVE SCREW SIMPLE_DEFORM SHRINKWRAP DISPLACE WELD NODES … any), name; adds, or updates if it exists. Shorthands: MIRROR axis "X"/"XY", clip, about; SUBSURF levels (refused past ~2M faces unless force:true); ARRAY count, offset [rel], gap [abs], along CURVE_OBJ, around [pivot] (radial), merge; BOOLEAN with OBJ|COLLECTION, operation difference|union|intersect (cutter auto-hidden); CURVE curve; SIMPLE_DEFORM method twist|bend|taper|stretch, angle, axis; NODES group, inputs {name: value}. Any other key = modifier property (e.g. width, segments, thickness, count). SOLIDIFY defaults to use_even_offset false (true spikes on zig-zag tips/folded rims). index = stack position.
unmod: obj, name. apply: obj, mod (name|'all').
set: obj or id ('materials:Red'|'world'|'scene'), props {path: value} e.g. {"location":[0,0,1], "rot":[0,0,45], "data.bevel_depth":0.02, "modifiers[\\"Bevel\\"].width":0.01}.
place: obj (list ok), on TARGET, from front|back|left|right|top|bottom|[vector], offset (+ out / − sink in), anchor origin|base (base = the part's extreme point toward the surface touches it, e.g. ears/horns/feet whose origin is mid-object), align (tilts the object's Z onto the surface normal, keeping its yaw: point it the right way first) — snaps attachments onto the target's FINAL surface (after SUBSURF/CAST/etc.). Use it for eyes, noses, buttons, screws, handles.\nground: obj (list/glob = one group), z (default 0) — drops the group so its lowest FINAL point touches the floor.\napply_transform: obj, scale, rotation, location. origin: obj, to center|bottom|median|world|[x,y,z].
armature: name, bones [{name, head [x,y,z], tail, parent, connect, deform, roll} | {name or names[], chain [[p0],[p1],…], parent}] in WORLD coords; symmetric (default true) mirrors every *.L bone to *.R. Calling again with the same name adds bones.
skin: obj (list/glob), to RIG — auto (heat) weights + Armature modifier placed before SUBSURF/BEVEL; reports unweighted verts. With bone NAME: rigid parent to that bone (eyes, props, curves, hard parts).
pose: obj RIG, bones {Bone: {rot [deg x,y,z] (bone-local), wrot [deg] (about WORLD axes — use for rolled arm bones), loc, wloc (world-axis offset), scale}}, reset, mirror (*.L → *.R), key FRAME.
anim: obj RIG|any object, length (frames per loop, 24), start 1, fps, waves [{bone ('.' = object), rot|wrot|loc|wloc|scale [amp x,y,z], phase 0..1, harmonic n, offset}] = summed sine motion → smooth looping keys; mirror true adds the *.R twin of each *.L wave half a cycle later (antiphase false = same phase); keys {frame: {bone: {rot,loc,scale}}} explicit keys; cycle (default true with waves), interpolation BEZIER|LINEAR|CONSTANT, clear (default true).
uv: obj (name|list|glob; a list is packed into ONE shared layout), method smart (default, no seams needed; angle 66) | angle | conformal | min_stretch (these follow seams: pass seam_angle 40 to mark hard edges, or mesh {seam:true}) | cube (size) | cylinder | sphere | lightmap | none (only repack), margin 0.01, pack true, tight true (denser packing for irregular islands, can take seconds to minutes on big meshes), rotate, layer NAME. Reports islands, texture use, overlap. Unwrap the final cage: later mesh edits break the layout.
bake: obj = target (needs UVs without overlap), from HIGH (name|list|glob; omit = bake the object's own material), maps [normal ao color roughness metallic alpha emission combined], size 1024, dir FOLDER (PNG files; default packed in the .blend), apply true (puts a material with the textures on the target), extrusion (metres the rays start outside the target; default 3% of its size) and depth (how far below its surface they search; default 15%), samples, margin px, directx (flip green), isolate (default true = other objects don't cast AO), name. Cycles, blocks Blender while running: try 512 first.
cleanup: final polish that never changes the look: lays out every node tree left → right (trees with frames are left alone), groups {COLLECTION: [names or globs]} sorts objects into coloured collections, stage (default true) puts lights + cameras into "Stage", nodes false to skip the trees, purge true deletes unused data-blocks (ask the user first). Run it last.
dup: obj (name, list or glob), linked (default true), at [x,y,z] or list of positions, rot, mirror 'x' (mirrors location, scale AND rotation), name.
parent: obj (name|list), to. join: obj list, into. delete: obj (name|list|glob — careful: 'Hood*' also matches 'Hoodie').
material: name, color, metallic, roughness, emission, emission_strength, alpha, transmission, coat, inputs {Principled input: value}, assign obj|list, faces 'select expr' (assign to matching faces only).
shade: obj, smooth (default true), angle (deg, sharp edges above it). convert: obj, to MESH|CURVE. collection: name, obj, parent. instance: collection, at (list ok), into COLLECTION. select: obj, active. mode: obj, mode OBJECT|EDIT. mesh: obj, steps [...] (same as the mesh tool).
Object refs accept exact names, '$' (last created), '@selected', globs 'Leg*'.""",
        "inputSchema": {"type": "object", "properties": {"ops": {"type": "array", "items": {"type": "object"}}}, "required": ["ops"]},
    },
    {
        "name": "mesh",
        "description": """Edit a mesh's cage with semantic selection, never vertex indices. steps run in order; selection carries over between steps and calls (it is stored in the mesh). One verb per step:
select: python expression over element centres/normals, or all|none|invert|boundary|nonmanifold|linked. mode faces|edges|verts (default faces), add/sub true to extend/subtract, space local|world. Vars: x y z, nx ny nz (normal), fx fy fz (0..1 position within mesh bounds), xmin..zmax, i; faces: area sides mat smooth; edges: len dx dy dz (|direction|) angle (face angle deg) boundary manifold seam sharp; verts: valence boundary. Helpers near(a,b,tol) between(a,lo,hi) abs min max. `sel` = currently selected → intersect with "sel and z<0".
  e.g. {"select":"nz>0.9"} top faces · {"select":"fz>0.95","mode":"verts"} · {"select":"angle>40","mode":"edges"} hard edges · {"select":"abs(x)<0.01","mode":"edges"} centre loop
grow/shrink n · extrude distance (along normal per island) or [x,y,z], individual · inset thickness, depth, individual · bevel width, segments, profile (edges or verts) · cut {axis, n} evenly spaced loops or {axis, at:[0..1 fractions], abs} or {co,no} plane (adds loops; selected=true limits to selection) · half "+x"|"-y"… keeps that side (pair with MIRROR) · subdivide cuts · move [x,y,z] · scale f|[x,y,z] · rotate [deg x,y,z] | deg + axis · align {"z":0} or "z" (flatten). rotate: [x,y,z] euler degrees, or deg + axis "x"|[vector] = true axis-angle (twist a diagonal finger around its own direction) — transforms take pivot median|origin|bounds|[x,y,z] and falloff R (proportional editing, smooth); connected true = falloff only through connected geometry, measured along the surface (moving one finger won't drag the next) · delete faces|verts|edges|only_faces|true · dissolve true | angle (limited dissolve) · merge dist · bridge (two selected edge loops), segments · fill true|grid|holes · flip · normals (recalc) · crease 0..1 · sharp bool · seam bool · shade smooth|flat · relax iterations, factor · set_material slot|name · spin degrees, axis, steps, center (lathe the selection) · duplicate [offset] · connect (join selected verts) · profile [[x,y,z]…] closed (small edge chain to spin/extrude — the ONLY time you write coordinates).""",
        "inputSchema": {"type": "object", "properties": {"obj": {"type": "string"}, "steps": {"type": "array", "items": {"type": "object"}}}, "required": ["obj", "steps"]},
    },
    {
        "name": "nodes",
        "description": """Build or read any node tree. tree: material:NAME | world | geo:OBJECT (creates the NODES modifier + group if missing) | group:NAME.
nodes {id: {type: 'ShaderNodeTexNoise', in: {socket: value}, props: {attr: value}, ramp: [[pos, colour],…] (ColorRamp stops), at:[x,y]}} creates (id becomes node name) or edits existing nodes by name (e.g. 'Principled BSDF', 'Group Input'). links ['noise.Fac -> bsdf.Roughness', 'a -> b' (first sockets), 'mr.1 -> out.0' (indices)]. unlink, remove, clear (keeps outputs), interface [{name, type float|int|vector|color|object|material|geometry…, out, default, min, max}] for group sockets. read:true dumps the tree. New nodes are auto-laid-out. Use api {node:...} to see a node's sockets.""",
        "inputSchema": {"type": "object", "properties": {
            "tree": {"type": "string"}, "nodes": {"type": "object"}, "links": {"type": "array", "items": {"type": "string"}},
            "unlink": {"type": "array", "items": {"type": "string"}}, "remove": {"type": "array", "items": {"type": "string"}},
            "clear": {"type": "boolean"}, "interface": {"type": "array", "items": {"type": "object"}}, "read": {"type": "boolean"},
            "modifier": {"type": "string"}, "group": {"type": "string"}}, "required": ["tree"]},
    },
    {
        "name": "look",
        "description": "SEE the result: renders a contact sheet and returns the image. Default 4 views front/right/top (orthographic) + persp, auto-framed, isolated to obj if given. mode solid (studio light + cavity, material colours) | wire (solid + final topology) | cage (solid + base-mesh edges) | render (scene engine & materials, slow) | uv (the UV layout as an image; image NAME shows it over a baked texture) | viewport (screenshot of the user's Blender view; view front|top|persp…, frame). views: any of front back left right top bottom persp persp_back persp_low persp_top, camera (the scene camera's real shot: its lens + aspect; isolate false to see the whole set) or [rx,ry,rz]. size px per tile, zoom, xray, colors false = grey clay. focus OBJ = frame on this (small) part while still showing obj, e.g. a fingertip close-up. frames [1,7,13,19] = filmstrip of an animation (one tile per frame × view, camera fixed on the union of poses; default view persp). bones true = draw the armature's bones (orange) over an x-ray of the mesh. obj may be an armature (its children are shown).",
        "inputSchema": {"type": "object", "properties": {
            "obj": {"type": ["string", "array"]}, "mode": {"type": "string"}, "views": {"type": ["array", "string"]},
            "size": {"type": "integer"}, "zoom": {"type": "number"}, "xray": {"type": "boolean"}, "colors": {"type": "boolean"},
            "isolate": {"type": "boolean"}, "save": {"type": "string"}, "view": {"type": "string"}, "frame": {"type": "boolean"},
            "frames": {"type": ["array", "integer"]}, "bones": {"type": "boolean"}, "focus": {"type": ["string", "array"]}, "cols": {"type": "integer"}, "image": {"type": "string"}}},
    },
    {
        "name": "check",
        "description": "Mesh-quality + workflow lint with fix hints: non-manifold, loose/duplicate verts, zero faces, flipped normals, ngons under subsurf, mirror overlap, unapplied scale, flat shading, blobby subsurf (no support loops), wrong stack order, and JOINT GAPS: parts (meshes + beveled curves) that nearly touch but don't, on their final surfaces (gaps:false skips it). Run before calling a model done.",
        "inputSchema": {"type": "object", "properties": {"obj": {"type": ["string", "array"]}, "gaps": {"type": "boolean"}}},
    },
    {
        "name": "api",
        "description": "Look up THIS Blender version's API instead of guessing: search 'loop cut' (ops/modifiers/nodes/types) · type 'BevelModifier' (props with types, enums, ranges) · node 'GeometryNodeDistributePointsOnFaces' (sockets + defaults) · operator 'mesh.knife_project' (args) · modifiers:true.",
        "inputSchema": {"type": "object", "properties": {"search": {"type": "string"}, "type": {"type": "string"}, "node": {"type": "string"},
                                                          "operator": {"type": "string"}, "modifiers": {"type": "boolean"}}},
    },
    {
        "name": "python",
        "description": "Escape hatch: run Python in Blender (persistent namespace; bpy bmesh mathutils Vector Matrix Euler math np D C preloaded). The last expression's value is returned, print() output too. One undo step. Prefer build/mesh/nodes for modelling.",
        "inputSchema": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]},
    },
    {
        "name": "session",
        "description": "action: undo|redo (steps) · history · save (path?, copy:true = checkpoint without switching file) · open path · new (empty) · import path (glb gltf fbx obj stl ply usd abc svg vrm, options) · export path (same formats; obj list = selection only, options).",
        "inputSchema": {"type": "object", "properties": {"action": {"type": "string"}, "path": {"type": "string"}, "steps": {"type": "integer"},
                                                          "copy": {"type": "boolean"}, "empty": {"type": "boolean"}, "obj": {"type": ["string", "array"]},
                                                          "options": {"type": "object"}}, "required": ["action"]},
    },
]

MUTATING = {"build", "mesh", "nodes", "python"}
