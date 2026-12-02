"""scene + inspect: compact, token-lean views of the file."""
import bpy, math, fnmatch
from ..util import ToolError, num, vec, short, val, get_obj, nondefault_props, world_bounds

MOD_KEY = {  # the one or two params that say what a modifier does
    "MIRROR": lambda m: "".join(a for a, u in zip("XYZ", m.use_axis) if u) + (" clip" if m.use_clip else "") + (f" @{m.mirror_object.name}" if m.mirror_object else ""),
    "SUBSURF": lambda m: f"{m.levels}/{m.render_levels}",
    "BEVEL": lambda m: f"{num(m.width)} x{m.segments} {m.limit_method.lower()}",
    "ARRAY": lambda m: f"{m.count if m.fit_type == 'FIXED_COUNT' else m.fit_type.lower()} rel{vec(m.relative_offset_displace)}" if m.use_relative_offset else f"{m.count} const{vec(m.constant_offset_displace)}",
    "SOLIDIFY": lambda m: num(m.thickness),
    "BOOLEAN": lambda m: f"{m.operation.lower()} {m.object.name if m.object else (m.collection.name if m.collection else '?')}",
    "CURVE": lambda m: m.object.name if m.object else "?",
    "SCREW": lambda m: f"{num(math.degrees(m.angle))}° {m.axis}",
    "DISPLACE": lambda m: num(m.strength),
    "WELD": lambda m: num(m.merge_threshold),
    "NODES": lambda m: m.node_group.name if m.node_group else "?",
    "SHRINKWRAP": lambda m: m.target.name if m.target else "?",
    "SIMPLE_DEFORM": lambda m: f"{m.deform_method.lower()} {num(math.degrees(m.angle)) if m.deform_method in ('TWIST','BEND') else num(m.factor)}",
    "ARMATURE": lambda m: m.object.name if m.object else "?",
}


def mod_summary(m):
    f = MOD_KEY.get(m.type)
    s = m.type
    try:
        if f:
            s += f"({f(m)})"
    except Exception:
        pass
    if m.name.upper().replace(" ", "") != m.type.replace("_", "") and m.name not in (m.type.title(),):
        s = f"{m.name}:{s}"
    if not m.show_viewport:
        s += "[off]"
    return s


def eval_tris(o):
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        me = o.evaluated_get(dg).data
        me.calc_loop_triangles()
        return len(me.loop_triangles)
    except Exception:
        return None


def obj_line(o, deep=True):
    parts = [o.name, o.type]
    t = []
    if o.location.length > 1e-6:
        t.append("at" + vec(o.location))
    if any(abs(a) > 1e-6 for a in o.rotation_euler):
        t.append("rot" + vec([math.degrees(a) for a in o.rotation_euler], 1))
    if any(abs(s - 1) > 1e-6 for s in o.scale):
        t.append("scale" + vec(o.scale))
    if o.type in ("MESH", "CURVE", "FONT", "SURFACE", "META", "CURVES", "VOLUME", "POINTCLOUD", "GREASEPENCIL"):
        t.append("dim" + vec(o.dimensions))
    parts.append(" ".join(t))
    if o.type == "MESH":
        me = o.data
        s = f"{short(len(me.vertices))}v {short(len(me.polygons))}f"
        if deep and o.modifiers:
            tr = eval_tris(o)
            if tr is not None:
                s += f" → {short(tr)} tris"
        if me.users > 1:
            s += f" (shares mesh '{me.name}' ×{me.users})"
        parts.append(s)
    elif o.type == "CURVE":
        c = o.data
        parts.append(f"{len(c.splines)} splines bevel {num(c.bevel_depth)}" + (f" ext {num(c.extrude)}" if c.extrude else ""))
    elif o.type == "LIGHT":
        parts.append(f"{o.data.type} {num(o.data.energy)}W")
    elif o.type == "CAMERA":
        parts.append(f"{num(o.data.lens)}mm" + (" ACTIVE" if bpy.context.scene.camera == o else ""))
    elif o.type == "EMPTY" and o.instance_type == "COLLECTION" and o.instance_collection:
        parts.append(f"instance of '{o.instance_collection.name}'")
    if getattr(o, "modifiers", None) and len(o.modifiers):
        parts.append("mods: " + " > ".join(mod_summary(m) for m in o.modifiers))
    mats = [s.material.name for s in getattr(o, "material_slots", []) if s.material]
    if mats:
        parts.append("mat: " + ",".join(mats))
    flags = []
    if o.hide_get() if o.name in bpy.context.view_layer.objects else False:
        flags.append("hidden")
    if o.hide_render:
        flags.append("norender")
    if o.type == "MESH" and o.display_type in ("WIRE", "BOUNDS"):
        flags.append(o.display_type.lower())
    if flags:
        parts.append("[" + ",".join(flags) + "]")
    return "  ".join(p for p in parts if p)


