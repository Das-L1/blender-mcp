"""build: batched object-level operations (primitives, modifier stack, instances, materials, transforms)."""
import bpy, bmesh, math
from mathutils import Vector, Matrix, Euler
from ..util import (ToolError, num, vec, val, get_obj, get_objs, get_id, set_prop, apply_props, err_unknown,
                    coerce_color, op_override, world_bounds)
from .info import obj_line
from .. import overlay

# ------------------------------------------------------------------ primitives
PRIM_ALIASES = {"sphere": "uv_sphere", "uvsphere": "uv_sphere", "icosphere": "ico_sphere", "ico": "ico_sphere",
                "box": "cube", "tube": "cylinder", "disc": "circle", "disk": "circle", "suzanne": "monkey",
                "bezier": "curve", "path": "curve", "font": "text"}


def _torus(bm, R, r, u, v):
    rows = []
    for i in range(u):
        a = 2 * math.pi * i / u
        rows.append([bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
                     for b in (2 * math.pi * j / v for j in range(v))])
    for i in range(u):
        for j in range(v):
            bm.faces.new((rows[i][j], rows[(i + 1) % u][j], rows[(i + 1) % u][(j + 1) % v], rows[i][(j + 1) % v]))


def make_mesh(kind, a):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    seg = int(a.get("segments", 32))
    r = float(a.get("radius", a.get("radius1", 1.0)))
    if kind == "cube":
        bmesh.ops.create_cube(bm, size=2.0, calc_uvs=True)
    elif kind == "uv_sphere":
        bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=int(a.get("rings", max(seg // 2, 3))), radius=r, calc_uvs=True)
    elif kind == "ico_sphere":
        bmesh.ops.create_icosphere(bm, subdivisions=int(a.get("subdivisions", 2)), radius=r, calc_uvs=True)
    elif kind in ("cylinder", "cone"):
        r2 = float(a.get("radius2", 0.0 if kind == "cone" else r))
        bmesh.ops.create_cone(bm, cap_ends=a.get("caps", True), cap_tris=False, segments=seg, radius1=r, radius2=r2,
                              depth=float(a.get("depth", 2.0)), calc_uvs=True)
    elif kind == "circle":
        bmesh.ops.create_circle(bm, cap_ends=a.get("fill", False), segments=seg, radius=r, calc_uvs=True)
    elif kind in ("plane", "grid"):
        bmesh.ops.create_grid(bm, x_segments=int(a.get("x_segments", 1 if kind == "plane" else 10)),
                              y_segments=int(a.get("y_segments", 1 if kind == "plane" else 10)), size=1.0, calc_uvs=True)
    elif kind == "monkey":
        bmesh.ops.create_monkey(bm, calc_uvs=True)
    elif kind == "torus":
        _torus(bm, float(a.get("major", a.get("radius", 1.0))), float(a.get("minor", a.get("minor_radius", 0.25))), int(a.get("segments", 48)), int(a.get("minor_segments", 12)))
    elif kind == "empty_mesh":
        pass
    else:
        bm.free()
        return None
    if "size" in a and bm.verts:
        sz = a["size"]
        sz = Vector(sz) if isinstance(sz, (list, tuple)) else Vector((sz, sz, sz))
        mn = Vector((min(v.co[i] for v in bm.verts) for i in range(3)))
        mx = Vector((max(v.co[i] for v in bm.verts) for i in range(3)))
        ext = mx - mn
        f = Vector((sz[i] / ext[i] if ext[i] > 1e-9 else 1.0 for i in range(3)))
        for v in bm.verts:
            v.co = Vector((v.co[i] * f[i] for i in range(3)))
    return bm


def _link(o, a):
    coll = bpy.data.collections.get(a["collection"]) if a.get("collection") else None
    if a.get("collection") and coll is None:
        coll = bpy.data.collections.new(a["collection"])
        bpy.context.scene.collection.children.link(coll)
    (coll or bpy.context.collection or bpy.context.scene.collection).objects.link(o)


def _place(o, a, ctx):
    if "at" in a:
        o.location = a["at"]
    if "rot" in a:
        o.rotation_euler = [math.radians(x) for x in a["rot"]]
    if "scale" in a:
        s = a["scale"]
        o.scale = s if isinstance(s, (list, tuple)) else (s, s, s)
    if a.get("parent"):
        p = get_obj(a["parent"], ctx)
        o.parent = p
        o.matrix_parent_inverse = Matrix()  # 'at' is relative to parent
    if a.get("look_at"):
        t = a["look_at"]
        tgt = Vector(t) if isinstance(t, (list, tuple)) else get_obj(t, ctx).matrix_world.translation
        o.rotation_euler = (tgt - o.location).to_track_quat("-Z", "Y").to_euler()


def _check_name(name, a):
    ex = bpy.data.objects.get(name)
    if ex is not None:
        if a.get("replace"):
            data = ex.data
            bpy.data.objects.remove(ex, do_unlink=True)
            if data is not None and data.users == 0:
                try:
                    for c in (bpy.data.meshes, bpy.data.curves, bpy.data.lights, bpy.data.cameras):
                        if data.name in c and c[data.name] == data:
                            c.remove(data); break
                except Exception:
                    pass
        else:
            raise ToolError(f"object '{name}' already exists; pass replace:true or pick another name")


def op_add(a, ctx):
    kind = str(a.get("type", "cube")).lower()
    kind = PRIM_ALIASES.get(kind, kind)
    name = a.get("name") or kind.title().replace("_", "")
    _check_name(name, a)
    bm = make_mesh(kind, a)
    if bm is not None:
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me); bm.free()
        if a.get("smooth"):
            me.shade_smooth()
        o = bpy.data.objects.new(name, me)
    elif kind == "curve":
        cu = bpy.data.curves.new(name, "CURVE")
        cu.dimensions = "3D"
        pts = a.get("points") or [[-1, 0, 0], [0, 1, 0], [1, 0, 0]]
        st = str(a.get("spline", "bezier")).upper()
        sp = cu.splines.new("BEZIER" if st == "BEZIER" else ("NURBS" if st == "NURBS" else "POLY"))
        if sp.type == "BEZIER":
            sp.bezier_points.add(len(pts) - 1)
            for bp, p in zip(sp.bezier_points, pts):
                bp.co = p
                bp.handle_left_type = bp.handle_right_type = str(a.get("handles", "AUTO")).upper()
        else:
            sp.points.add(len(pts) - 1)
            for pp, p in zip(sp.points, pts):
                pp.co = (*p, 1.0)
            if sp.type == "NURBS":
                sp.use_endpoint_u = True; sp.order_u = min(4, len(pts))
        sp.use_cyclic_u = bool(a.get("cyclic"))
        cu.bevel_depth = float(a.get("bevel", 0))
        cu.bevel_resolution = int(a.get("bevel_res", 4))
        cu.resolution_u = int(a.get("resolution", 12))
        cu.use_fill_caps = bool(a.get("caps", True))
        o = bpy.data.objects.new(name, cu)
    elif kind == "text":
        cu = bpy.data.curves.new(name, "FONT")
        cu.body = str(a.get("body", "Text"))
        cu.extrude = float(a.get("extrude", 0.0))
        cu.size = float(a.get("text_size", 1.0))
        cu.align_x = str(a.get("align", "CENTER")).upper()
        cu.bevel_depth = float(a.get("bevel", 0))
        o = bpy.data.objects.new(name, cu)
    elif kind == "empty":
        o = bpy.data.objects.new(name, None)
        o.empty_display_type = str(a.get("display", "PLAIN_AXES")).upper()
        o.empty_display_size = float(a.get("display_size", 1.0))
    elif kind == "light":
        li = bpy.data.lights.new(name, str(a.get("light", "POINT")).upper())
        li.energy = float(a.get("energy", 1000 if li.type in ("POINT", "SPOT", "AREA") else 3))
        if "color" in a:
            li.color = coerce_color(a["color"], 3)
        if li.type == "AREA" and "light_size" in a:
            li.size = float(a["light_size"])
        o = bpy.data.objects.new(name, li)
    elif kind == "camera":
        cam = bpy.data.cameras.new(name)
        cam.lens = float(a.get("lens", 50))
        o = bpy.data.objects.new(name, cam)
        if a.get("active", True):
            bpy.context.scene.camera = o
    else:
        raise err_unknown("primitive", kind, ["cube", "uv_sphere", "ico_sphere", "cylinder", "cone", "circle", "plane",
                                              "grid", "torus", "monkey", "empty_mesh", "curve", "text", "empty", "light", "camera"])
    _link(o, a)
    _place(o, a, ctx)
    if a.get("material"):
        _assign_mat(o, _get_or_make_mat(a["material"]))
    if a.get("props"):
        apply_props(o, a["props"])
    if overlay.animating():
        target = o.scale.copy()
        def pop(t, o=o, target=target):
            o.scale = target * (0.35 + 0.65 * t)
            bpy.context.view_layer.update()
        ctx["anim"] = (pop, 0.2, overlay.ease_back)
    ctx["last"] = o.name
    ctx["touched"].add(o.name)
    return f"add {kind} '{o.name}'"


# ------------------------------------------------------------------ modifiers
MOD_ALIASES = {"subsurf": "SUBSURF", "subdivision": "SUBSURF", "subd": "SUBSURF", "subdiv": "SUBSURF",
               "nodes": "NODES", "geometry_nodes": "NODES", "gn": "NODES", "geonodes": "NODES",
               "bool": "BOOLEAN", "deform": "SIMPLE_DEFORM", "twist": "SIMPLE_DEFORM", "bend": "SIMPLE_DEFORM",
               "taper": "SIMPLE_DEFORM", "weighted_normals": "WEIGHTED_NORMAL", "split": "EDGE_SPLIT"}
MOD_DEFAULTS = {
    "MIRROR": {"use_clip": True, "use_mirror_merge": True},
    "BEVEL": {"limit_method": "ANGLE", "segments": 3, "harden_normals": False},
    "SOLIDIFY": {"use_even_offset": False},  # even offset spikes on zig-zag tips / folded rims; opt in with use_even_offset
    "BOOLEAN": {"solver": "EXACT"},
    "SUBSURF": {"levels": 2, "render_levels": 2},
}


def _modtype(t):
    t0 = str(t)
    up = MOD_ALIASES.get(t0.lower(), t0.upper())
    items = [e.identifier for e in bpy.types.Modifier.bl_rna.properties["type"].enum_items]
    if up not in items:
        raise err_unknown("modifier type", t0, items)
    return up


FACE_BUDGET = 2_000_000  # evaluated faces; past this the GUI freezes for minutes on every update


def _subsurf_budget(o, m, a):
    """Refuse a SUBSURF that would explode the face count (each level ×4) unless force:true."""
    if a.get("force") or o.type != "MESH":
        return
    same = [x for x in o.modifiers if x.type == "SUBSURF"]
    if m is None and "type" in a:
        try:
            if _modtype(a["type"]) != "SUBSURF":
                return
        except ToolError:
            return
        m = same[0] if len(same) == 1 and not a.get("new") and not a.get("name") else None
    elif m is None or m.type != "SUBSURF":
        return
    lv = int(a.get("levels", m.levels if m else MOD_DEFAULTS["SUBSURF"]["levels"]))
    old = m.levels if (m and m.show_viewport) else 0
    if lv <= old:
        return
    faces = len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)
    est = faces * 4 ** (lv - old)
    if est > FACE_BUDGET:
        ok = max((l for l in range(old, lv + 1) if faces * 4 ** (l - old) <= FACE_BUDGET), default=old)
        raise ToolError(f"SUBSURF levels {lv} on '{o.name}' ≈ {est / 1e6:.1f}M faces ({faces} now × 4^{lv - old}) — that freezes "
                        f"Blender for minutes. Use levels ≤ {ok}, a lower-poly cage, or render_levels for the final render "
                        f"(pass force:true to do it anyway)")


GROW = {"width": 0.0, "thickness": 0.0, "count": 1, "levels": 0, "strength": 0.0, "angle": 0.0, "factor": 0.0,
        "screw_offset": 0.0, "offset": 0.0, "merge_threshold": None}


def _numeric(m):
    return {p.identifier: getattr(m, p.identifier) for p in m.bl_rna.properties
            if p.type in ("FLOAT", "INT") and not getattr(p, "array_length", 0) and not p.is_readonly}


def op_mod(a, ctx):
    if isinstance(a.get("obj"), list) or "*" in str(a.get("obj", "")):
        # same modifier on several objects: one line per object
        return "\n".join(op_mod({**a, "obj": ob.name}, ctx) for ob in get_objs(a.get("obj"), ctx))
    o = get_obj(a.get("obj"), ctx)
    name = a.get("name")
    m = o.modifiers.get(name) if name else None
    _subsurf_budget(o, m, a)
    created = False
    if m is None:
        if "type" not in a:
            raise err_unknown("modifier", name, o.modifiers.keys())
        typ = _modtype(a["type"])
        if name is None:  # update the existing modifier of this type if exactly one
            same = [x for x in o.modifiers if x.type == typ]
            if len(same) == 1 and not a.get("new"):
                m = same[0]
        if m is None:
            m = o.modifiers.new(name or typ.title().replace("_", ""), typ)
            if m is None:
                raise ToolError(f"cannot add {typ} to a {o.type}")
            created = True
            for k, v in MOD_DEFAULTS.get(typ, {}).items():
                try:
                    set_prop(m, k, v)
                except Exception:
                    pass
    typ = m.type
    a = dict(a)
    done = []
    before = _numeric(m)
    # ---- shorthands
    if typ == "MIRROR":
        if "axis" in a:
            ax = a.pop("axis")
            ax = "".join(ax) if isinstance(ax, (list, tuple)) else str(ax)
            m.use_axis = [c in ax.upper() for c in "XYZ"]
            m.use_bisect_axis = m.use_axis[:] if a.get("bisect") else [False] * 3
        if "about" in a:
            m.mirror_object = get_obj(a.pop("about"), ctx)
        if "clip" in a:
            m.use_clip = bool(a.pop("clip"))
    elif typ == "SUBSURF" and "levels" in a:
        lv = int(a.pop("levels"))
        m.levels = lv
        m.render_levels = int(a.pop("render_levels", lv))
    elif typ == "ARRAY":
        if "offset" in a:
            m.use_relative_offset = True; m.relative_offset_displace = a.pop("offset")
        if "gap" in a:
            m.use_constant_offset = True; m.constant_offset_displace = a.pop("gap")
            if "offset" not in a and not a.get("keep_relative"):
                m.use_relative_offset = False
        if "along" in a:
            cu = get_obj(a.pop("along"), ctx)
            m.fit_type = "FIT_CURVE"; m.curve = cu
            cm = next((x for x in o.modifiers if x.type == "CURVE"), None) or o.modifiers.new("Curve", "CURVE")
            cm.object = cu
            done.append(f"+CURVE deform along {cu.name}")
        if "around" in a:  # radial array via an empty rotated about Z
            n = int(a.get("count", 6))
            e = bpy.data.objects.new(o.name + "_ArrayPivot", None)
            (o.users_collection[0] if o.users_collection else bpy.context.scene.collection).objects.link(e)
            e.location = a.pop("around") if isinstance(a.get("around"), (list, tuple)) else o.location
            e.rotation_euler = (0, 0, 2 * math.pi / n)
            m.use_relative_offset = False; m.use_object_offset = True; m.offset_object = e
            done.append(f"radial via empty '{e.name}' (rotate o's mesh, not object, around it)")
        if "merge" in a:
            m.use_merge_vertices = True; m.merge_threshold = float(a.pop("merge"))
    elif typ == "BOOLEAN":
        w = a.pop("with", None) or a.pop("cutter", None)
        if w:
            if isinstance(w, str) and w in bpy.data.collections:
                m.operand_type = "COLLECTION"; m.collection = bpy.data.collections[w]
            else:
                c = get_obj(w, ctx)
                m.object = c
                if a.pop("hide_cutter", True):
                    c.display_type = "WIRE"; c.hide_render = True
        if "operation" in a:
            set_prop(m, "operation", a.pop("operation"))
    elif typ == "CURVE" and ("curve" in a or "object" in a):
        m.object = get_obj(a.pop("curve", None) or a.pop("object"), ctx)
    elif typ == "SIMPLE_DEFORM":
        t = str(a.get("type", "")).lower()
        if t in ("twist", "bend", "taper", "stretch"):
            m.deform_method = t.upper()
        if "method" in a:
            set_prop(m, "deform_method", a.pop("method"))
        if "axis" in a:
            m.deform_axis = str(a.pop("axis")).upper()
    elif typ == "SCREW" and "axis" in a:
        m.axis = str(a.pop("axis")).upper()
    elif typ == "NODES":
        g = a.pop("group", None)
        if g:
            ng = bpy.data.node_groups.get(g)
            if ng is None:
                raise err_unknown("node group", g, [n.name for n in bpy.data.node_groups if n.bl_idname == "GeometryNodeTree"])
            m.node_group = ng
        ins = a.pop("inputs", None)
        if ins:
            done += set_gn_inputs(m, ins)
    # ---- generic props: everything left that isn't a control key
    control = {"op", "obj", "type", "name", "new", "index", "props", "bisect", "keep_relative", "count_from", "force"}
    generic = {k: v for k, v in a.items() if k not in control}
    generic.update(a.get("props", {}))
    if generic:
        done += apply_props(m, generic)
    if "index" in a:
        cur = list(o.modifiers).index(m)
        to = int(a["index"]) % len(o.modifiers)
        o.modifiers.move(cur, to)
        done.append(f"moved to #{to}")
    if overlay.animating():
        after = _numeric(m)
        ramps = []
        for k, v in after.items():
            if created:
                if k in GROW and GROW[k] is not None and v != GROW[k]:
                    ramps.append((k, GROW[k], v))
            elif before.get(k) != v:
                ramps.append((k, before[k], v))
        if typ == "SUBSURF":
            ramps = [r for r in ramps if r[0] == "levels"]
        if ramps:
            def ramp(t, m=m, ramps=ramps):
                for k, x0, x1 in ramps:
                    val_ = x0 + (x1 - x0) * t
                    setattr(m, k, int(round(val_)) if isinstance(x1, int) else val_)
            ctx["anim"] = (ramp, 0.22 if created else 0.16, overlay.ease_out)
    ctx["last"] = o.name
    ctx["touched"].add(o.name)
    stack = " > ".join(x.name for x in o.modifiers)
    return f"{'add' if created else 'set'} {typ} '{m.name}' on {o.name}" + (": " + ", ".join(done) if done else "") + f"  [stack: {stack}]"


def set_gn_inputs(m, ins):
    out = []
    items = {it.name: it for it in m.node_group.interface.items_tree if getattr(it, "in_out", "") == "INPUT"}
    for k, v in ins.items():
        it = items.get(k) or next((i for i in items.values() if i.identifier == k), None)
        if it is None:
            raise err_unknown("node group input", k, items.keys())
        slot = getattr(m.properties.inputs, it.identifier)
        if isinstance(v, str) and it.socket_type in ("NodeSocketObject", "NodeSocketMaterial", "NodeSocketCollection", "NodeSocketImage"):
            coll = {"NodeSocketObject": bpy.data.objects, "NodeSocketMaterial": bpy.data.materials,
                    "NodeSocketCollection": bpy.data.collections, "NodeSocketImage": bpy.data.images}[it.socket_type]
            v = coll[v]
        elif isinstance(v, str) and it.socket_type == "NodeSocketColor":
            v = coerce_color(v, 4)
        slot.value = v
        out.append(f"{k}={val(v)}")
    m.node_group.interface_update(bpy.context) if hasattr(m.node_group, "interface_update") else None
    return out


def op_unmod(a, ctx):
    o = get_obj(a.get("obj"), ctx)
    names = a.get("name") or a.get("mod")
    names = [names] if isinstance(names, str) else names
    for n in names:
        m = o.modifiers.get(n)
        if m is None:
            raise err_unknown("modifier", n, o.modifiers.keys())
        o.modifiers.remove(m)
    ctx["touched"].add(o.name)
    return f"removed {names} from {o.name}"


def op_apply(a, ctx):
    o = get_obj(a.get("obj"), ctx)
    which = a.get("mod", "all")
    names = [m.name for m in o.modifiers] if which == "all" else ([which] if isinstance(which, str) else which)
    if o.data and o.data.users > 1:
        o.data = o.data.copy()
    for n in names:
        if n not in o.modifiers:
            raise err_unknown("modifier", n, o.modifiers.keys())
        with op_override([o], o):
            bpy.ops.object.modifier_apply(modifier=n)
    ctx["touched"].add(o.name)
    return f"applied {names} on {o.name}"


# ------------------------------------------------------------------ generic set / transforms
def op_set(a, ctx):
    tgt = get_id(a["id"]) if a.get("id") else get_obj(a.get("obj"), ctx)
    props = dict(a.get("props", {}))
    if "path" in a:
        props[a["path"]] = a["value"]
    for k in ("at", "rot", "scale"):
        if k in a:
            props[{"at": "location", "rot": "rot", "scale": "scale"}[k]] = a[k]
    out = apply_props(tgt, props)
    if isinstance(tgt, bpy.types.Object):
        ctx["touched"].add(tgt.name)
    return f"set {getattr(tgt, 'name', tgt)}: " + ", ".join(out)


def op_apply_transform(a, ctx):
    out = []
    for o in get_objs(a.get("obj"), ctx):
        loc, rot, sc = o.matrix_basis.decompose()
        M = Matrix()
        if a.get("scale", True):
            M = Matrix.Diagonal((*sc, 1)) @ M; sc = Vector((1, 1, 1))
        if a.get("rotation", True):
            M = rot.to_matrix().to_4x4() @ M; rot.identity()
        if a.get("location", False):
            M = Matrix.Translation(loc) @ M; loc = Vector()
        if o.data is not None and hasattr(o.data, "transform"):
            if o.data.users > 1:
                o.data = o.data.copy()
            o.data.transform(M)
        o.matrix_basis = Matrix.LocRotScale(loc, rot, sc)
        for c in o.children:
            c.matrix_parent_inverse = M @ c.matrix_parent_inverse  # keep children where they were
        ctx["touched"].add(o.name)
        out.append(o.name)
    return f"applied transform on {out}"


def op_origin(a, ctx):
    o = get_obj(a.get("obj"), ctx)
    if o.type != "MESH":
        raise ToolError("origin: mesh objects only (use python for others)")
    to = a.get("to", "center")
    cos = [v.co for v in o.data.vertices]
    mn = Vector((min(c[i] for c in cos) for i in range(3))); mx = Vector((max(c[i] for c in cos) for i in range(3)))
    if to in ("center", "bounds"):
        p = (mn + mx) / 2
    elif to == "bottom":
        p = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
    elif to == "median":
        p = sum(cos, Vector()) / len(cos)
    elif to == "world":
        p = o.matrix_world.inverted() @ Vector()
    elif isinstance(to, (list, tuple)):
        p = o.matrix_world.inverted() @ Vector(to)
    else:
        raise ToolError("origin to: center|bottom|median|world|[x,y,z]")
    o.data.transform(Matrix.Translation(-p))
    o.matrix_world = o.matrix_world @ Matrix.Translation(p)
    ctx["touched"].add(o.name)
    return f"origin of {o.name} → {to} (object now at {vec(o.location)})"


def op_dup(a, ctx):
    if isinstance(a.get("obj"), list) or "*" in str(a.get("obj", "")):
        # several sources: duplicate each (positions/rot apply to each source in turn; mirror is the common case)
        return "\n".join(op_dup({**a, "obj": ob.name}, ctx) for ob in get_objs(a.get("obj"), ctx))
    src = get_obj(a.get("obj"), ctx)
    ats = a.get("at")
    many = isinstance(ats, (list, tuple)) and ats and isinstance(ats[0], (list, tuple))
    ats = ats if many else [ats]
    rots = a.get("rot")
    names = []
    for i, at in enumerate(ats):
        o = src.copy()
        if not a.get("linked", True) and src.data is not None:
            o.data = src.data.copy()
        base = a.get("name") or src.name
        o.name = base if (a.get("name") and len(ats) == 1) else f"{base}.{i + 1:03d}" if a.get("name") else src.name
        for c in src.users_collection:
            c.objects.link(o)
        if at is not None:
            o.location = at
        r = rots[i] if (rots and isinstance(rots[0], (list, tuple))) else rots
        if r is not None:
            o.rotation_euler = [math.radians(x) for x in r]
        if a.get("mirror"):
            ax = "xyz".index(str(a["mirror"]).lower())
            o.scale[ax] *= -1
            if at is None:
                o.location[ax] *= -1
            if r is None:  # mirror the rotation too: M·R·M with M = diag(-1 on ax) → negate the other two euler angles
                o.rotation_mode = "XYZ"
                e = list(o.rotation_euler)
                for k in range(3):
                    if k != ax:
                        e[k] = -e[k]
                o.rotation_euler = e
        names.append(o.name)
        ctx["touched"].add(o.name)
    ctx["last"] = names[-1]
    return f"dup {src.name} → {', '.join(names)} ({'linked' if a.get('linked', True) else 'copied'} data)"


def op_parent(a, ctx):
    p = get_obj(a["to"], ctx) if a.get("to") else None
    for c in get_objs(a.get("obj"), ctx):
        mw = c.matrix_world.copy()
        c.parent = p
        if p is not None:
            c.matrix_parent_inverse = p.matrix_world.inverted() if a.get("keep", True) else Matrix()
        else:
            c.matrix_world = mw
        ctx["touched"].add(c.name)
    return f"parented {a.get('obj')} → {p.name if p else 'None'}"


def op_join(a, ctx):
    into = get_obj(a["into"], ctx)
    objs = [into] + [o for o in get_objs(a.get("obj"), ctx) if o != into]
    with op_override(objs, into):
        bpy.ops.object.join()
    ctx["touched"].add(into.name)
    ctx["last"] = into.name
    return f"joined {len(objs) - 1} objects into {into.name}"


def op_delete(a, ctx):
    names = []
    for o in get_objs(a.get("obj"), ctx):
        d = o.data
        names.append(o.name)
        ctx["touched"].discard(o.name)
        bpy.data.objects.remove(o, do_unlink=True)
        if d is not None and d.users == 0:
            for c in (bpy.data.meshes, bpy.data.curves, bpy.data.lights, bpy.data.cameras):
                if d.name in c and c[d.name] == d:
                    c.remove(d); break
    return f"deleted {names}"


# ------------------------------------------------------------------ materials
def _get_or_make_mat(name):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        try:
            m.use_nodes = True
        except Exception:
            pass
    return m


def _assign_mat(o, mat, replace=True):
    slots = o.data.materials if o.data is not None and hasattr(o.data, "materials") else None
    if slots is None:
        raise ToolError(f"{o.name} ({o.type}) cannot hold materials")
    if mat.name in [m.name for m in slots if m]:
        return [m.name if m else "" for m in slots].index(mat.name)
    if replace and len(slots):
        slots[0] = mat
        return 0
    slots.append(mat)
    return len(slots) - 1


PBR = {"color": "Base Color", "metallic": "Metallic", "roughness": "Roughness", "emission": "Emission Color",
       "emission_strength": "Emission Strength", "alpha": "Alpha", "transmission": "Transmission Weight",
       "ior": "IOR", "coat": "Coat Weight", "sheen": "Sheen Weight", "subsurface": "Subsurface Weight",
       "specular": "Specular IOR Level", "anisotropic": "Anisotropic", "normal_strength": None}


def op_material(a, ctx):
    mat = _get_or_make_mat(a["name"])
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) if nt else None
    done = []
    for k, sock in PBR.items():
        if k in a and sock:
            v = a[k]
            if bsdf is None:
                raise ToolError(f"material {mat.name} has no Principled BSDF; edit it with the nodes tool")
            s = bsdf.inputs[sock]
            if s.type == "RGBA":
                v = coerce_color(v, 4)
            s.default_value = v
            done.append(f"{k}={val(v)}")
    if "color" in a:
        mat.diffuse_color = coerce_color(a["color"], 4)  # viewport/workbench colour
    if "metallic" in a:
        mat.metallic = float(a["metallic"])
    if "roughness" in a:
        mat.roughness = float(a["roughness"])
    if "alpha" in a and float(a["alpha"]) < 1:
        try:
            mat.surface_render_method = "BLENDED"
        except Exception:
            pass
    for k, v in (a.get("inputs") or {}).items():
        if bsdf is None or k not in bsdf.inputs:
            raise err_unknown("Principled input", k, [i.name for i in bsdf.inputs] if bsdf else [])
        s = bsdf.inputs[k]
        s.default_value = coerce_color(v, 4) if s.type == "RGBA" else v
        done.append(f"{k}={val(v)}")
    assigned = []
    for o in get_objs(a.get("assign"), ctx) if a.get("assign") else []:
        if a.get("faces"):
            from .mesh import Ed
            idx = _assign_mat(o, mat, replace=False)
            if len(o.data.materials) == 1 and idx == 0:
                pass
            ed = Ed(o)
            fs = ed.evalsel(a["faces"], "FACE")
            for f in fs:
                f.material_index = idx
            ed.finish()
            assigned.append(f"{o.name}[{len(fs)}f]")
        else:
            _assign_mat(o, mat, replace=a.get("replace", True))
            assigned.append(o.name)
        ctx["touched"].add(o.name)
    return f"material '{mat.name}' " + ", ".join(done) + (f" → {', '.join(assigned)}" if assigned else "")


