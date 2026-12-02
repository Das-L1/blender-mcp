"""Shared helpers: compact formatting, name resolution with suggestions, generic RNA property setting."""
import bpy, difflib, math, re
from mathutils import Vector, Color


class ToolError(Exception):
    """An error meant for the AI: message should say what went wrong and what to try instead."""


# ------------------------------------------------------------------ formatting (token-lean)
def num(x, nd=3):
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, int):
        return str(x)
    s = f"{x:.{nd}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "", "-") else s


def vec(v, nd=3):
    return "(" + ", ".join(num(float(x), nd) for x in v) + ")"


def short(n):
    return f"{n/1000:.1f}k" if n >= 10000 else str(n)


def val(v):
    """Format any RNA value compactly."""
    if isinstance(v, float):
        return num(v)
    if isinstance(v, (bool, int, str)):
        return repr(v) if isinstance(v, str) else str(v)
    if isinstance(v, bpy.types.ID):
        return f"<{v.name}>"
    if v is None:
        return "None"
    try:
        seq = list(v)
        if seq and all(isinstance(x, (int, float)) for x in seq):
            return vec(seq)
        if isinstance(v, set):
            return "{" + ",".join(sorted(v)) + "}"
        return "[" + ", ".join(val(x) for x in seq[:8]) + (", …" if len(seq) > 8 else "") + "]"
    except TypeError:
        return type(v).__name__


def suggest(name, options, n=4):
    options = list(options)
    m = difflib.get_close_matches(str(name), options, n, 0.45)
    if not m:
        low = str(name).lower()
        m = [o for o in options if low in str(o).lower()][:n]
    return m


def err_unknown(kind, name, options):
    s = suggest(name, options)
    opts = list(options)
    tail = f" Did you mean: {', '.join(map(str, s))}?" if s else (
        f" Available: {', '.join(map(str, opts[:25]))}{' …' if len(opts) > 25 else ''}" if opts else "")
    return ToolError(f"unknown {kind} '{name}'.{tail}")


# ------------------------------------------------------------------ lookups
def get_obj(name, ctx=None):
    if isinstance(name, bpy.types.Object):
        return name
    if name in (None, "", "$", "$last") and ctx is not None and ctx.get("last"):
        return bpy.data.objects[ctx["last"]]
    if name in ("@active",):
        o = bpy.context.view_layer.objects.active
        if not o:
            raise ToolError("no active object")
        return o
    o = bpy.data.objects.get(name)
    if o is None:
        raise err_unknown("object", name, bpy.data.objects.keys())
    return o


def get_objs(names, ctx=None):
    if names is None:
        return []
    if isinstance(names, str):
        names = [names]
    out = []
    for n in names:
        if n == "@selected":
            out += list(bpy.context.view_layer.objects.selected)
        elif isinstance(n, str) and ("*" in n or "?" in n):
            import fnmatch
            r = [o for o in bpy.data.objects if fnmatch.fnmatch(o.name, n)]
            if not r:
                raise ToolError(f"pattern '{n}' matched no objects")
            out += r
        else:
            out.append(get_obj(n, ctx))
    seen = set()
    return [o for o in out if not (o.name in seen or seen.add(o.name))]


ID_COLLECTIONS = {
    "Object": "objects", "Material": "materials", "Mesh": "meshes", "Curve": "curves", "Collection": "collections",
    "Image": "images", "Texture": "textures", "NodeTree": "node_groups", "GeometryNodeTree": "node_groups",
    "ShaderNodeTree": "node_groups", "World": "worlds", "Camera": "cameras", "Light": "lights", "Text": "texts",
    "Armature": "armatures", "Action": "actions", "VectorFont": "fonts", "Scene": "scenes",
}


def get_id(spec):
    """'materials:Red' / 'scene' / 'world' / 'objects:Body' -> ID."""
    if spec == "scene":
        return bpy.context.scene
    if spec == "world":
        w = bpy.context.scene.world
        if w is None:
            w = bpy.context.scene.world = bpy.data.worlds.new("World")
        return w
    if ":" not in spec:
        return get_obj(spec)
    coll, name = spec.split(":", 1)
    c = getattr(bpy.data, coll, None)
    if c is None:
        raise err_unknown("bpy.data collection", coll, [k for k in dir(bpy.data) if not k.startswith("_")])
    x = c.get(name)
    if x is None:
        raise err_unknown(coll[:-1], name, c.keys())
    return x


