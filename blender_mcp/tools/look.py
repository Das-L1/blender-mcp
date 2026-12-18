"""look: render a multi-view contact sheet (or grab the user's viewport) and return it as an image."""
import bpy, math, os, tempfile, base64, time
import numpy as np
from mathutils import Vector, Euler
from ..util import ToolError, vec, num, get_objs, world_bounds, gui_context, coerce_color

VIEWS = {  # camera euler (deg); camera looks down its local -Z
    "front": (90, 0, 0), "back": (90, 0, 180), "right": (90, 0, 90), "left": (90, 0, -90),
    "top": (0, 0, 0), "bottom": (180, 0, 0),
    "persp": (62, 0, 38), "persp_back": (62, 0, 218), "persp_low": (80, 0, 30), "persp_top": (40, 0, 30),
}
OUTDIR = os.path.join(tempfile.gettempdir(), "blender-mcp")


def _save_state(sc):
    r, sh = sc.render, sc.display.shading
    keys_r = ["engine", "resolution_x", "resolution_y", "resolution_percentage", "filepath", "film_transparent"]
    keys_s = ["light", "color_type", "show_cavity", "show_object_outline", "show_xray", "single_color", "background_type"]
    st = {"r": {k: getattr(r, k) for k in keys_r}, "s": {}, "cam": sc.camera, "fmt": r.image_settings.file_format,
          "cm": (sc.view_settings.view_transform, sc.view_settings.look)}
    for k in keys_s:
        try:
            v = getattr(sh, k)
            st["s"][k] = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
        except Exception:
            pass
    try:
        st["cavity"] = (sh.cavity_type, sh.cavity_ridge_factor, sh.cavity_valley_factor)
    except Exception:
        pass
    return st


def _restore(sc, st):
    for k, v in st["r"].items():
        try:
            setattr(sc.render, k, v)
        except Exception:
            pass
    for k, v in st["s"].items():
        try:
            setattr(sc.display.shading, k, v)
        except Exception:
            pass
    sc.camera = st["cam"]
    sc.render.image_settings.file_format = st["fmt"]
    try:
        sc.view_settings.view_transform, sc.view_settings.look = st["cm"]
    except Exception:
        pass


def _wire_copies(objs, thick, cage):
    """Temporary black wireframe objects over the targets (cage = base mesh, else final evaluated mesh)."""
    dg = bpy.context.evaluated_depsgraph_get()
    mat = bpy.data.materials.new("_mcp_wire")
    mat.diffuse_color = (0.02, 0.02, 0.02, 1)
    made = []
    for o in objs:
        if o.type != "MESH":
            continue
        me = o.data.copy() if cage else bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        me.materials.clear(); me.materials.append(mat)
        for p in me.polygons:
            p.material_index = 0
        w = bpy.data.objects.new("_mcp_wire_" + o.name, me)
        bpy.context.scene.collection.objects.link(w)
        w.matrix_world = o.matrix_world
        md = w.modifiers.new("w", "WIREFRAME")
        md.thickness = thick; md.use_replace = True; md.use_even_offset = False; md.offset = 0
        made.append(w)
    return made, mat


def _bone_sticks(rigs, radius):
    """temporary octahedral sticks for every pose bone (armatures don't render)."""
    import bmesh
    mat = bpy.data.materials.get("_mcp_bone_mat") or bpy.data.materials.new("_mcp_bone_mat")
    mat.diffuse_color = (1.0, 0.45, 0.05, 1)
    out = []
    for rig in rigs:
        me = bpy.data.meshes.new("_mcp_bone")
        bm = bmesh.new()
        for pb in rig.pose.bones:
            h = rig.matrix_world @ pb.head; t = rig.matrix_world @ pb.tail
            ax = t - h
            L = ax.length
            if L < 1e-6:
                continue
            w = min(L * 0.12, radius * 0.04)
            z = ax.normalized()
            x = z.orthogonal().normalized(); y = z.cross(x)
            m = h + ax * 0.2
            vs = [bm.verts.new(h)] + [bm.verts.new(m + (x * c + y * s) * w) for c, s in ((1, 0), (0, 1), (-1, 0), (0, -1))] + [bm.verts.new(t)]
            for i in range(4):
                a_, b_ = vs[1 + i], vs[1 + (i + 1) % 4]
                bm.faces.new((vs[0], b_, a_)); bm.faces.new((a_, b_, vs[5]))
        bm.to_mesh(me); bm.free()
        me.materials.append(mat)
        ob = bpy.data.objects.new("_mcp_bone", me)
        bpy.context.scene.collection.objects.link(ob)
        out.append(ob)
    return out


