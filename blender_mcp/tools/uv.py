"""UV + texture baking build ops: uv (unwrap/pack/measure), bake (high→low or self bake to image textures),
and the layout picture behind look mode:"uv".

Both ops report what an AI can't see from the numbers alone: island count, texture use, overlaps, rays that missed."""
import bpy, math, os
import numpy as np
from mathutils import Vector
from ..util import ToolError, num, val, get_obj, get_objs, op_override, err_unknown

GRID = 256          # raster used to measure coverage / overlap
MAX_TRIS = 60000    # above this the raster is skipped (too slow in Python)


# ------------------------------------------------------------------ measuring
def _uv_tris(o, evaluated=False):
    """(n, 3, 2) array of UV triangles, or None without a UV map. evaluated = after the modifier stack."""
    oe = o.evaluated_get(bpy.context.evaluated_depsgraph_get()) if evaluated else None
    me = oe.to_mesh() if evaluated else o.data
    try:
        if not me.uv_layers.active:
            return None
        me.calc_loop_triangles()
        uv = np.empty(len(me.loops) * 2, dtype=np.float32)
        me.uv_layers.active.data.foreach_get("uv", uv)
        idx = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
        me.loop_triangles.foreach_get("loops", idx)
        return uv.reshape(-1, 2)[idx].reshape(-1, 3, 2)
    finally:
        if evaluated:
            oe.to_mesh_clear()


def _raster(tris, n=GRID):
    """How many triangles cover each cell centre of the 0..1 square."""
    hits = np.zeros((n, n), dtype=np.int32)
    for a, b, c in np.asarray(tris, dtype=np.float64) * n - 0.5:
        x0, y0 = np.maximum(np.ceil(np.minimum(np.minimum(a, b), c)), 0).astype(int)
        x1, y1 = np.minimum(np.floor(np.maximum(np.maximum(a, b), c)), n - 1).astype(int)
        if x1 < x0 or y1 < y0:
            continue
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-9:
            continue
        X, Y = np.arange(x0, x1 + 1)[None, :], np.arange(y0, y1 + 1)[:, None]
        s = 1.0 if area > 0 else -1.0
        inside = np.ones((y1 - y0 + 1, x1 - x0 + 1), dtype=bool)
        for p, q in ((a, b), (b, c), (c, a)):
            inside &= s * ((q[0] - p[0]) * (Y - p[1]) - (q[1] - p[1]) * (X - p[0])) > 1e-6
        hits[y0:y1 + 1, x0:x1 + 1] += inside
    return hits