def hexcolor(s):
    s = s.lstrip("#")
    if len(s) in (3, 4):
        s = "".join(ch * 2 for ch in s)
    vals = [int(s[i:i + 2], 16) / 255 for i in range(0, len(s), 2)]
    # sRGB -> linear, Blender colour props are linear
    lin = [((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in vals[:3]]
    return lin + vals[3:]


def coerce_color(v, size):
    if isinstance(v, str):
        v = hexcolor(v)
    v = list(v)
    if size == 4 and len(v) == 3:
        v.append(1.0)
    return v[:size]


# ------------------------------------------------------------------ generic property setting
def _rna_props(target):
    return {p.identifier: p for p in target.bl_rna.properties if p.identifier != "rna_type"}


def set_prop(target, key, value):
    """Set target.<key> = value with coercion: enums case-insensitive, IDs by name, hex colours, scalars to vectors."""
    props = _rna_props(target)
    if key not in props:
        raise err_unknown(f"property on {target.bl_rna.identifier}", key, props.keys())
    p = props[key]
    if p.is_readonly and p.type != "POINTER":
        raise ToolError(f"{target.bl_rna.identifier}.{key} is read-only")
    if p.type == "ENUM":
        items = [e.identifier for e in p.enum_items] if len(p.enum_items) else None
        def fix(x):
            if items is None:
                return x
            if x in items:
                return x
            for it in items:
                if it.lower() == str(x).lower() or it.lower().replace("_", "") == str(x).lower().replace("_", "").replace(" ", ""):
                    return it
            raise err_unknown(f"value for {key}", x, items)
        value = {fix(x) for x in (value if isinstance(value, (list, set, tuple)) else [value])} if p.is_enum_flag else fix(value)
    elif p.type == "POINTER":
        if isinstance(value, str):
            ft = p.fixed_type.bl_rna.identifier
            coll = ID_COLLECTIONS.get(ft)
            if coll is None:
                raise ToolError(f"{key} expects a {ft}; set it via python")
            got = getattr(bpy.data, coll).get(value)
            if got is None:
                raise err_unknown(ft.lower(), value, getattr(bpy.data, coll).keys())
            value = got
    elif p.type in ("FLOAT", "INT", "BOOLEAN"):
        n = p.array_length
        if n:
            if p.subtype in ("COLOR", "COLOR_GAMMA") or isinstance(value, str):
                value = coerce_color(value, n)
            elif isinstance(value, (int, float)):
                value = [value] * n
        elif p.type == "INT" and isinstance(value, float):
            value = int(round(value))
        if p.type == "FLOAT" and p.subtype in ("ANGLE", "EULER"):  # angles are degrees at the API surface
            value = [math.radians(x) for x in value] if n else math.radians(value)
    setattr(target, key, value)


def resolve_path(root, path):
    """Return (parent, attr) for 'data.bevel_depth' / 'modifiers["Bevel"].width' relative to root."""
    m = re.match(r"^(.*?)(?:\.([A-Za-z_]\w*))$", "." + path if not path.startswith((".", "[")) else path)
    if not m:
        raise ToolError(f"bad path '{path}'")
    head, attr = m.group(1), m.group(2)
    head = head.lstrip(".")
    parent = root
    if head:
        try:
            parent = root.path_resolve(head)
        except ValueError:
            raise ToolError(f"cannot resolve '{head}' on {root.name if hasattr(root, 'name') else root}")
    return parent, attr


ROT_KEYS = {"rotation_euler", "rot"}


def apply_props(target, props):
    out = []
    for k, v in props.items():
        if k in ("rot", "rotation", "rotation_euler") and isinstance(target, bpy.types.Object):
            target.rotation_euler = [math.radians(a) for a in (v if isinstance(v, (list, tuple)) else [0, 0, v])]
            out.append(f"rot={vec(v)}°")
            continue
        parent, attr = resolve_path(target, k) if ("." in k or "[" in k) else (target, k)
        set_prop(parent, attr, v)
        out.append(f"{k}={val(getattr(parent, attr))}")
    return out


def nondefault_props(s, skip=()):
    """List of 'name=value' for RNA props that differ from their default (compact inspection)."""
    out = []
    for p in s.bl_rna.properties:
        k = p.identifier
        if k in ("rna_type", "name", "type", "persistent_uid", "is_override_data", "is_active") or k in skip:
            continue
        if k.startswith(("show_", "open_", "is_", "bl_")):
            continue
        try:
            v = getattr(s, k)
        except Exception:
            continue
        if p.type == "POINTER":
            if isinstance(v, bpy.types.ID):
                out.append(f"{k}=<{v.name}>")
            continue
        if p.type == "COLLECTION" or p.type == "STRING" and not v:
            continue
        try:
            if p.type == "ENUM":
                d = p.default_flag if p.is_enum_flag else p.default
            elif getattr(p, "array_length", 0):
                d = tuple(p.default_array)
                v2 = tuple(v)
                if all(abs(a - b) < 1e-6 for a, b in zip(d, v2)):
                    continue
                out.append(f"{k}={val(v2)}")
                continue
            else:
                d = p.default
            if isinstance(v, float) and abs(v - d) < 1e-6 or v == d:
                continue
            if p.type == "FLOAT" and p.subtype == "ANGLE":
                out.append(f"{k}={num(math.degrees(v), 2)}°")
                continue
        except Exception:
            pass
        out.append(f"{k}={val(v)}")
    return out


def world_bounds(objs):
    """World-space AABB of evaluated objects -> (min, max) Vectors, or None."""
    dg = bpy.context.evaluated_depsgraph_get()
    mn = Vector((1e18,) * 3)
    mx = Vector((-1e18,) * 3)
    any_ = False
    for o in objs:
        oe = o.evaluated_get(dg)
        if o.type in ("EMPTY", "LIGHT", "CAMERA"):
            pts = [o.matrix_world.translation]
        elif o.type == "MESH":
            pts = [oe.matrix_world @ Vector(c) for c in oe.bound_box]
        else:  # curve/text/etc: bound_box is unreliable, measure the evaluated geometry
            try:
                me = oe.to_mesh()
                mw = oe.matrix_world
                pts = [mw @ v.co for v in me.vertices] or [mw.translation]
                oe.to_mesh_clear()
            except RuntimeError:
                pts = [oe.matrix_world @ Vector(c) for c in oe.bound_box]
        for p in pts:
            any_ = True
            for i in range(3):
                mn[i] = min(mn[i], p[i]); mx[i] = max(mx[i], p[i])
    # geometry-node / particle instances spawned by these objects
    names = {o.name for o in objs}
    for inst in dg.object_instances:
        if inst.is_instance and inst.parent and inst.parent.original.name in names:
            for c in inst.object.bound_box:
                p = inst.matrix_world @ Vector(c)
                any_ = True
                for i in range(3):
                    mn[i] = min(mn[i], p[i]); mx[i] = max(mx[i], p[i])
    return (mn, mx) if any_ else None


def undo_push(msg):
    if bpy.app.background:
        return
    try:
        bpy.ops.ed.undo_push(message=("AI: " + msg)[:60])
    except Exception:
        pass


def gui_context():
    """(window, area, region) of the first 3D viewport, or None in background mode."""
    wm = bpy.context.window_manager
    for w in getattr(wm, "windows", []):
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                r = next((r for r in a.regions if r.type == "WINDOW"), None)
                return w, a, r
    return None


def op_override(objs=None, active=None):
    """Context override for bpy.ops object operators (works in GUI + background)."""
    kw = {}
    g = gui_context()
    if g:
        kw.update(window=g[0], area=g[1], region=g[2])
    if objs is not None:
        kw.update(selected_objects=objs, selected_editable_objects=objs)
    if active is not None:
        kw.update(object=active, active_object=active)
    return bpy.context.temp_override(**kw)