def _render_tile(sc, path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)


def _compose(tiles, cols, out):
    h, w = max(t.shape[0] for t in tiles), max(t.shape[1] for t in tiles)  # camera tiles may be non-square
    rows = math.ceil(len(tiles) / cols)
    pad = 4
    W, H = cols * w + (cols + 1) * pad, rows * h + (rows + 1) * pad
    sheet = np.ones((H, W, 4), dtype=np.float32) * np.array([0.12, 0.12, 0.12, 1.0], dtype=np.float32)
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols)
        r = rows - 1 - r  # image rows go bottom-up
        th, tw = t.shape[:2]
        y, x = pad + r * (h + pad) + (h - th) // 2, pad + c * (w + pad) + (w - tw) // 2
        sheet[y:y + th, x:x + tw] = t
    img = bpy.data.images.new("_mcp_sheet", W, H, alpha=False)
    img.pixels.foreach_set(sheet.ravel())
    img.filepath_raw = out
    img.file_format = "JPEG" if out.lower().endswith((".jpg", ".jpeg")) else "PNG"
    try:
        img.save(quality=88)
    except TypeError:
        img.save()
    bpy.data.images.remove(img)


def look(args):
    os.makedirs(OUTDIR, exist_ok=True)
    mode = args.get("mode", "solid")
    if mode == "viewport":
        return _viewport(args)
    if mode == "uv":
        from .uv import look_uv
        return look_uv(args, _compose, args.get("save") or os.path.join(OUTDIR, f"uv_{int(time.time() * 1000) % 10**8}.png"))
    sc = bpy.context.scene
    objs = get_objs(args.get("obj")) if args.get("obj") else [o for o in sc.objects if o.visible_get() and o.type in ("MESH", "CURVE", "FONT", "SURFACE", "META", "CURVES", "POINTCLOUD", "VOLUME", "GREASEPENCIL", "EMPTY")]
    if not objs:
        raise ToolError("nothing visible to look at (scene empty?)")
    rigs = [o for o in objs if o.type == "ARMATURE"]
    for r_ in rigs:  # an armature itself doesn't render: look at what it deforms
        objs += [c for c in r_.children_recursive if c not in objs and c.type in ("MESH", "CURVE", "FONT")]
    objs = [o for o in objs if o.type != "ARMATURE"] or objs
    frames = args.get("frames")
    if isinstance(frames, int):
        frames = [frames]
    frame_prev = bpy.context.scene.frame_current
    views = args.get("views") or (["persp"] if frames else ["front", "right", "top", "persp"])
    if isinstance(views, str):
        views = [views]
    size = int(args.get("size", 448 if len(views) > 1 else 768))
    isolate = args.get("isolate", bool(args.get("obj")))
    user_cam = sc.camera
    user_res = (sc.render.resolution_x, sc.render.resolution_y)
    if any(v == "camera" for v in views if isinstance(v, str)) and (user_cam is None or user_cam.type != "CAMERA"):
        raise ToolError("view 'camera' needs a scene camera: build add camera (look_at …) first")
    st = _save_state(sc)
    hidden, temps = [], []
    world_prev = sc.world
    tmp_world = None
    if mode != "render":
        tmp_world = bpy.data.worlds.new("_mcp_world")
        bg = args.get("background", "#3a3d42")
        tmp_world.color = coerce_color(bg, 3)
        sc.world = tmp_world
    cam_data = bpy.data.cameras.new("_mcp_cam")
    cam = bpy.data.objects.new("_mcp_cam", cam_data)
    sc.collection.objects.link(cam)
    temps.append(cam)
    wire_mat = None
    t0 = time.time()
    try:
        if frames:  # frame the union of all poses so the camera stays still across the strip
            bs = []
            for f in frames:
                sc.frame_set(int(f)); bs.append(world_bounds(objs))
            bs = [x for x in bs if x]
            if not bs:
                raise ToolError("objects have no bounds")
            mn = Vector([min(x[0][i] for x in bs) for i in range(3)]); mx = Vector([max(x[1][i] for x in bs) for i in range(3)])
        else:
            b = world_bounds(get_objs(args["focus"]) if args.get("focus") else objs)  # focus: frame a small part, show the rest
            if b is None:
                raise ToolError("objects have no bounds")
            mn, mx = b
        ctr = (mn + mx) / 2
        ext = mx - mn
        radius = max(ext.length / 2, 1e-3)
        if isolate:
            keep = set(objs) | {c for o in objs for c in o.children_recursive}
            for o in sc.objects:
                if o not in keep and not o.hide_render and o.type not in ("LIGHT",):
                    o.hide_render = True; hidden.append(o)
        if mode in ("wire", "cage"):
            ws, wire_mat = _wire_copies(objs, max(radius * 0.006, 1e-4), mode == "cage")
            temps += ws
        r = sc.render
        if mode == "render":
            pass  # keep the scene's engine & materials
        else:
            r.engine = "BLENDER_WORKBENCH"
            sh = sc.display.shading
            sh.light = "STUDIO"
            sh.color_type = "MATERIAL" if args.get("colors", True) else "SINGLE"
            sh.single_color = (0.8, 0.8, 0.8)
            sh.show_cavity = True
            try:
                sh.cavity_type = "BOTH"; sh.cavity_ridge_factor = 1.0; sh.cavity_valley_factor = 1.0
            except Exception:
                pass
            sh.show_object_outline = True
            sh.show_xray = bool(args.get("xray"))
            sc.view_settings.view_transform = "Standard"
        r.resolution_x = r.resolution_y = size
        r.resolution_percentage = 100
        r.film_transparent = False
        r.image_settings.file_format = "PNG"
        sc.camera = cam
        cam_data.clip_start = radius * 0.01
        cam_data.clip_end = radius * 100
        tiles, labels = [], []
        bone_rigs = (rigs or list({o.parent for o in objs if o.parent and o.parent.type == "ARMATURE"})) if args.get("bones") else []
        if bone_rigs:
            sc.display.shading.show_xray = True
            sc.display.shading.xray_alpha = 0.55
        for f, vname in [(f, v) for f in (frames or [None]) for v in views]:
            if f is not None:
                sc.frame_set(int(f))
            for t in [t for t in temps if t.name.startswith("_mcp_bone")]:
                temps.remove(t); me_ = t.data; bpy.data.objects.remove(t, do_unlink=True); bpy.data.meshes.remove(me_)
            if bone_rigs:
                temps += _bone_sticks(bone_rigs, radius)
            if vname == "camera":  # the real shot: scene camera, its lens and the scene's aspect ratio
                cam.matrix_world = user_cam.matrix_world.copy()
                ud = user_cam.data
                cam_data.type, cam_data.lens, cam_data.ortho_scale = ud.type, ud.lens, ud.ortho_scale
                cam_data.sensor_width, cam_data.sensor_fit = ud.sensor_width, ud.sensor_fit
                cam_data.shift_x, cam_data.shift_y = ud.shift_x, ud.shift_y
                cam_data.clip_start, cam_data.clip_end = ud.clip_start, ud.clip_end
                ax, ay = user_res
                k = size / max(ax, ay)
                r.resolution_x, r.resolution_y = max(int(ax * k), 16), max(int(ay * k), 16)
                path = os.path.join(OUTDIR, f"tile_{len(tiles)}.png")
                tiles.append(_render_tile(sc, path))
                labels.append(f"camera '{user_cam.name}' {ud.lens:g}mm" + (f" @f{f}" if f is not None else ""))
                r.resolution_x = r.resolution_y = size
                continue
            e = VIEWS.get(vname) if isinstance(vname, str) else (list(vname) if isinstance(vname, (list, tuple)) and len(vname) == 3 else None)
            if e is None:
                raise ToolError(f"view '{vname}' unknown: {list(VIEWS) + ['camera']} or [rx,ry,rz] degrees")
            rot = Euler([math.radians(x) for x in e])
            d = rot.to_matrix() @ Vector((0, 0, -1))
            cam.rotation_euler = rot
            ortho = isinstance(vname, str) and vname in ("front", "back", "left", "right", "top", "bottom") and not args.get("perspective")
            zoom = float(args.get("zoom", 1.0))
            if ortho:
                cam_data.type = "ORTHO"
                # extent of the box seen from this direction
                R = rot.to_matrix().transposed()
                corners = [Vector((x, y, z)) for x in (mn.x, mx.x) for y in (mn.y, mx.y) for z in (mn.z, mx.z)]
                loc = [R @ (c - ctr) for c in corners]
                span = max(max(abs(p.x) for p in loc), max(abs(p.y) for p in loc)) * 2
                cam_data.ortho_scale = max(span * 1.12 / zoom, 1e-3)
                cam.location = ctr - d * radius * 3
            else:
                cam_data.type = "PERSP"
                cam_data.lens = 50
                fov = cam_data.angle
                cam.location = ctr - d * (radius / math.sin(fov / 2) * 1.02 / zoom)
            path = os.path.join(OUTDIR, f"tile_{len(tiles)}.png")
            tiles.append(_render_tile(sc, path))
            labels.append(f"{vname if isinstance(vname, str) else vec(vname)}{' (ortho)' if ortho else ''}" + (f" @f{f}" if f is not None else ""))
        cols = int(args.get("cols", 2 if len(tiles) == 4 else min(len(tiles), 3)))
        out = args.get("save") or os.path.join(OUTDIR, f"look_{int(time.time() * 1000) % 10**8}.jpg")
        _compose(tiles, cols, out)
    finally:
        if frames:
            sc.frame_set(frame_prev)
        for o in hidden:
            o.hide_render = False
        for t in temps:
            d = t.data
            bpy.data.objects.remove(t, do_unlink=True)
            if d is not None and d.users == 0:
                (bpy.data.cameras if isinstance(d, bpy.types.Camera) else bpy.data.meshes).remove(d)
        bm_ = bpy.data.materials.get("_mcp_bone_mat")
        if bm_:
            bpy.data.materials.remove(bm_)
        if wire_mat:
            bpy.data.materials.remove(wire_mat)
        sc.world = world_prev
        if tmp_world:
            bpy.data.worlds.remove(tmp_world)
        _restore(sc, st)
    layout = []
    for i, l in enumerate(labels):
        r_, c_ = divmod(i, cols)
        layout.append(f"[r{r_ + 1}c{c_ + 1}] {l}")
    warn = ""
    if mode == "render":
        lights = [o for o in sc.objects if o.type == "LIGHT" and not o.hide_render]
        w = sc.world
        bright = False
        if w is not None:
            try:
                bg = w.node_tree.nodes.get("Background") if w.use_nodes else None
                bright = (bg is not None and (bg.inputs["Strength"].default_value > 0 and (any(c > 0.01 for c in bg.inputs["Color"].default_value[:3]) or bg.inputs["Color"].is_linked))) or (not w.use_nodes and any(c > 0.01 for c in w.color))
            except Exception:
                bright = True
        emissive = any(getattr(n, "type", "") == "EMISSION" or (n.type == "BSDF_PRINCIPLED" and n.inputs["Emission Strength"].default_value > 0)
                       for m in bpy.data.materials if m.use_nodes and m.node_tree for n in m.node_tree.nodes)
        if not lights and not bright:
            warn = ("⚠ mode render but the scene has NO lights and a black/no world → the image is (nearly) black"
                    + (" apart from the emissive surfaces themselves (emission barely lights neighbours in EEVEE)" if emissive else "")
                    + ". Add lights or a world, or use mode solid.\n")
    txt = warn + (f"{len(tiles)} views of {', '.join(o.name for o in objs[:6])}{'…' if len(objs) > 6 else ''} ({mode}, {num(time.time() - t0, 1)}s): "
           + "  ".join(layout) + f"\nbounds {vec(mn)}..{vec(mx)} size {vec(ext)}. ortho views: +X right/+Z up in front; "
           "right view looks along -X (+Y to the right); top view +Y up.\n" f"saved {out}")
    return {"text": txt, "image": out}


def _viewport(args):
    g = gui_context()
    if not g:
        raise ToolError("no GUI viewport (running headless); use mode solid/wire/render")
    w, a, r = g
    out = os.path.join(OUTDIR, f"viewport_{int(time.time() * 1000) % 10**8}.png")
    with bpy.context.temp_override(window=w, area=a, region=r):
        if args.get("view"):
            v = args["view"].upper()
            if v == "PERSP":
                a.spaces[0].region_3d.view_perspective = "PERSP"
            else:
                bpy.ops.view3d.view_axis(type=v)
        if args.get("frame"):
            bpy.ops.view3d.view_selected() if bpy.context.selected_objects else bpy.ops.view3d.view_all()
        bpy.ops.screen.screenshot_area(filepath=out)
    return {"text": f"user's viewport ({a.spaces[0].shading.type.lower()} shading). saved {out}", "image": out}
