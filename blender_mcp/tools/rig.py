"""Rigging + animation build ops: armature, skin, pose, anim.

Designed for an AI: bones are given as joint points (world coords), chains instead of single bones, .L bones are mirrored
to .R automatically, and cyclic motion is described as a few sine "waves" instead of hundreds of keyframes."""
import bpy, math, re
from mathutils import Vector, Matrix, Euler
from ..util import ToolError, num, vec, get_obj, get_objs, op_override

SIDE = re.compile(r"(.*?)([._-])([LlRr])$")


def flip_name(n):
    m = SIDE.match(n)
    if not m:
        return n
    s = m.group(3)
    return m.group(1) + m.group(2) + {"L": "R", "R": "L", "l": "r", "r": "l"}[s]


def _with_index(name, i):
    """Leg.L, 2 → Leg2.L ; Tail, 2 → Tail2"""
    m = SIDE.match(name)
    return f"{m.group(1)}{i}{m.group(2)}{m.group(3)}" if m else f"{name}{i}"


def _edit(rig):
    """enter armature edit mode (works headless + GUI); returns a context manager-ish pair"""
    bpy.context.view_layer.objects.active = rig
    for o in bpy.context.view_layer.objects.selected:
        o.select_set(False)
    rig.select_set(True)
    with op_override([rig], rig):
        bpy.ops.object.mode_set(mode="EDIT")


def _object_mode(rig):
    with op_override([rig], rig):
        bpy.ops.object.mode_set(mode="OBJECT")


def _expand_bones(spec):
    """bones spec → flat list of {name, head, tail, parent, connect, deform, roll}"""
    out = []
    for b in spec:
        if "chain" in b:
            pts = [Vector(p) for p in b["chain"]]
            if len(pts) < 2:
                raise ToolError(f"bone chain '{b.get('name')}' needs ≥2 points")
            names = b.get("names") or ([b["name"]] if len(pts) == 2 else [_with_index(b["name"], i + 1) for i in range(len(pts) - 1)])
            if len(names) != len(pts) - 1:
                raise ToolError(f"chain '{b.get('name')}': {len(pts) - 1} bones but {len(names)} names")
            par = b.get("parent")
            for i, n in enumerate(names):
                out.append({"name": n, "head": pts[i], "tail": pts[i + 1], "parent": par, "connect": i > 0 or b.get("connect", False),
                            "deform": b.get("deform", True), "roll": b.get("roll", 0),
                            "ik": b.get("ik") if i == len(names) - 1 else None})
                par = n
        else:
            if "head" not in b or "tail" not in b:
                raise ToolError(f"bone '{b.get('name')}' needs head + tail (or chain)")
            out.append({"name": b["name"], "head": Vector(b["head"]), "tail": Vector(b["tail"]), "parent": b.get("parent"),
                        "connect": b.get("connect", False), "deform": b.get("deform", True), "roll": b.get("roll", 0), "ik": b.get("ik")})
    return out