def _islands(me):
    """Number of UV islands: faces joined across edges whose two UV ends agree."""
    uv = me.uv_layers.active.data
    parent = list(range(len(me.polygons)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    seen = {}
    for p in me.polygons:
        ls = list(p.loop_indices)
        for l, l2 in zip(ls, ls[1:] + ls[:1]):
            ends = sorted((me.loops[k].vertex_index, round(uv[k].uv[0], 5), round(uv[k].uv[1], 5)) for k in (l, l2))
            j = seen.setdefault(tuple(ends), p.index)
            parent[find(p.index)] = find(j)
    return len({find(i) for i in range(len(parent))})


def _measure(objs, evaluated=False):
    """dict(cover, overlap, outside) over the shared 0..1 square; cover/overlap are None when too dense to raster."""
    tris = [t for t in (_uv_tris(o, evaluated) for o in objs) if t is not None and len(t)]
    if not tris:
        return {"cover": 0.0, "overlap": 0.0, "outside": False, "mask": None}
    t = np.concatenate(tris)
    r = {"outside": bool(t.min() < -1e-3 or t.max() > 1 + 1e-3), "cover": None, "overlap": None, "mask": None}
    if len(t) <= MAX_TRIS:
        h = _raster(t)
        used = int((h > 0).sum())
        r.update(cover=used / h.size, overlap=float((h > 1).sum()) / max(used, 1), mask=h > 0)
    return r


# ------------------------------------------------------------------ context helpers
class _Selected:
    """Really select these objects (bake and multi-object edit mode ignore context overrides), restore afterwards."""
    def __init__(self, objs, active):
        self.objs, self.active = objs, active

    def __enter__(self):
        vl = bpy.context.view_layer
        self.prev, self.prev_active = [o.name for o in vl.objects.selected], vl.objects.active
        if vl.objects.active and vl.objects.active.mode != "OBJECT":
            with op_override():
                bpy.ops.object.mode_set(mode="OBJECT")
        missing = [o.name for o in self.objs if o.name not in vl.objects]
        if missing:
            raise ToolError(f"{missing} not in the active view layer (excluded collection?)")
        self.hidden = [o for o in self.objs if o.hide_get()]
        self.hidden_vp = [o for o in self.objs if o.hide_viewport]
        for o in self.hidden_vp:
            o.hide_viewport = False
        for o in self.hidden:
            o.hide_set(False)
        for o in list(vl.objects.selected):
            o.select_set(False)
        for o in self.objs:
            o.select_set(True)
        vl.objects.active = self.active
        return self

    def __exit__(self, *exc):
        vl = bpy.context.view_layer
        if vl.objects.active and vl.objects.active.mode != "OBJECT":
            with op_override():
                bpy.ops.object.mode_set(mode="OBJECT")
        for o in list(vl.objects.selected):
            o.select_set(False)
        for n in self.prev:
            if n in vl.objects:
                vl.objects[n].select_set(True)
        vl.objects.active = self.prev_active
        for o in self.hidden:
            o.hide_set(True)
        for o in self.hidden_vp:
            o.hide_viewport = True


def _meshes(spec, ctx):
    objs = get_objs(spec if spec is not None else "$", ctx)
    bad = [f"{o.name} ({o.type})" for o in objs if o.type != "MESH"]
    if bad:
        raise ToolError(f"only meshes have UVs: {bad} (build convert to MESH first)")
    if not objs:
        raise ToolError("obj is required")
    return objs


# ------------------------------------------------------------------ uv
UNWRAP = {"angle": "ANGLE_BASED", "conformal": "CONFORMAL", "min_stretch": "MINIMUM_STRETCH"}
METHODS = ["smart", *UNWRAP, "cube", "cylinder", "sphere", "lightmap", "none"]


def op_uv(a, ctx):
    objs = _meshes(a.get("obj"), ctx)
    method = str(a.get("method", "smart")).lower()
    if method not in METHODS:
        raise err_unknown("uv method", method, METHODS)
    margin = float(a.get("margin", 0.01))
    pack = bool(a.get("pack", True))
    angle = math.radians(float(a.get("angle", 66)))
    seam_angle, layer, rotate = a.get("seam_angle"), a.get("layer"), bool(a.get("rotate", True))
    tight = bool(a.get("tight", False))
    uniq = list({o.data.name: o for o in objs}.values())  # linked duplicates share one UV map
    notes = []
    empty = [o.name for o in uniq if not o.data.polygons]
    if empty:
        raise ToolError(f"{empty} have no faces to unwrap")
    for o in uniq:
        me = o.data
        if layer:
            uvl = me.uv_layers.get(layer) or me.uv_layers.new(name=layer)
            if uvl is None:
                raise ToolError(f"{o.name} already has the maximum of 8 UV maps")
            me.uv_layers.active = uvl
            uvl.active_render = True
        elif not me.uv_layers:
            if method == "none":
                raise ToolError(f"{o.name} has no UV map to pack; pick a method")
            me.uv_layers.new(name="UVMap")
        if any(abs(abs(s) - 1) > 1e-3 for s in o.scale) and method != "none":
            notes.append(f"⚠ {o.name} has unapplied scale {tuple(round(s, 2) for s in o.scale)}: texture density may be uneven (apply_transform first)")
    if seam_angle is not None:
        import bmesh
        n = 0
        for o in uniq:
            bm = bmesh.new(); bm.from_mesh(o.data)
            for e in bm.edges:
                if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(float(seam_angle)):
                    e.seam = True; n += 1
            bm.to_mesh(o.data); bm.free()
        notes.append(f"{n} seams marked (>{num(float(seam_angle))}°)")
    if method in UNWRAP:
        for o in uniq:
            if not any(e.use_seam for e in o.data.edges):
                notes.append(f"⚠ {o.name} has no seams: a closed shape will squash into one distorted island "
                             "(pass seam_angle, mark seams with mesh {seam:true}, or use method smart)")
    ts = bpy.context.scene.tool_settings
    sync, sel_mode = ts.use_uv_select_sync, tuple(ts.mesh_select_mode)
    picked = {}
    for o in uniq:  # the selection is stored in the mesh and belongs to the user / the mesh tool
        me = o.data
        picked[o.name] = [np.empty(len(c), dtype=bool) for c in (me.vertices, me.edges, me.polygons)]
        for c, arr in zip((me.vertices, me.edges, me.polygons), picked[o.name]):
            c.foreach_get("select", arr)
    with _Selected(uniq, uniq[0]):
        with op_override():
            bpy.ops.object.mode_set(mode="EDIT")
            try:
                ts.use_uv_select_sync = True
                ts.mesh_select_mode = (False, False, True)
                bpy.ops.mesh.reveal(select=False)
                bpy.ops.mesh.select_all(action="SELECT")
                if method == "smart":
                    bpy.ops.uv.smart_project(angle_limit=angle, island_margin=margin, area_weight=0.0)
                elif method in UNWRAP:
                    bpy.ops.uv.unwrap(method=UNWRAP[method], margin=margin)
                elif method == "cube":
                    bpy.ops.uv.cube_project(cube_size=float(a.get("size", 1.0)))
                elif method == "cylinder":
                    bpy.ops.uv.cylinder_project(direction="ALIGN_TO_OBJECT")
                elif method == "sphere":
                    bpy.ops.uv.sphere_project(direction="ALIGN_TO_OBJECT")
                elif method == "lightmap":
                    bpy.ops.uv.lightmap_pack(PREF_CONTEXT="ALL_FACES", PREF_MARGIN_DIV=max(margin * 10, 0.001))
                if pack and method != "lightmap":
                    if method != "none":
                        bpy.ops.uv.average_islands_scale()
                    # the exact packer needs 17 s for a plain cube (equal squares), so bounding boxes are the default
                    bpy.ops.uv.pack_islands(rotate=rotate, margin=margin, rotate_method="CARDINAL",
                                            shape_method="CONCAVE" if tight else "AABB")
            finally:
                bpy.ops.object.mode_set(mode="OBJECT")
                ts.use_uv_select_sync, ts.mesh_select_mode = sync, sel_mode
    for o in uniq:
        me = o.data
        for c, arr in zip((me.vertices, me.edges, me.polygons), picked[o.name]):
            c.foreach_set("select", arr)
        me.update()
    for o in objs:
        ctx["touched"].add(o.name)
    isl = sum(_islands(o.data) for o in uniq)
    m = _measure(uniq)
    txt = f"uv {method}{' + pack' if pack and method != 'lightmap' else ''} on {[o.name for o in uniq]}: {isl} islands"
    if m["cover"] is not None:
        txt += f", uses {m['cover'] * 100:.0f}% of the texture"
        if m["overlap"] > 0.01:
            notes.append(f"⚠ {m['overlap'] * 100:.0f}% of the used area overlaps: fine for tiling textures, wrong for baking")
    if m["outside"]:
        notes.append("UVs leave the 0..1 square (tiling only, not bakeable)")
    if len(uniq) > 1 and pack:
        notes.append("the objects share one 0..1 layout (one texture set)")
    return txt + "".join("\n    " + n for n in notes)


# ------------------------------------------------------------------ bake
# map: (Principled input, native Cycles pass, colour data?)
MAPS = {"color": ("Base Color", "DIFFUSE", True), "roughness": ("Roughness", "ROUGHNESS", False),
        "metallic": ("Metallic", None, False), "alpha": ("Alpha", None, False), "emission": (None, "EMIT", True),
        "normal": (None, "NORMAL", False), "ao": (None, "AO", False), "combined": (None, "COMBINED", True)}
MAP_ALIASES = {"diffuse": "color", "albedo": "color", "basecolor": "color", "base_color": "color", "colour": "color",
               "metalness": "metallic", "rough": "roughness", "emit": "emission", "emissive": "emission",
               "normals": "normal", "ambient_occlusion": "ao", "occlusion": "ao"}


def _materials(o):
    """Original materials of the object, including ones its modifiers bring in."""
    out = [s.material for s in o.material_slots if s.material]
    data = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    for m in getattr(data, "materials", None) or []:
        if m is not None and m.original not in out:
            out.append(m.original)
    return out


def _principled(mat):
    """(output node, Principled feeding it) or (output, None)."""
    if mat.node_tree is None:
        return None, None
    out = mat.node_tree.get_output_node("CYCLES") or mat.node_tree.get_output_node("ALL")
    link = out.inputs["Surface"].links[0] if out and out.inputs["Surface"].is_linked else None
    return out, (link.from_node if link and link.from_node.type == "BSDF_PRINCIPLED" else None)


class _AsEmission:
    """Temporarily make each material emit one Principled input, so it can be baked exactly (no lighting, and metals
    keep their colour, which the DIFFUSE pass would turn black)."""
    def __init__(self, mats, socket):
        self.mats, self.socket, self.undo = mats, socket, []

    def __enter__(self):
        try:
            for m in self.mats:
                out, bsdf = _principled(m)
                nt, src = m.node_tree, bsdf.inputs[self.socket]
                em = nt.nodes.new("ShaderNodeEmission")
                self.undo.append((nt, out.name, bsdf.name, out.inputs["Surface"].links[0].from_socket.identifier, em.name))
                if src.is_linked:
                    nt.links.new(src.links[0].from_socket, em.inputs["Color"])
                else:
                    v = src.default_value
                    em.inputs["Color"].default_value = list(v) if hasattr(v, "__len__") else (v, v, v, 1.0)
                nt.links.new(em.outputs[0], out.inputs["Surface"])
        except Exception:
            self.__exit__()
            raise
        return self

    def __exit__(self, *exc):
        for nt, out, bsdf, sock, em in self.undo:
            s = next(x for x in nt.nodes[bsdf].outputs if x.identifier == sock)
            nt.links.new(s, nt.nodes[out].inputs["Surface"])
            nt.nodes.remove(nt.nodes[em])
        self.undo = []


def _new_image(name, size, colour):
    old = bpy.data.images.get(name)
    if old is not None:
        if tuple(old.size) == (size, size) and old.source == "GENERATED" and not old.packed_file:
            old.colorspace_settings.name = "sRGB" if colour else "Non-Color"
            return old
        old.name = name + "_old"  # keep it: another material may still use it
    img = bpy.data.images.new(name, size, size, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    return img


def _finish_image(img, kind, mask, path):
    """Fill unbaked pixels, save or pack, and return (stats text, warnings)."""
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    notes = []
    if mask is not None:
        g = mask.shape[0]
        ys, xs = np.nonzero(mask)
        s = px[((ys + 0.5) * h / g).astype(int), ((xs + 0.5) * w / g).astype(int)]
    else:
        s = px.reshape(-1, 4)
    hit = s[s[:, 3] > 0.5]
    if len(hit):
        mean, spread = hit[:, :3].mean(axis=0), float(hit[:, :3].std(axis=0).max())
        stat = f"{kind} avg ({', '.join(f'{x:.2f}' for x in mean)})"
        if kind == "normal" and spread < 0.004:
            notes.append("⚠ normal map is flat: no detail was transferred (is the source really more detailed?)")
        elif kind in ("color", "combined") and float(mean.max()) < 0.004:
            notes.append(f"⚠ {kind} map is black" + (" (combined needs lights or a world)" if kind == "combined" else ""))
    else:
        stat = f"{kind} EMPTY"
    for _ in range(3):  # single rays slip through between source faces: fill those pinholes from their neighbours
        have = (px[..., 3] > 0.5).astype(np.float32)
        acc, cnt = np.zeros_like(px[..., :3]), np.zeros_like(have)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            near = np.roll(have, (dy, dx), (0, 1))
            acc += np.roll(px[..., :3], (dy, dx), (0, 1)) * near[..., None]
            cnt += near
        fill = (have == 0) & (cnt >= 2)
        if not fill.any():
            break
        px[fill, :3] = acc[fill] / cnt[fill][:, None]
        px[fill, 3] = 1.0
    blank = px[..., 3] < 0.5
    px[blank, :3] = (0.5, 0.5, 1.0) if kind == "normal" else (1.0, 1.0, 1.0) if kind == "ao" else (0.0, 0.0, 0.0)
    px[..., 3] = 1.0
    img.pixels.foreach_set(px.ravel())
    img.update()
    if path:
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
    else:
        img.pack()
    return stat, notes


def _apply_material(name, targets, sources, images):
    """Copy the original material and replace only the baked channels with the textures."""
    first = next((m for o in [*targets, *sources] for m in _materials(o) if _principled(m)[1]), None)
    mat = first.copy() if first else bpy.data.materials.new(name)
    if first is None:
        try:
            mat.use_nodes = True
        except Exception:
            pass
    mat.name = name
    nt = mat.node_tree
    bsdf = _principled(mat)[1]
    x, y = bsdf.location.x - 600, bsdf.location.y
    for i, (kind, img) in enumerate(images.items()):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image, t.name, t.label, t.location = img, f"bake_{kind}", kind, (x, y - 280 * i)
        if kind == "normal":
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.location = (x + 300, y - 280 * i)
            nt.links.new(t.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        elif kind == "emission":
            nt.links.new(t.outputs["Color"], bsdf.inputs["Emission Color"])
            for l in list(bsdf.inputs["Emission Strength"].links):
                nt.links.remove(l)
            bsdf.inputs["Emission Strength"].default_value = 1.0  # strength is already in the texture
        elif MAPS[kind][0]:
            nt.links.new(t.outputs["Color"], bsdf.inputs[MAPS[kind][0]])
    for o in targets:
        o.data.materials.clear()
        o.data.materials.append(mat)
        o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))
        for s in o.material_slots:
            s.link = "DATA"
        o.data.update()
    return mat


def op_bake(a, ctx):
    targets = _meshes(a.get("obj"), ctx)
    sources = get_objs(a.get("from"), ctx) if a.get("from") else []
    both = [o.name for o in sources if o in targets]
    if both:
        raise ToolError(f"{both} is both source and target")
    maps = a.get("maps", ["normal", "ao"] if sources else ["color", "roughness"])
    maps = [MAP_ALIASES.get(str(m).lower(), str(m).lower()) for m in ([maps] if isinstance(maps, str) else maps)]
    for m in maps:
        if m not in MAPS:
            raise err_unknown("map", m, MAPS)
    size = int(a.get("size", 1024))
    if not 16 <= size <= 8192:
        raise ToolError("size is the texture side in pixels, 16..8192")
    samples, margin = a.get("samples"), int(a.get("margin", max(4, size // 64)))
    extrusion, isolate, apply_ = a.get("extrusion"), bool(a.get("isolate", True)), bool(a.get("apply", False))
    directx, folder, base = bool(a.get("directx", False)), a.get("dir"), a.get("name", targets[0].name)
    if folder:
        folder = os.path.abspath(bpy.path.abspath(os.path.expanduser(str(folder))))
        os.makedirs(folder, exist_ok=True)

    sc = bpy.context.scene
    if not hasattr(sc, "cycles"):
        raise ToolError("baking needs the Cycles add-on, which is disabled in this Blender (Preferences > Add-ons > Cycles)")
    for o in targets:
        if not o.data.uv_layers:
            raise ToolError(f"{o.name} has no UV map: run build uv on it first")
    m = _measure(targets, evaluated=True)
    notes = []
    if m["outside"]:
        raise ToolError("UVs leave the 0..1 square, so the bake would be cut off: run build uv (with pack) first")
    if m["overlap"] and m["overlap"] > 0.01:
        mods = sorted({x.type for o in targets for x in o.modifiers if x.type in ("MIRROR", "ARRAY", "SCREW", "SOLIDIFY")})
        notes.append(f"⚠ {m['overlap'] * 100:.0f}% of the UVs overlap, so those parts overwrite each other"
                     + (f": {'/'.join(mods)} copies UVs; apply it, then build uv again" if mods else ": run build uv first"))
    if sources and "normal" in maps:
        flat = [o.name for o in targets if not any(p.use_smooth for p in o.data.polygons)]
        if flat:
            notes.append(f"⚠ {flat} is flat-shaded: the normal map will show its facets (build shade smooth, then bake again)")
    if sources and extrusion is None:
        extrusion = 0.03 * max(max(o.dimensions) for o in targets)
    extrusion = float(extrusion or 0)
    # rays start `extrusion` outside the target and travel inward until `depth` below its surface
    depth = float(a.get("depth", max(extrusion, 0.15 * max(max(o.dimensions) for o in targets)))) if sources else 0

    mats = list({x.name: x for o in (sources or targets) for x in _materials(o)}.values())
    bare = [o.name for o in (sources or targets) if not _materials(o)]
    if bare and any(MAPS[k][0] for k in maps):
        raise ToolError(f"{bare} has no material, so there is no colour/roughness to bake (build material … assign)")
    exact = bool(mats) and all(_principled(x)[1] for x in mats)
    if not exact:
        bad = [k for k in maps if MAPS[k][0] and MAPS[k][1] is None]
        if bad:
            raise ToolError(f"{bad} can only be baked from materials whose output is a Principled BSDF: "
                            f"{[x.name for x in mats if not _principled(x)[1]]} are not")

    r, cy, bk = sc.render, sc.cycles, sc.render.bake
    keep = [(r, "engine", r.engine), (cy, "samples", cy.samples), (cy, "use_denoising", cy.use_denoising)]
    vis = {o.name: o.hide_render for o in sc.objects}
    temp_mats, temp_nodes, images, stats = [], [], {}, []
    import time
    t0 = time.time()
    try:
        r.engine = "CYCLES"
        cy.use_denoising = False
        for o in sc.objects:
            if o in targets or o in sources:
                o.hide_render = False
            elif isolate and o.type != "LIGHT":
                o.hide_render = True
        # every material slot of the target needs an active image node: that is where Cycles writes
        slots = []
        for o in targets:
            if not o.material_slots:
                o.data.materials.append(None)
                temp_mats.append((o, None, None))
            for i, s in enumerate(o.material_slots):
                if s.material is None or s.material.node_tree is None:
                    tm = bpy.data.materials.new("_mcp_bake")
                    try:
                        tm.use_nodes = True
                    except Exception:
                        pass
                    temp_mats.append((o, i, s.material))
                    s.material = tm
        for mat in {x for o in targets for x in _materials(o) if x.node_tree}:
            nt = mat.node_tree
            n = nt.nodes.new("ShaderNodeTexImage")
            n.name = "_mcp_bake_target"
            temp_nodes.append((nt, n.name, nt.nodes.active.name if nt.nodes.active else None,
                               [x.name for x in nt.nodes if x.select]))
            for x in nt.nodes:
                x.select = False
            n.select = True
            nt.nodes.active = n
            slots.append(n)
        if sources and m["mask"] is not None:  # a missed ray leaves alpha 0 in an EMIT bake (a NORMAL bake hides it)
            probe = bpy.data.images.new("_mcp_bake_probe", GRID, GRID, alpha=True)
            try:
                for n in slots:
                    n.image = probe
                cy.samples = 1
                for i, o in enumerate(targets):
                    with _Selected([*sources, o], o), op_override():
                        bpy.ops.object.bake(type="EMIT", margin=0, use_clear=i == 0, target="IMAGE_TEXTURES", save_mode="INTERNAL",
                                            use_selected_to_active=True, cage_extrusion=extrusion, max_ray_distance=extrusion + depth)
                px = np.empty(GRID * GRID * 4, dtype=np.float32)
                probe.pixels.foreach_get(px)
                missed = float((px[3::4].reshape(GRID, GRID)[m["mask"]] < 0.5).mean()) if m["mask"].any() else 0.0
            finally:
                bpy.data.images.remove(probe)
            if missed > 0.95:
                raise ToolError("no ray hit the source: source and target must sit in the same place while baking "
                                f"(target at {tuple(round(x, 2) for x in targets[0].matrix_world.translation)}, source at "
                                f"{tuple(round(x, 2) for x in sources[0].matrix_world.translation)}); otherwise raise extrusion/depth")
            if missed > 0.01:
                notes.append(f"⚠ {missed * 100:.0f}% of the UV area missed the source: raise extrusion if it sticks out further than that, "
                             "depth if it lies deeper below the target")
        for kind in maps:
            sock, native, colour = MAPS[kind]
            img = _new_image(f"{base}_{kind}", size, colour)
            images[kind] = img
            for n in slots:
                n.image = img
            trick = sock and exact
            btype = "EMIT" if trick else native
            cy.samples = int(samples) if samples else (64 if kind in ("ao", "combined") else 4)
            kw = dict(type=btype, margin=margin, use_clear=True, target="IMAGE_TEXTURES", save_mode="INTERNAL",
                      use_selected_to_active=bool(sources))
            if sources:
                kw.update(cage_extrusion=extrusion, max_ray_distance=extrusion + depth)
            if btype == "DIFFUSE":
                kw["pass_filter"] = {"COLOR"}
            if btype == "NORMAL":
                kw.update(normal_space="TANGENT", normal_g="NEG_Y" if directx else "POS_Y")
            for i, o in enumerate(targets):
                kw["use_clear"] = i == 0
                with _Selected([*sources, o], o), op_override():
                    if trick:
                        with _AsEmission(mats, sock):
                            bpy.ops.object.bake(**kw)
                    else:
                        bpy.ops.object.bake(**kw)
            path = os.path.join(folder, bpy.path.clean_name(img.name) + ".png") if folder else None
            st, nn = _finish_image(img, kind, m["mask"], path)
            stats.append(st); notes += nn
    finally:
        for nt, name, active, sel in temp_nodes:
            if name in nt.nodes:
                nt.nodes.remove(nt.nodes[name])
            for x in nt.nodes:
                x.select = x.name in sel
            nt.nodes.active = nt.nodes.get(active) if active else None
        for o, i, orig in reversed(temp_mats):
            if i is None:
                o.data.materials.clear()
            else:
                o.material_slots[i].material = orig
        for x in [x for x in bpy.data.materials if x.name.startswith("_mcp_bake") and x.users == 0]:
            bpy.data.materials.remove(x)
        for n, h in vis.items():
            if n in sc.objects:
                sc.objects[n].hide_render = h
        for tgt, k, v in keep:
            setattr(tgt, k, v)
    txt = (f"baked {', '.join(maps)} {size}px " + (f"{[o.name for o in sources]} → " if sources else "") + f"{[o.name for o in targets]}"
           + (f", extrusion {num(extrusion, 4)} m, depth {num(depth, 4)} m" if sources else "") + f" ({time.time() - t0:.1f}s)\n    images: "
           + ", ".join(i.name for i in images.values()) + (f" saved in {folder}" if folder else " (packed in the .blend)")
           + "\n    " + " · ".join(stats))
    if apply_:
        mat = _apply_material(f"{base}_baked", targets, sources, {k: v for k, v in images.items() if k != "combined"})
        txt += f"\n    material '{mat.name}' uses the textures on {[o.name for o in targets]}"
        if "ao" in images:
            txt += " (the AO texture node is there but unconnected: Principled has no AO input)"
        if "combined" in images:
            txt += " (combined has lighting baked in, so it is not connected)"
    for o in targets:
        ctx["touched"].add(o.name)
    return txt + "".join("\n    " + n for n in notes)


# ------------------------------------------------------------------ look mode:"uv"
PALETTE = [(1.0, 0.55, 0.1), (0.3, 0.75, 1.0), (0.5, 0.95, 0.4), (1.0, 0.4, 0.7), (0.95, 0.9, 0.3), (0.7, 0.55, 1.0)]


def layout_tile(objs, size, image=None):
    """Picture of the 0..1 UV square (edges per object in its own colour), optionally over an image."""
    px = np.ones((size, size, 4), dtype=np.float32)
    if image:
        img = bpy.data.images.get(image)
        if img is None:
            raise err_unknown("image", image, bpy.data.images.keys())
        w, h = img.size
        if not w or not h:
            raise ToolError(f"image '{image}' has no pixels")
        src = np.empty(w * h * img.channels, dtype=np.float32)
        img.pixels.foreach_get(src)
        src = src.reshape(h, w, img.channels)
        ix = (np.arange(size) + 0.5) / size
        tile = src[(ix * h).astype(int)][:, (ix * w).astype(int)]
        px[..., :3] = tile[..., :3] if img.channels >= 3 else tile[..., :1]
    else:
        c = (np.add.outer(np.arange(size) * 8 // size, np.arange(size) * 8 // size) % 2) * 0.05 + 0.13
        px[..., :3] = c[..., None]
    for i, o in enumerate(objs):
        me = o.data
        if not me.uv_layers.active:
            continue
        uv = np.empty(len(me.loops) * 2, dtype=np.float32)
        me.uv_layers.active.data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        nxt = np.arange(len(me.loops))
        nxt += 1
        for p in me.polygons:
            nxt[p.loop_start + p.loop_total - 1] = p.loop_start
        a, b = uv * (size - 1), uv[nxt] * (size - 1)
        n = np.clip(np.ceil(np.abs(b - a).max(axis=1)).astype(int), 1, size * 2)
        for steps in np.unique(n):
            s = n == steps
            t = np.linspace(0, 1, steps + 1)[None, :, None]
            pts = np.rint(a[s][:, None] * (1 - t) + b[s][:, None] * t).astype(int).reshape(-1, 2)
            pts = pts[((pts >= 0) & (pts < size)).all(axis=1)]
            px[pts[:, 1], pts[:, 0], :3] = PALETTE[i % len(PALETTE)]
    return px


def look_uv(args, compose, out):
    objs = _meshes(args.get("obj"), None) if args.get("obj") else [o for o in bpy.context.scene.objects if o.type == "MESH" and o.visible_get()]
    uniq = list({o.data.name: o for o in objs if o.data.uv_layers}.values())
    if not uniq:
        raise ToolError("no UV maps here: run build uv first")
    compose([layout_tile(uniq, int(args.get("size", 768)), args.get("image"))], 1, out)
    m = _measure(uniq)
    cover = "" if m["cover"] is None else f" uses {m['cover'] * 100:.0f}% of the texture, {m['overlap'] * 100:.0f}% overlap."
    return {"text": f"UV layout (0..1 square, U right, V up) of {[o.name for o in uniq[:8]]}.{cover}"
                    + (" ⚠ some UVs lie outside 0..1 and are not shown." if m["outside"] else "") + f"\nsaved {out}", "image": out}


OPS = {"uv": op_uv, "bake": op_bake}