# ------------------------------------------------------------------ misc
def op_shade(a, ctx):
    out = []
    for o in get_objs(a.get("obj"), ctx):
        if o.type != "MESH":
            continue
        me = o.data
        if a.get("smooth", True):
            ang = a.get("angle")
            if ang is not None and hasattr(me, "set_sharp_from_angle"):
                me.shade_smooth()
                me.set_sharp_from_angle(angle=math.radians(float(ang)))
            else:
                me.shade_smooth()
        else:
            me.shade_flat()
        out.append(o.name)
        ctx["touched"].add(o.name)
    return f"shade {'smooth' if a.get('smooth', True) else 'flat'}" + (f" (sharp >{a['angle']}°)" if a.get("angle") is not None else "") + f": {out}"


def op_convert(a, ctx):
    o = get_obj(a.get("obj"), ctx)
    with op_override([o], o):
        bpy.ops.object.convert(target=str(a.get("to", "MESH")).upper(), keep_original=bool(a.get("keep", False)))
    ctx["touched"].add(o.name)
    return f"converted {o.name} → {a.get('to', 'MESH')}"


def op_collection(a, ctx):
    c = bpy.data.collections.get(a["name"])
    if c is None:
        c = bpy.data.collections.new(a["name"])
        parent = bpy.data.collections.get(a["parent"]) if a.get("parent") else bpy.context.scene.collection
        parent.children.link(c)
    moved = []
    for o in get_objs(a.get("obj"), ctx) if a.get("obj") else []:
        for old in list(o.users_collection):
            old.objects.unlink(o)
        c.objects.link(o)
        moved.append(o.name)
    return f"collection '{c.name}'" + (f" ← {moved}" if moved else "")