def op_armature(a, ctx):
    """Create (or extend) an armature. bones: [{name, head, tail, parent, connect, deform, roll} | {name|names, chain:[p0,p1,…], parent}].
    Coordinates are world space. symmetric (default true): every *.L bone gets a mirrored *.R twin (x negated)."""
    name = a.get("name", "Rig")
    rig = bpy.data.objects.get(name)
    if rig is None:
        arm = bpy.data.armatures.new(name)
        rig = bpy.data.objects.new(name, arm)
        bpy.context.scene.collection.objects.link(rig) if not bpy.context.collection else bpy.context.collection.objects.link(rig)
    elif rig.type != "ARMATURE":
        raise ToolError(f"'{name}' exists and is a {rig.type}, not an armature")
    arm = rig.data
    arm.display_type = a.get("display", "OCTAHEDRAL").upper()
    rig.show_in_front = True
    bones = _expand_bones(a.get("bones", []))
    if a.get("symmetric", True):
        twins = []
        for b in bones:
            fn = flip_name(b["name"])
            if fn != b["name"] and not any(x["name"] == fn for x in bones):
                m = lambda v: Vector((-v.x, v.y, v.z))
                ik = dict(b["ik"]) if b.get("ik") else None
                if ik:
                    for k in ("target", "pole"):
                        if ik.get(k):
                            ik[k] = flip_name(ik[k])
                twins.append({**b, "name": fn, "head": m(b["head"]), "tail": m(b["tail"]),
                              "parent": flip_name(b["parent"]) if b["parent"] else None, "roll": -b["roll"], "ik": ik})
        bones += twins
    inv = rig.matrix_world.inverted()
    _edit(rig)
    try:
        eb = arm.edit_bones
        for b in bones:
            e = eb.get(b["name"]) or eb.new(b["name"])
            e.head, e.tail = inv @ b["head"], inv @ b["tail"]
            e.roll = math.radians(b["roll"])
            e.use_deform = bool(b["deform"])
        for b in bones:
            if b["parent"]:
                p = eb.get(b["parent"])
                if p is None:
                    raise ToolError(f"bone '{b['name']}': parent '{b['parent']}' not found. Bones: {[x.name for x in eb]}")
                e = eb[b["name"]]
                e.parent = p
                e.use_connect = bool(b["connect"]) and (p.tail - e.head).length < 1e-4
    finally:
        _object_mode(rig)
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
    iks = []
    for b in bones:
        ik = b.get("ik")
        if not ik:
            continue
        pb = rig.pose.bones[b["name"]]
        c = next((c for c in pb.constraints if c.type == "IK"), None) or pb.constraints.new("IK")
        c.target = rig
        if ik.get("target") not in rig.data.bones:
            raise ToolError(f"IK target bone '{ik.get('target')}' not found (create it in the same call, deform false)")
        c.subtarget = ik["target"]
        c.chain_count = int(ik.get("chain", 2))
        if ik.get("pole"):
            c.pole_target = rig; c.pole_subtarget = ik["pole"]
            c.pole_angle = math.radians(float(ik.get("pole_angle", -90)))
        iks.append(f"{b['name']}→{ik['target']}")
    ctx["touched"].add(rig.name)
    ctx["last"] = rig.name
    if iks:
        return (f"armature {rig.name}: {len(arm.bones)} bones, IK {', '.join(iks)} "
                f"({', '.join(b.name for b in arm.bones[:24])}{'…' if len(arm.bones) > 24 else ''})")
    return f"armature {rig.name}: {len(arm.bones)} bones ({', '.join(b.name for b in arm.bones[:24])}{'…' if len(arm.bones) > 24 else ''})"


def _arm_mod_position(o):
    """put the Armature modifier after MIRROR/deformers and before SUBSURF/MULTIRES (smooth after deform)."""
    am = next((m for m in o.modifiers if m.type == "ARMATURE"), None)
    if am is None:
        return
    idx = list(o.modifiers).index(am)
    target = next((i for i, m in enumerate(o.modifiers) if m.type in ("SUBSURF", "MULTIRES", "BEVEL", "WEIGHTED_NORMAL")), None)
    if target is not None and target < idx:
        o.modifiers.move(idx, target)


def op_skin(a, ctx):
    """Bind objects to an armature.
    method auto (default for meshes): automatic (heat) weights + Armature modifier placed before SUBSURF.
    bone NAME: rigid — parent the objects to that bone (eyes, props, hard parts, curves)."""
    rig = get_obj(a["to"], ctx)
    if rig.type != "ARMATURE":
        raise ToolError(f"'{rig.name}' is not an armature")
    objs = get_objs(a.get("obj"), ctx)
    bpy.context.view_layer.update()
    if a.get("bone"):
        bn = a["bone"]
        if bn not in rig.data.bones:
            raise ToolError(f"bone '{bn}' not in {rig.name}: {[b.name for b in rig.data.bones]}")
        for o in objs:
            mw = o.matrix_world.copy()
            o.parent = rig
            o.parent_type = "BONE"
            o.parent_bone = bn
            o.matrix_parent_inverse = Matrix()
            bpy.context.view_layer.update()
            o.matrix_world = mw
            ctx["touched"].add(o.name)
        return f"rigid: {', '.join(o.name for o in objs)} → bone {bn}"
    out = []
    for o in objs:
        if o.type != "MESH":
            raise ToolError(f"auto weights need a mesh; '{o.name}' is {o.type}. Use bone: NAME for rigid parts, or convert")
        for x in bpy.context.view_layer.objects.selected:
            x.select_set(False)
        o.select_set(True); rig.select_set(True)
        bpy.context.view_layer.objects.active = rig
        with op_override([o, rig], rig):
            r = bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        _arm_mod_position(o)
        groups = {g.index: g.name for g in o.vertex_groups}
        counts = {n: 0 for n in groups.values()}
        unweighted = 0
        for v in o.data.vertices:
            ws = [g for g in v.groups if g.weight > 0.01]
            if not ws:
                unweighted += 1
            for g in ws:
                counts[groups[g.group]] += 1
        deform = [b.name for b in rig.data.bones if b.use_deform]
        # with a MIRROR modifier the half mesh only gets one side's groups; the mirror maps them to the other side
        mirrored = any(m.type == "MIRROR" and m.use_mirror_vertex_groups for m in o.modifiers)
        empty = [b for b in deform if counts.get(b, 0) == 0 and not (mirrored and counts.get(flip_name(b), 0) > 0)]
        stack = " > ".join(m.type for m in o.modifiers)
        out.append(f"{o.name}: auto weights {'' if 'FINISHED' in r else str(r)}— {len(o.data.vertices) - unweighted}/{len(o.data.vertices)} verts weighted"
                   + (f", ⚠ {unweighted} UNWEIGHTED (won't move)" if unweighted else "")
                   + (f", bones with no verts: {empty}" if empty else "") + f" [stack: {stack}]")
        ctx["touched"].add(o.name)
    return "\n".join(out)


