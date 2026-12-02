"""api: live introspection of THIS Blender's API, so names/params are never guessed from stale training data."""
import bpy, re
from ..util import ToolError, suggest, val


def _prop_line(p):
    t = p.type.lower()
    extra = ""
    if p.type == "ENUM":
        items = [e.identifier for e in p.enum_items]
        extra = " {" + "|".join(items[:24]) + ("|…" if len(items) > 24 else "") + "}"
        if p.is_enum_flag:
            extra = " set" + extra
    elif p.type == "POINTER":
        t = "→" + p.fixed_type.bl_rna.identifier
    elif p.type == "COLLECTION":
        t = "[" + p.fixed_type.bl_rna.identifier + "]"
    elif p.type in ("FLOAT", "INT"):
        if getattr(p, "array_length", 0):
            t += f"[{p.array_length}]"
        rng = ""
        try:
            if p.hard_min > -1e30 or p.hard_max < 1e30:
                rng = f" {val(p.hard_min)}..{val(p.hard_max)}"
        except Exception:
            pass
        extra = rng
        if p.subtype not in ("NONE", "UNSIGNED"):
            extra += f" ({p.subtype.lower()}{', deg at MCP' if p.subtype in ('ANGLE','EULER') else ''})"
    ro = " ro" if p.is_readonly else ""
    d = (p.description or "").split(".")[0][:90]
    return f"{p.identifier}: {t}{extra}{ro} — {d}"


def _struct(name):
    t = getattr(bpy.types, name, None)
    if t is None:
        cands = [n for n in dir(bpy.types) if not n.startswith("_")]
        raise ToolError(f"no type '{name}'. close: {suggest(name, cands, 6)}")
    rna = t.bl_rna
    lines = [f"{rna.identifier}" + (f" ({rna.base.identifier})" if rna.base else "") + f": {rna.description}"]
    base_props = {p.identifier for p in rna.base.properties} if rna.base else set()
    for p in rna.properties:
        if p.identifier == "rna_type" or (p.identifier in base_props and rna.base.identifier not in ("ID",)):
            continue
        lines.append("  " + _prop_line(p))
    fns = [f.identifier for f in rna.functions]
    if fns:
        lines.append("  functions: " + ", ".join(fns[:40]))
    return "\n".join(lines)


def _node(name):
    kinds = {"Geometry": "GeometryNodeTree", "Shader": "ShaderNodeTree", "Function": "GeometryNodeTree",
             "Node": "ShaderNodeTree", "Compositor": "CompositorNodeTree"}
    tree_t = "GeometryNodeTree" if name.startswith(("GeometryNode", "FunctionNode")) else \
             "CompositorNodeTree" if name.startswith("CompositorNode") else "ShaderNodeTree"
    ng = bpy.data.node_groups.new("_mcp_probe", tree_t)
    try:
        try:
            n = ng.nodes.new(name)
        except RuntimeError:
            cands = [t for t in dir(bpy.types) if t.startswith(("GeometryNode", "ShaderNode", "FunctionNode", "CompositorNode"))]
            raise ToolError(f"no node '{name}'. close: {suggest(name, cands, 8)}")
        L = [f"{name} ({n.bl_label}): {n.bl_description or ''}".strip()]
        own = [p for p in n.bl_rna.properties if p.identifier not in {q.identifier for q in bpy.types.Node.bl_rna.properties}]
        if own:
            L.append("  props: " + "; ".join(_prop_line(p) for p in own))
        def sock(s):
            dv = ""
            if hasattr(s, "default_value"):
                try:
                    dv = "=" + val(s.default_value)
                except Exception:
                    pass
            return f"{s.name}" + (f"[{s.identifier}]" if s.identifier != s.name else "") + f":{s.type.lower()}{dv}"
        L.append("  in:  " + ", ".join(sock(s) for s in n.inputs if s.enabled))
        L.append("  out: " + ", ".join(sock(s) for s in n.outputs if s.enabled))
        return "\n".join(L)
    finally:
        bpy.data.node_groups.remove(ng)


def _op(path):
    cat, _, nm = path.partition(".")
    try:
        op = getattr(getattr(bpy.ops, cat), nm)
        rna = op.get_rna_type()
    except Exception:
        raise ToolError(f"no operator bpy.ops.{path}")
    L = [f"bpy.ops.{path}: {rna.description}"]
    for p in rna.properties:
        if p.identifier != "rna_type":
            L.append("  " + _prop_line(p))
    return "\n".join(L)


def _search(q, limit=30):
    q = q.lower()
    words = q.split()
    hits = []
    for cat in dir(bpy.ops):
        if cat.startswith("_"):
            continue
        for nm in dir(getattr(bpy.ops, cat)):
            if nm.startswith("_"):
                continue
            full = f"{cat}.{nm}"
            hay = full.lower().replace("_", " ")
            if all(w in hay for w in words):
                hits.append(("op", full))
    for t in dir(bpy.types):
        hay = re.sub(r"(?<!^)(?=[A-Z])", " ", t).lower()
        if all(w in hay for w in words):
            kind = "node" if t.startswith(("GeometryNode", "ShaderNode", "FunctionNode", "CompositorNode")) else \
                   "modifier" if t.endswith("Modifier") else "type"
            hits.append((kind, t))
    order = {"modifier": 0, "node": 1, "op": 2, "type": 3}
    hits.sort(key=lambda h: (order[h[0]], len(h[1])))
    out = [f"{k}: {n}" for k, n in hits[:limit]]
    return ("\n".join(out) + (f"\n… {len(hits) - limit} more" if len(hits) > limit else "")) if out else f"nothing matches '{q}'"


def api(args):
    if args.get("type"):
        return _struct(args["type"])
    if args.get("node"):
        return _node(args["node"])
    if args.get("operator"):
        return _op(args["operator"].removeprefix("bpy.ops."))
    if args.get("search"):
        return _search(args["search"], int(args.get("limit", 30)))
    if args.get("modifiers"):
        return "modifier types: " + ", ".join(e.identifier for e in bpy.types.Modifier.bl_rna.properties["type"].enum_items)
    return f"Blender {bpy.app.version_string}. Use one of: search, type (e.g. BevelModifier), node (e.g. GeometryNodeMeshToCurve), operator (e.g. mesh.loopcut_slide), modifiers:true"
