"""nodes: build/read any node tree (material, world, geometry nodes, node groups) from a compact description."""
import bpy, re
from ..util import ToolError, val, err_unknown, get_obj, coerce_color, set_prop, ID_COLLECTIONS


def _tree(spec, args):
    kind, _, name = spec.partition(":")
    kind = kind.lower()
    if kind in ("material", "mat"):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        try:
            m.use_nodes = True
        except Exception:
            pass
        return m.node_tree, f"material '{m.name}'"
    if kind == "world":
        w = bpy.context.scene.world or bpy.data.worlds.new("World")
        bpy.context.scene.world = w
        try:
            w.use_nodes = True
        except Exception:
            pass
        return w.node_tree, "world"
    if kind in ("geo", "gn", "geometry"):
        o = get_obj(name)
        modname = args.get("modifier", "GeometryNodes")
        md = o.modifiers.get(modname)
        if md is None:
            md = o.modifiers.new(modname, "NODES")
        if md.node_group is None:
            gname = args.get("group") or f"{o.name}_GN"
            ng = bpy.data.node_groups.get(gname) or _new_geo_group(gname)
            md.node_group = ng
        return md.node_group, f"geometry nodes '{md.node_group.name}' on {o.name}.{md.name}"
    if kind == "group":
        ng = bpy.data.node_groups.get(name)
        if ng is None:
            t = {"geo": "GeometryNodeTree", "geometry": "GeometryNodeTree", "shader": "ShaderNodeTree",
                 "compositor": "CompositorNodeTree"}.get(str(args.get("group_type", "geometry")).lower(), "GeometryNodeTree")
            ng = _new_geo_group(name) if t == "GeometryNodeTree" else bpy.data.node_groups.new(name, t)
        return ng, f"node group '{ng.name}'"
    raise ToolError("tree must be material:NAME | world | geo:OBJECT | group:NAME")


def _new_geo_group(name):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-400, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (400, 0)
    ng.links.new(gi.outputs[0], go.inputs[0])
    try:
        ng.is_modifier = True
    except Exception:
        pass
    return ng


SOCK_TYPES = {"float": "NodeSocketFloat", "int": "NodeSocketInt", "bool": "NodeSocketBool", "vector": "NodeSocketVector",
              "color": "NodeSocketColor", "geometry": "NodeSocketGeometry", "object": "NodeSocketObject",
              "material": "NodeSocketMaterial", "collection": "NodeSocketCollection", "string": "NodeSocketString",
              "rotation": "NodeSocketRotation", "image": "NodeSocketImage", "shader": "NodeSocketShader", "menu": "NodeSocketMenu"}


def _find_sock(node, key, out):
    socks = node.outputs if out else node.inputs
    live = [s for s in socks if s.enabled and not getattr(s, "hide", False)] or list(socks)
    if isinstance(key, int) or (isinstance(key, str) and key.isdigit()):
        i = int(key)
        if i >= len(live):
            raise ToolError(f"{node.name} has {len(live)} {'outputs' if out else 'inputs'}")
        return live[i]
    for s in live:
        if s.identifier == key:
            return s
    m = [s for s in live if s.name == key] or [s for s in live if s.name.lower() == str(key).lower()]
    if m:
        return m[0]
    m = [s for s in socks if s.name == key or s.identifier == key]
    if m:
        return m[0]
    raise err_unknown(f"{'output' if out else 'input'} on {node.name} ({node.bl_idname})", key,
                      [f"{s.name}" + (f"[{s.identifier}]" if s.name != s.identifier else "") for s in live])


def _set_sock(s, v):
    if s.type in ("RGBA",):
        s.default_value = coerce_color(v, 4)
    elif s.type == "OBJECT":
        s.default_value = bpy.data.objects[v]
    elif s.type == "MATERIAL":
        s.default_value = bpy.data.materials[v]
    elif s.type == "COLLECTION":
        s.default_value = bpy.data.collections[v]
    elif s.type == "IMAGE":
        s.default_value = bpy.data.images[v]
    elif s.type == "MENU" and isinstance(v, str):
        s.default_value = v
    elif s.type in ("VECTOR", "ROTATION") and isinstance(v, (int, float)):
        s.default_value = (v, v, v)
    else:
        s.default_value = v