def op_instance(a, ctx):
    c = bpy.data.collections.get(a["collection"])
    if c is None:
        raise err_unknown("collection", a["collection"], bpy.data.collections.keys())
    ats = a.get("at", [0, 0, 0])
    ats = ats if isinstance(ats[0], (list, tuple)) else [ats]
    names = []
    for i, at in enumerate(ats):
        e = bpy.data.objects.new(f"{a.get('name', c.name + '_inst')}.{i + 1:03d}", None)
        e.instance_type = "COLLECTION"; e.instance_collection = c
        _link(e, {"collection": a.get("into")} if a.get("into") else {})  # "collection" is the source here
        e.location = at
        if a.get("rot"):
            e.rotation_euler = [math.radians(x) for x in a["rot"]]
        names.append(e.name)
    ctx["last"] = names[-1]
    return f"{len(names)} instance(s) of collection '{c.name}'"


def op_select(a, ctx):
    vl = bpy.context.view_layer
    for o in list(bpy.context.view_layer.objects.selected):
        o.select_set(False)
    objs = get_objs(a.get("obj"), ctx)
    for o in objs:
        o.select_set(True)
    if objs:
        vl.objects.active = get_obj(a["active"], ctx) if a.get("active") else objs[0]
    return f"selected {[o.name for o in objs]}"