def scene(args):
    sc = bpy.context.scene
    pat = args.get("filter")
    limit = int(args.get("limit", 200))
    vl = bpy.context.view_layer
    act = vl.objects.active
    hdr = [f"file: {bpy.data.filepath or '(unsaved)'}", f"mode: {bpy.context.mode}", f"frame {sc.frame_current}",
           f"unit: {sc.unit_settings.system.lower()} ×{num(sc.unit_settings.scale_length)}"]
    if act:
        hdr.append(f"active: {act.name}")
    sel = [o.name for o in list(bpy.context.view_layer.objects.selected)]
    if sel:
        hdr.append("selected: " + ",".join(sel[:10]) + ("…" if len(sel) > 10 else ""))
    lines = [" | ".join(hdr)]
    count = [0]

    def emit_obj(o, ind):
        if count[0] >= limit:
            return
        if pat and not fnmatch.fnmatch(o.name, pat) and not any(fnmatch.fnmatch(c.name, pat) for c in o.children_recursive):
            return
        count[0] += 1
        lines.append("  " * ind + obj_line(o, deep=args.get("tris", True)))
        for c in sorted(o.children, key=lambda x: x.name):
            emit_obj(c, ind + 1)

    def emit_coll(c, ind):
        objs = [o for o in c.objects if o.parent is None or o.parent.name not in c.objects]
        if c is not sc.collection or objs:
            lines.append("  " * ind + f"[{c.name}]" + (" (hidden)" if c.hide_viewport else ""))
        for o in sorted(objs, key=lambda x: x.name):
            emit_obj(o, ind + 1)
        for ch in c.children:
            emit_coll(ch, ind + 1)

    emit_coll(sc.collection, 0)
    if count[0] >= limit:
        lines.append(f"… truncated at {limit} objects (use filter/limit)")
    if not bpy.data.objects:
        lines.append("(empty scene)")
    b = world_bounds([o for o in sc.objects if o.type in ("MESH", "CURVE", "FONT") and o.visible_get()])
    if b:
        lines.append(f"scene bounds {vec(b[0])}..{vec(b[1])}")
    return "\n".join(lines)