def _pb(rig, n):
    pb = rig.pose.bones.get(n)
    if pb is None:
        raise ToolError(f"bone '{n}' not in {rig.name}: {[b.name for b in rig.pose.bones]}")
    pb.rotation_mode = "XYZ"
    return pb


def _wloc_to_local(t, v):
    """world-axis offset → the pose bone's local location space (rest orientation, armature unrotated assumed via matrix)."""
    v = Vector(v)
    if isinstance(t, bpy.types.PoseBone):
        R = (t.id_data.matrix_world.to_3x3() @ t.bone.matrix_local.to_3x3()).normalized()
        return R.inverted() @ v
    return v


def _rest_rot(t):
    if isinstance(t, bpy.types.PoseBone):
        return (t.id_data.matrix_world.to_3x3() @ t.bone.matrix_local.to_3x3()).normalized()
    return Matrix.Identity(3)


def _wrot_to_local(t, deg):
    """world-axis rotation (deg XYZ, applied about the world axes at the bone's rest orientation) → bone-local euler deg.
    Rolled arm bones make local axes unpredictable; wrot says 'rotate about world X/Y/Z' instead."""
    B = _rest_rot(t)
    Rw = Euler([math.radians(x) for x in deg]).to_matrix()
    return [math.degrees(x) for x in (B.inverted() @ Rw @ B).to_euler("XYZ")]


def _wrot_vec_to_local(t, deg):
    """for waves: transform a rotation vector (amplitudes) into the bone frame (exact for a single axis)."""
    return list(_rest_rot(t).inverted() @ Vector(deg))


def _norm(t, spec):
    """turn wloc/wrot into loc/rot for this target"""
    if "wloc" in spec or "wrot" in spec:
        spec = dict(spec)
        if "wloc" in spec:
            spec["loc"] = list(_wloc_to_local(t, spec.pop("wloc")))
        if "wrot" in spec:
            spec["rot"] = _wrot_to_local(t, spec.pop("wrot"))
    return spec


def _apply_bone(pb, spec):
    spec = _norm(pb, spec)
    if "rot" in spec:
        pb.rotation_euler = Euler([math.radians(x) for x in spec["rot"]])
    if "loc" in spec:
        pb.location = Vector(spec["loc"])
    if "scale" in spec:
        s = spec["scale"]
        pb.scale = Vector((s, s, s)) if isinstance(s, (int, float)) else Vector(s)


def _mirror_spec(spec):
    m = dict(spec)
    if "rot" in spec:
        x, y, z = spec["rot"]; m["rot"] = [x, -y, -z]
    if "loc" in spec:
        x, y, z = spec["loc"]; m["loc"] = [-x, y, z]
    if "wloc" in spec:
        x, y, z = spec["wloc"]; m["wloc"] = [-x, y, z]
    if "wrot" in spec:
        x, y, z = spec["wrot"]; m["wrot"] = [x, -y, -z]
    return m