def op_mode(a, ctx):
    o = get_obj(a.get("obj"), ctx)
    bpy.context.view_layer.objects.active = o
    with op_override([o], o):
        bpy.ops.object.mode_set(mode=str(a.get("mode", "OBJECT")).upper())
    return f"{o.name} → {o.mode} mode"


def op_mesh(a, ctx):
    from .mesh import mesh
    r = mesh({"obj": get_obj(a.get("obj"), ctx).name, "steps": a.get("steps", [])})
    ctx["touched"].add(get_obj(a.get("obj"), ctx).name)
    if "✗" in r:
        raise ToolError("mesh steps failed:\n" + r)
    return "mesh " + a.get("obj", ctx.get("last", "")) + ":\n    " + r.replace("\n", "\n    ")


SIDES = {"front": (0, -1, 0), "back": (0, 1, 0), "left": (-1, 0, 0), "right": (1, 0, 0), "top": (0, 0, 1), "bottom": (0, 0, -1),
         "-y": (0, -1, 0), "+y": (0, 1, 0), "-x": (-1, 0, 0), "+x": (1, 0, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}


def op_place(a, ctx):
    """Snap objects onto another object's FINAL (evaluated) surface: ray from the given side through the object's
    current position. Fixes floating/buried attachments after SUBSURF/CAST/SHRINKWRAP change the real surface."""
    tgt = get_obj(a["on"], ctx)
    side = a.get("from", "front")
    d = Vector(SIDES[side]) if isinstance(side, str) else Vector(side).normalized()
    if isinstance(side, str) and side not in SIDES:
        raise err_unknown("side", side, SIDES.keys())
    dg = bpy.context.evaluated_depsgraph_get()
    te = tgt.evaluated_get(dg)
    inv = te.matrix_world.inverted()
    size = max(tgt.dimensions) * 4 + 10
    out = []
    for o in get_objs(a.get("obj"), ctx):
        p = o.matrix_world.translation.copy()
        origin_w = p + d * size          # start outside on that side, shoot back inward
        ow, dw = inv @ origin_w, (inv.to_3x3() @ (-d)).normalized()
        hit, loc, nor, _ = te.ray_cast(ow, dw)
        if not hit:
            raise ToolError(f"ray from {side} through {o.name} misses {tgt.name}; move {o.name} over the surface first")
        loc_w = te.matrix_world @ loc
        nor_w = (te.matrix_world.to_3x3().inverted().transposed() @ nor).normalized()
        new = loc_w + nor_w * float(a.get("offset", 0.0))
        if a.get("anchor", "origin") in ("base", "bottom"):
            # put the part's extreme point on the surface instead of its origin (ears, horns, feet: origin is mid-object)
            oe = o.evaluated_get(dg)
            try:
                me = oe.to_mesh()
                ext = max(((p - (oe.matrix_world @ v.co)).dot(d) for v in me.vertices), default=0.0)
                oe.to_mesh_clear()
            except RuntimeError:
                ext = 0.0
            new = new + nor_w * max(ext, 0.0)
        elif a.get("anchor", "origin") != "origin":
            raise ToolError("place anchor: origin (default) | base")
        if o.parent:
            o.matrix_world.translation = new
        else:
            o.location = new
        if a.get("align"):
            # minimal rotation of the object's current Z onto the normal: keeps its yaw/roll (a nail's free edge stays forward)
            mw = o.matrix_world.copy()
            q = (mw.to_3x3().normalized() @ Vector((0, 0, 1))).rotation_difference(nor_w)
            R = q.to_matrix().to_4x4() @ Matrix.LocRotScale(None, mw.to_quaternion(), None)
            o.matrix_world = Matrix.LocRotScale(new, R.to_quaternion(), mw.to_scale())  # mw.translation is stale here
        ctx["touched"].add(o.name)
        out.append(f"{o.name} → {vec(new)}")
    return f"placed on {tgt.name} from {side}: " + ", ".join(out)


def op_ground(a, ctx):
    """Move objects (as one group) so the lowest point of their FINAL geometry sits at z (default 0)."""
    objs = get_objs(a.get("obj"), ctx)
    b = world_bounds(objs)
    if b is None:
        raise ToolError("ground: no geometry")
    dz = float(a.get("z", 0.0)) - b[0].z
    for o in objs:
        if o.parent is None or o.parent not in objs:
            o.location.z += dz
        ctx["touched"].add(o.name)
    return f"grounded {len(objs)} objects: moved {num(dz)} m (lowest point now z={num(float(a.get('z', 0.0)))})"


OPS = {"ground": op_ground, "place": op_place, "add": op_add, "mod": op_mod, "unmod": op_unmod, "apply": op_apply, "set": op_set,
       "apply_transform": op_apply_transform, "origin": op_origin, "dup": op_dup, "parent": op_parent,
       "join": op_join, "delete": op_delete, "material": op_material, "shade": op_shade, "convert": op_convert,
       "collection": op_collection, "instance": op_instance, "select": op_select, "mode": op_mode, "mesh": op_mesh}
from . import rig as _rig
OPS.update(_rig.OPS)
from . import uv as _uv
OPS.update(_uv.OPS)
from . import tidy as _tidy
OPS.update(_tidy.OPS)


class _Tracked(dict):
    """Op args that remember which keys the op read, so keys it never looked at (typos, unsupported options)
    are reported instead of silently ignored. Bulk access (items/keys/iteration) counts as reading everything."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.used = {"op"}
    def get(self, k, d=None):
        self.used.add(k); return super().get(k, d)
    def __getitem__(self, k):
        self.used.add(k); return super().__getitem__(k)
    def __contains__(self, k):
        self.used.add(k); return super().__contains__(k)
    def _all(self):
        self.used.update(super().keys())
    def items(self):
        self._all(); return super().items()
    def keys(self):
        self._all(); return super().keys()
    def values(self):
        self._all(); return super().values()
    def __iter__(self):
        self._all(); return super().__iter__()
    def pop(self, k, *d):
        self.used.add(k); return super().pop(k, *d)
    def unused(self):
        return [k for k in dict.keys(self) if k not in self.used]


def _known_keys():
    import re
    from ..guide import TOOLS
    desc = next(t["description"] for t in TOOLS if t["name"] == "build")
    return sorted(set(re.findall(r"\b[a-z][a-z0-9_]+\b", desc)))


def _unused_note(name, a):
    import difflib
    bad = a.unused()
    if not bad:
        return ""
    known = _known_keys()
    parts = []
    for k in bad:
        m = difflib.get_close_matches(str(k), known, 2, 0.7)
        parts.append(f"'{k}'" + (f" (did you mean {' / '.join(m)}?)" if m else ""))
    return f"  ⚠ ignored: {', '.join(parts)} — not used by {name}" + (f" {a.get('type')}" if name == "add" and dict.get(a, "type") else "")


def build(args):
    ops = args.get("ops") or []
    if isinstance(ops, dict):
        ops = [ops]
    if not ops:
        raise ToolError('no ops given: pass ops [{"op": "add", ...}, ...]')
    ctx = {"last": None, "touched": set()}
    out = []
    for i, a in enumerate(ops):
        a = _Tracked(a) if isinstance(a, dict) else a
        name = a.get("op")
        if name not in OPS:
            out.append(f"{i + 1}. ✗ {err_unknown('op', name, OPS.keys())}")
            out.append(f"stopped; ops 1-{i} applied" if i else "stopped; nothing applied")
            break
        try:
            bpy.context.view_layer.update()  # matrices are stale after add/set in the same batch (headless has no redraws)
            res = OPS[name](a, ctx)
            out.append(f"{i + 1}. {res}" + _unused_note(name, a))
            if name != "mesh":
                tgt = a.get("obj") if isinstance(a.get("obj"), str) and a.get("obj") not in ("$", "@selected") and "*" not in a.get("obj") else ctx.get("last")
                if name in ("material", "shade") and a.get("assign"):
                    tgt = a["assign"] if isinstance(a["assign"], str) else a["assign"][0]
                if name == "delete":
                    tgt = None
                icon = name
                if name == "add":
                    icon = "add"
                try:
                    overlay.event(f"{name}" + (f" {a.get('type', '')}".rstrip() if name in ("add", "mod") else ""), icon,
                                  obj=tgt if isinstance(tgt, str) and tgt in bpy.data.objects else None, detail=res.split("  [stack")[0][:70])
                    if ctx.get("anim"):
                        fn, dur, ease = ctx.pop("anim")
                        overlay.animate(fn, dur, ease)
                    elif overlay.animating():
                        overlay.animate(lambda t: None, 0.07)
                except Exception as ex:
                    print("[blender-mcp] overlay:", ex)
        except ToolError as e:
            out.append(f"{i + 1}. ✗ {name}: {e}")
            out.append(f"stopped; ops 1-{i} applied" if i else "stopped; nothing applied")
            break
        except Exception as e:
            out.append(f"{i + 1}. ✗ {name}: {type(e).__name__}: {e}")
            out.append(f"stopped; ops 1-{i} applied" if i else "stopped; nothing applied")
            break
    bpy.context.view_layer.update()
    if ctx["touched"]:
        out.append("now:")
        for n in sorted(ctx["touched"]):
            if n in bpy.data.objects:
                out.append("  " + obj_line(bpy.data.objects[n]))
    return "\n".join(out)