def _side(nt, txt):
    """'Group Input.Geometry' / 'Math.001.Value' / 'noise' -> (node_name, socket or None), resolved against real node names."""
    txt = txt.strip()
    if txt in nt.nodes:
        return txt, None
    parts = txt.split(".")
    for i in range(len(parts) - 1, 0, -1):
        head, tail = ".".join(parts[:i]), ".".join(parts[i:])
        if head in nt.nodes:
            return head, tail
    return parts[0], (".".join(parts[1:]) or None)


def parse_link(nt, spec):
    if "->" not in spec:
        raise ToolError(f"link '{spec}': use 'node.Output -> node.Input' (socket optional = first)")
    a, b = spec.split("->", 1)
    return (*_side(nt, a), *_side(nt, b))


def _layout(nt, new_nodes):
    """Place new nodes in columns by link depth (left→right), unless they were given explicit positions."""
    if not new_nodes:
        return
    if all(n in new_nodes or n.type in ("BSDF_PRINCIPLED", "BACKGROUND", "OUTPUT_MATERIAL", "OUTPUT_WORLD", "GROUP_INPUT", "GROUP_OUTPUT") for n in nt.nodes):
        from .tidy import place  # the whole tree is ours: lay it out properly
        place(nt)
        return
    depth = {n: 0 for n in nt.nodes}
    for _ in range(len(nt.nodes)):
        changed = False
        for l in nt.links:
            if depth[l.to_node] < depth[l.from_node] + 1:
                depth[l.to_node] = depth[l.from_node] + 1; changed = True
        if not changed:
            break
    cols = {}
    for n in nt.nodes:
        cols.setdefault(depth[n], []).append(n)
    for d, ns in cols.items():
        for j, n in enumerate(ns):
            if n in new_nodes:
                n.location = (d * 260 - 400, -j * 220 + 100)


def dump(nt):
    L = []
    for n in nt.nodes:
        bits = []
        for s in n.inputs:
            if not s.enabled or s.is_linked or not hasattr(s, "default_value"):
                continue
            try:
                dv = s.default_value
                # skip values that equal the node's pristine default to keep output short
                bits.append(f"{s.name}={val(dv)}")
            except Exception:
                pass
        props = []
        for p in n.bl_rna.properties:
            if p.identifier in {q.identifier for q in bpy.types.Node.bl_rna.properties} or p.type in ("COLLECTION",):
                continue
            try:
                v = getattr(n, p.identifier)
            except Exception:
                continue
            if p.type == "POINTER":
                if isinstance(v, bpy.types.ID):
                    props.append(f"{p.identifier}=<{v.name}>")
                continue
            props.append(f"{p.identifier}={val(v)}")
        L.append(f"  {n.name} [{n.bl_idname}]" + (f" {{{', '.join(props[:6])}}}" if props else "") + (f" in: {', '.join(bits[:10])}" if bits else ""))
    for l in nt.links:
        L.append(f"  {l.from_node.name}.{l.from_socket.name} -> {l.to_node.name}.{l.to_socket.name}" + ("" if l.is_valid else " (INVALID)"))
    if hasattr(nt, "interface"):
        items = [f"{'in' if it.in_out == 'INPUT' else 'out'} {it.name}:{it.socket_type.replace('NodeSocket', '').lower()}"
                 for it in nt.interface.items_tree if getattr(it, "item_type", "") == "SOCKET"]
        if items:
            L.insert(0, "  interface: " + ", ".join(items))
    return "\n".join(L)