def op_pose(a, ctx):
    """Pose bones (local space: rot degrees XYZ, loc, scale). reset true clears every bone first.
    mirror true copies each *.L entry to *.R mirrored. key FRAME inserts keyframes for the posed bones."""
    rig = get_obj(a.get("obj"), ctx)
    if rig.type != "ARMATURE":
        raise ToolError(f"'{rig.name}' is not an armature")
    if a.get("reset"):
        for pb in rig.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.location = (0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
    bones = dict(a.get("bones", {}))
    if a.get("mirror"):
        for n, s in list(bones.items()):
            fn = flip_name(n)
            if fn != n and fn not in bones and fn in rig.pose.bones:
                bones[fn] = _mirror_spec(s)
    bones = {n: _norm(_pb(rig, n), sp) for n, sp in bones.items()}
    for n, s in bones.items():
        _apply_bone(_pb(rig, n), s)
    if "key" in a:
        f = int(a["key"])
        for n, s in bones.items():
            pb = rig.pose.bones[n]
            for k, path in (("rot", "rotation_euler"), ("loc", "location"), ("scale", "scale")):
                if k in s:
                    pb.keyframe_insert(path, frame=f)
    ctx["touched"].add(rig.name)
    return f"posed {len(bones)} bones on {rig.name}" + (f", keyed at frame {a['key']}" if "key" in a else "")


def fcurves_of(idblock):
    ad = idblock.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    try:
        return list(act.fcurves)
    except AttributeError:
        pass
    from bpy_extras import anim_utils
    cb = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot)
    return list(cb.fcurves) if cb else []


CH = {"rot": ("rotation_euler", True), "loc": ("location", False), "scale": ("scale", False)}