def inspect(args):
    name = args.get("obj") or args.get("name")
    if not name:
        raise ToolError("give obj")
    o = get_obj(name)
    L = [obj_line(o)]
    L.append(f"loc {vec(o.location)} rot° {vec([math.degrees(a) for a in o.rotation_euler], 2)} scale {vec(o.scale)} parent {o.parent.name if o.parent else '-'}")
    b = world_bounds([o])
    if b:
        L.append(f"world bounds {vec(b[0])}..{vec(b[1])}")
    if o.type == "MESH":
        me = o.data
        ng = sum(1 for p in me.polygons if len(p.vertices) > 4)
        tri = sum(1 for p in me.polygons if len(p.vertices) == 3)
        sm = sum(1 for p in me.polygons if p.use_smooth)
        L.append(f"mesh '{me.name}': {len(me.vertices)}v {len(me.edges)}e {len(me.polygons)}f (tris {tri}, ngons {ng}), smooth faces {sm}/{len(me.polygons)}")
        extra = []
        if me.uv_layers:
            extra.append("uv: " + ",".join(u.name for u in me.uv_layers))
        if o.vertex_groups:
            extra.append("vgroups: " + ",".join(g.name for g in o.vertex_groups[:15]))
        if me.shape_keys:
            extra.append("shapekeys: " + ",".join(k.name for k in me.shape_keys.key_blocks[:15]))
        attrs = [a.name for a in me.attributes if not a.name.startswith((".", "position", "sharp_face"))]
        if attrs:
            extra.append("attrs: " + ",".join(attrs[:15]))
        if extra:
            L.append(" | ".join(extra))
        if args.get("verts") and len(me.vertices) <= 400:
            L.append("verts: " + " ".join(vec(v.co) for v in me.vertices))
    elif o.type == "CURVE":
        c = o.data
        for i, s in enumerate(c.splines[:10]):
            pts = s.bezier_points if s.type == "BEZIER" else s.points
            L.append(f"spline{i} {s.type} {len(pts)}pts cyclic={s.use_cyclic_u}: " + " ".join(vec(p.co[:3]) for p in list(pts)[:20]))
        L.append("curve: " + ", ".join(nondefault_props(c, skip=("splines",))[:20]))
    elif o.type in ("LIGHT", "CAMERA"):
        L.append(o.type.lower() + ": " + ", ".join(nondefault_props(o.data)[:20]))
    elif o.type == "ARMATURE":
        import math as _m
        def tree(b, d):
            pb = o.pose.bones[b.name]
            pose = []
            if any(abs(x) > 1e-4 for x in pb.rotation_euler):
                pose.append("rot " + vec([_m.degrees(x) for x in pb.rotation_euler]))
            if pb.location.length > 1e-5:
                pose.append("loc " + vec(pb.location))
            L.append("  " * d + f"{b.name}  {vec(o.matrix_world @ b.head_local)}→{vec(o.matrix_world @ b.tail_local)}"
                     + ("" if b.use_deform else " (no deform)") + (" connected" if b.use_connect else "") + (f"  pose: {', '.join(pose)}" if pose else ""))
            for c in b.children:
                tree(c, d + 1)
        L.append(f"bones ({len(o.data.bones)}), world head→tail:")
        for b in o.data.bones:
            if b.parent is None:
                tree(b, 1)
        users = [c.name for c in bpy.data.objects if any(m.type == "ARMATURE" and m.object == o for m in getattr(c, "modifiers", []))]
        rigid = [f"{c.name}→{c.parent_bone}" for c in o.children if c.parent_type == "BONE"]
        L.append(f"skinned: {users or '-'} | rigid: {rigid or '-'}")
        ad = o.animation_data
        if ad and ad.action:
            from .rig import fcurves_of
            L.append(f"action {ad.action.name}: {len(fcurves_of(o))} curves, frames {vec(ad.action.frame_range)}")
    for i, m in enumerate(getattr(o, "modifiers", [])):
        if m.type == "NODES" and m.node_group:
            ins = []
            for it in m.node_group.interface.items_tree:
                if getattr(it, "in_out", "") == "INPUT" and it.socket_type != "NodeSocketGeometry":
                    try:
                        v = getattr(m.properties.inputs, it.identifier).value
                    except Exception:
                        v = "?"
                    ins.append(f"{it.name}={val(v)}")
            L.append(f"  mod{i} '{m.name}' NODES <{m.node_group.name}> " + ", ".join(ins))
        else:
            L.append(f"  mod{i} '{m.name}' {m.type}: " + ", ".join(nondefault_props(m)))
    for s in getattr(o, "material_slots", []):
        if s.material:
            mat = s.material
            d = ""
            if mat.node_tree:
                bs = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bs:
                    bits = []
                    for k in ("Base Color", "Metallic", "Roughness", "Emission Strength"):
                        sock = bs.inputs.get(k)
                        if sock and not sock.is_linked:
                            bits.append(f"{k}={val(sock.default_value)}")
                        elif sock:
                            bits.append(f"{k}=<linked>")
                    d = " " + ", ".join(bits)
                d += f" ({len(mat.node_tree.nodes)} nodes)"
            L.append(f"  material '{mat.name}'{d}")
    if o.constraints:
        L.append("constraints: " + ", ".join(f"{c.name}:{c.type}" for c in o.constraints))
    if o.keys():
        L.append("custom: " + ", ".join(f"{k}={val(o[k])}" for k in o.keys()[:10]))
    if o.animation_data and o.animation_data.action:
        L.append(f"action: {o.animation_data.action.name}")
    return "\n".join(L)