def nodes(args):
    nt, label = _tree(args.get("tree", ""), args)
    out = []
    if args.get("clear"):
        keep = ("OUTPUT_MATERIAL", "OUTPUT_WORLD", "GROUP_INPUT", "GROUP_OUTPUT")
        for n in list(nt.nodes):
            if n.type not in keep:
                nt.nodes.remove(n)
        for l in list(nt.links):
            nt.links.remove(l)
        out.append("cleared (kept output/group IO nodes)")
    for it in args.get("interface", []):
        st = SOCK_TYPES.get(str(it.get("type", "float")).lower(), it.get("type"))
        io = "OUTPUT" if it.get("out") else "INPUT"
        ex = next((x for x in nt.interface.items_tree if getattr(x, "name", None) == it["name"] and getattr(x, "in_out", None) == io), None)
        s = ex or nt.interface.new_socket(it["name"], in_out=io, socket_type=st)
        for k in ("default_value", "min_value", "max_value"):
            short = k.split("_")[0]
            if short in it or k in it:
                v = it.get(short, it.get(k))
                setattr(s, k, coerce_color(v, 4) if st == "NodeSocketColor" and k == "default_value" else v)
        out.append(f"{'reuse' if ex else 'add'} {io.lower()} socket {it['name']}:{st.replace('NodeSocket', '')}")
        if io == "INPUT" and ("default" in it or "default_value" in it):
            # existing modifiers keep their own input values: push the new default into them
            for o in bpy.data.objects:
                for md in getattr(o, "modifiers", []):
                    if md.type == "NODES" and md.node_group == nt:
                        try:
                            getattr(md.properties.inputs, s.identifier).value = s.default_value
                        except Exception:
                            pass
    new_nodes = []
    for nid, spec in (args.get("nodes") or {}).items():
        if isinstance(spec, str):
            spec = {"type": spec}
        n = nt.nodes.get(nid)
        if n is None:
            if "type" not in spec:
                raise err_unknown("node", nid, [x.name for x in nt.nodes])
            try:
                n = nt.nodes.new(spec["type"])
            except RuntimeError:
                raise ToolError(f"cannot create node type '{spec['type']}' in {nt.bl_idname}; use api search to find the idname")
            n.name = nid
            n.label = spec.get("label", "")
            new_nodes.append(n)
            if "at" in spec:
                n.location = spec["at"]
        for k, v in (spec.get("props") or {}).items():
            if k == "node_tree" and isinstance(v, str):
                n.node_tree = bpy.data.node_groups[v]
            elif k in ("image",) and isinstance(v, str):
                n.image = bpy.data.images.get(v) or bpy.data.images.load(v)
            else:
                set_prop(n, k, v)
        for k, v in (spec.get("in") or spec.get("inputs") or {}).items():
            _set_sock(_find_sock(n, k, False), v)
        if "ramp" in spec:  # colour ramp stops: [[pos, colour], ...] (+ optional "interpolation")
            cr = getattr(n, "color_ramp", None) or getattr(getattr(n, "data", None), "color_ramp", None)
            if cr is None:
                raise ToolError(f"{n.name} has no color ramp")
            stops = spec["ramp"]
            els = cr.elements
            while len(els) > len(stops):
                els.remove(els[-1])
            while len(els) < len(stops):
                els.new(1.0)
            for el, (pos, col) in zip(els, sorted(stops, key=lambda x: x[0])):
                el.position = float(pos)
                el.color = coerce_color(col, 4) if not isinstance(col, (int, float)) else (col, col, col, 1)
            if spec.get("interpolation"):
                cr.interpolation = spec["interpolation"].upper()
        out.append(f"{'new' if n in new_nodes else 'set'} {n.name} [{n.bl_idname}]")
    for rm in args.get("remove", []):
        n = nt.nodes.get(rm)
        if n:
            nt.nodes.remove(n)
    for spec in args.get("links", []):
        a, asock, b, bsock = parse_link(nt, spec)
        na, nb = nt.nodes.get(a), nt.nodes.get(b)
        if na is None:
            raise err_unknown("node", a, [x.name for x in nt.nodes])
        if nb is None:
            raise err_unknown("node", b, [x.name for x in nt.nodes])
        so = _find_sock(na, asock if asock is not None else 0, True)
        si = _find_sock(nb, bsock if bsock is not None else 0, False)
        l = nt.links.new(so, si)
        if not l.is_valid:
            out.append(f"⚠ link {spec} is invalid (type mismatch?)")
    for spec in args.get("unlink", []):
        a, asock, b, bsock = parse_link(nt, spec)
        for l in list(nt.links):
            if l.from_node.name == a and l.to_node.name == b and (asock is None or l.from_socket.name == asock) and (bsock is None or l.to_socket.name == bsock):
                nt.links.remove(l)
    fixed = {k for k, v in (args.get("nodes") or {}).items() if isinstance(v, dict) and "at" in v}
    if not fixed:
        _layout(nt, new_nodes)
    if args.get("links") or args.get("nodes"):
        out.append(f"{len(args.get('links', []))} links")
    warn = []
    if nt.bl_idname == "GeometryNodeTree":
        for o in bpy.data.objects:
            for md in getattr(o, "modifiers", []):
                if md.type == "NODES" and md.node_group == nt:
                    for w in getattr(md, "node_warnings", []):
                        warn.append(f"⚠ {o.name}: {w.message}")
    res = f"{label}: " + "; ".join(out) if out else label
    if args.get("read", not out) or args.get("show"):
        res += "\n" + dump(nt)
    if warn:
        res += "\n" + "\n".join(warn[:10])
    return res