def op_anim(a, ctx):
    """Animate an armature's bones or any object's transform.
    keys {frame: {bone|'.': {rot,loc,scale}}} — explicit keyframes ('.' = the object itself).
    waves [{bone, rot|loc|scale: [ax,ay,az] amplitudes, phase 0..1, harmonic n (cycles per loop), offset [..]}]
      — sine motion summed per channel, sampled into smooth keys. A walk cycle is ~10 waves.
    length frames per loop (default 24), start (1), cycle true → seamless loop (Cycles modifier + frame range), fps, mirror (keys: *.L → *.R)."""
    o = get_obj(a.get("obj"), ctx)
    sc = bpy.context.scene
    start = int(a.get("start", 1))
    length = int(a.get("length", 24))
    if a.get("fps"):
        sc.render.fps = int(a["fps"])
    if a.get("clear", True) and o.animation_data and o.animation_data.action:
        o.animation_data.action = None
    targets = {}  # (bone, kind) -> {frame: Vector}

    touched = set()

    def dp(bone, path):
        touched.add(path if bone in (None, ".", "") else f'pose.bones["{bone}"].{path}')

    def tgt(bone):
        if bone in (None, ".", ""):
            o.rotation_mode = "XYZ"
            return o
        if o.type != "ARMATURE":
            raise ToolError(f"'{o.name}' has no bones; use bone '.' for the object")
        return _pb(o, bone)

    def rest(t, kind):
        return {"rot": Vector((0, 0, 0)), "loc": Vector((0, 0, 0)), "scale": Vector((1, 1, 1))}[kind]

    nkeys = 0
    waves = list(a.get("waves", []))
    if a.get("mirror"):
        for w in list(waves):
            fn = flip_name(w.get("bone", ""))
            if fn != w.get("bone") and not any(x.get("bone") == fn for x in waves):
                mw = _mirror_spec(w)
                if "offset" in w and "rot" in w:
                    x, y, z = w["offset"]; mw["offset"] = [x, -y, -z]
                elif "offset" in w and "wrot" in w:
                    x, y, z = w["offset"]; mw["offset"] = [x, -y, -z]
                elif "offset" in w and ("loc" in w or "wloc" in w):
                    x, y, z = w["offset"]; mw["offset"] = [-x, y, z]
                mw["bone"] = fn
                mw["phase"] = (w.get("phase", 0) + 0.5) % 1.0 if w.get("antiphase", True) else w.get("phase", 0)
                waves.append(mw)
    if waves:
        frames = list(range(start, start + length + 1, max(1, length // 16)))
        if frames[-1] != start + length:
            frames.append(start + length)
        acc = {}
        for w in waves:
            bone = w.get("bone", ".")
            if "wloc" in w:
                w = dict(w)
                t_ = tgt(bone)
                w["loc"] = list(_wloc_to_local(t_, w.pop("wloc")))
                if "offset" in w:
                    w["offset"] = list(_wloc_to_local(t_, w["offset"]))
            if "wrot" in w:
                w = dict(w)
                t_ = tgt(bone)
                w["rot"] = _wrot_vec_to_local(t_, w.pop("wrot"))
                if "offset" in w:
                    w["offset"] = _wrot_vec_to_local(t_, w["offset"])
            for kind in ("rot", "loc", "scale"):
                if kind not in w:
                    continue
                amp = Vector(w[kind])
                off = Vector(w.get("offset", (0, 0, 0))) if kind != "scale" else Vector(w.get("offset", (0, 0, 0)))
                h, ph = float(w.get("harmonic", 1)), float(w.get("phase", 0))
                key = (bone, kind)
                if key not in acc:
                    acc[key] = {f: rest(None, kind).copy() for f in frames}
                for f in frames:
                    s = math.sin(2 * math.pi * (h * (f - start) / length + ph))
                    acc[key][f] += amp * s + off
        for (bone, kind), fv in acc.items():
            t = tgt(bone)
            path, deg = CH[kind]
            dp(bone, path)
            for f, v in fv.items():
                setattr(t, path, [math.radians(x) for x in v] if deg else list(v))
                t.keyframe_insert(path, frame=f)
                nkeys += 1
    keys = {}
    for k, v in (a.get("keys") or {}).items():
        keys.setdefault(int(k), {}).update(v)
    if a.get("mirror"):
        shift = int(a.get("mirror_shift", 0))
        mk = {}
        for f, bones in keys.items():
            for n, sp in bones.items():
                fn = flip_name(n)
                if fn != n and not any(fn in b for b in keys.values()):
                    g = start + ((f - start + shift) % length) if shift else f
                    mk.setdefault(g, {})[fn] = _mirror_spec(sp)
        for g, bones in mk.items():
            keys.setdefault(g, {}).update(bones)
    cyc = a.get("cycle", bool(waves))
    if cyc and keys:  # close the loop: each channel's first key is repeated one period later
        first = {}
        for f in sorted(keys):
            for n, sp in keys[f].items():
                first.setdefault(n, (f, sp))
        for n, (f, sp) in first.items():
            if f == start:
                keys.setdefault(start + length, {}).setdefault(n, sp)
    for f, bones in sorted(keys.items()):
        for bone, spec in bones.items():
            t = tgt(bone)
            spec = _norm(t, spec)
            for kind in ("rot", "loc", "scale"):
                if kind in spec:
                    path, deg = CH[kind]
                    v = spec[kind]
                    if kind == "scale" and isinstance(v, (int, float)):
                        v = [v] * 3
                    setattr(t, path, [math.radians(x) for x in v] if deg else list(v))
                    t.keyframe_insert(path, frame=f)
                    dp(bone, path)
                    nkeys += 1
    fcs = [fc for fc in fcurves_of(o) if fc.data_path in touched]
    interp = str(a.get("interpolation", "BEZIER")).upper()
    for fc in fcs:
        for kp in fc.keyframe_points:
            kp.interpolation = interp
        if a.get("cycle", bool(waves)):
            if not any(m.type == "CYCLES" for m in fc.modifiers):
                fc.modifiers.new("CYCLES")
        fc.update()
    end = start + length - (1 if a.get("cycle", bool(waves)) else 0)
    if keys and not waves and not a.get("cycle"):
        end = max(end, max(keys))
    if a.get("clear", True):
        sc.frame_start, sc.frame_end = start, end
    else:
        sc.frame_start, sc.frame_end = min(sc.frame_start, start), max(sc.frame_end, end)
    end = sc.frame_end
    sc.frame_set(start)
    ctx["touched"].add(o.name)
    return (f"animated {o.name}: {nkeys} keys on {len(fcs)} curves, frames {start}-{end} @ {sc.render.fps} fps"
            + (" (looping)" if a.get("cycle", bool(waves)) else "") + ". Check it with look {frames:[…]}.")


OPS = {"armature": op_armature, "skin": op_skin, "pose": op_pose, "anim": op_anim}
