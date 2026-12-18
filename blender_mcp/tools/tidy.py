"""cleanup: leave a file a person enjoys opening — readable node trees, sorted collections. Never changes the look.

Objects are deliberately not renamed: Object Info > Random is derived from the object name, so a rename changes materials."""
import bpy
from ..util import ToolError, get_objs
from .. import overlay

GAP_X, GAP_Y = 60, 30
OUTPUTS = {"OUTPUT_MATERIAL", "OUTPUT_WORLD", "OUTPUT_LIGHT", "GROUP_OUTPUT", "COMPOSITE", "VIEWER"}


def _visible(socks):
    return [s for s in socks if s.enabled and not s.hide]


def _height(n):
    if n.hide:
        return 40
    if n.dimensions.y > 1:  # only known once the node has been drawn
        return n.dimensions.y / max(bpy.context.preferences.system.ui_scale, 0.1)
    if n.type == "BSDF_PRINCIPLED":
        return 420  # its panels are collapsed by default
    h = 40 + 22 * len(_visible(n.outputs)) + sum(22 if s.is_linked or s.type != "VECTOR" else 88 for s in _visible(n.inputs))
    return h + {"VALTORGB": 130, "CURVE_RGB": 220, "CURVE_VEC": 220, "TEX_IMAGE": 170, "MAP_RANGE": 70, "TEX_NOISE": 70}.get(n.type, 45)


def _offset(n, sock, outputs):
    """Roughly how far below the node's top edge a socket sits."""
    vis = _visible(n.outputs if outputs else n.inputs)
    i = next((k for k, s in enumerate(vis) if s == sock), 0)
    if outputs:
        return 35 + 22 * i
    h = _height(n)
    return min(h - 10, (60 if n.type == "BSDF_PRINCIPLED" else h - 22 * len(vis)) + 22 * i)


def arrange(nt):
    """{node name: (x, y)} for a left → right layout, or None if the tree has hand-made frames."""
    nodes = list(nt.nodes)
    if any(n.type == "FRAME" or n.parent for n in nodes):
        return None
    users = {n.name: [] for n in nodes}
    for l in nt.links:
        users[l.from_node.name].append(l)
    col, busy = {}, set()

    def column(n):  # distance to the output = longest chain of consumers
        if n.name in col:
            return col[n.name]
        if n.name in busy:
            return 0
        busy.add(n.name)
        ls = users[n.name]
        c = 1 + max(column(l.to_node) for l in ls) if ls else (0 if n.type in OUTPUTS else 1)
        busy.discard(n.name)
        col[n.name] = c
        return c
    cols = {}
    for n in nodes:
        cols.setdefault(column(n), []).append(n)
    pos, x = {}, 0.0
    for c in sorted(cols):
        ns = cols[c]
        x -= max(n.width for n in ns) + GAP_X
        want = {}
        for n in ns:  # the height at which its wires would run straight
            ys = [pos[l.to_node.name][1] - _offset(l.to_node, l.to_socket, False) + _offset(n, l.from_socket, True)
                  for l in users[n.name] if l.to_node.name in pos]
            want[n.name] = sum(ys) / len(ys) if ys else 0.0
        ns.sort(key=lambda n: -want[n.name])
        y, placed = None, []
        for n in ns:
            y = want[n.name] if y is None else min(want[n.name], y)
            placed.append((n, y))
            y -= _height(n) + GAP_Y
        shift = sum(want[n.name] - yy for n, yy in placed) / len(placed)
        for n, yy in placed:
            pos[n.name] = (x, yy + shift)
    mx = sum(p[0] for p in pos.values()) / max(len(pos), 1)
    return {k: (round(a - mx), round(b)) for k, (a, b) in pos.items()}


def place(nt):
    for k, p in (arrange(nt) or {}).items():
        nt.nodes[k].location = p


def _trees():
    """(label, tree) of every local node tree the file uses."""
    out = [(f"material {m.name}", m.node_tree) for m in bpy.data.materials if m.node_tree and m.users and not m.library and not m.is_grease_pencil]
    out += [(f"world {w.name}", w.node_tree) for w in bpy.data.worlds if w.node_tree and w.users and not w.library]
    out += [(f"group {g.name}", g) for g in bpy.data.node_groups if not g.library and g.users]
    return out


def _collection(name, color):
    root = bpy.context.scene.collection
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        c.color_tag = color
    if c.name not in root.children and not any(c.name in p.children for p in bpy.data.collections):
        root.children.link(c)
    return c


def op_cleanup(a, ctx):
    out = []
    if a.get("nodes", True):
        moves, skipped, done = [], [], 0
        for label, nt in _trees():
            pos = arrange(nt)
            if pos is None:
                skipped.append(label)
                continue
            done += 1
            for k, p in pos.items():
                n = nt.nodes[k]
                moves.append((n, tuple(n.location), p))

        def glide(t):
            for n, s, e in moves:
                n.location = (s[0] + (e[0] - s[0]) * t, s[1] + (e[1] - s[1]) * t)
            for w in bpy.context.window_manager.windows:
                for ar in w.screen.areas:
                    if ar.type == "NODE_EDITOR":
                        ar.tag_redraw()
        if moves and overlay.animating():
            overlay.animate(glide, 0.8)
        else:
            glide(1.0)
        out.append(f"arranged {len(moves)} nodes in {done} trees" + (f" (left alone, they have frames: {skipped})" if skipped else ""))
    plan = []
    for name, spec in (a.get("groups") or {}).items():
        plan.append((name, get_objs(spec, ctx), f"COLOR_0{len(plan) % 8 + 1}"))
    taken = {o.name for _, objs, _ in plan for o in objs}
    if a.get("stage", True):
        loose = [o for o in bpy.context.scene.objects if o.type in ("LIGHT", "CAMERA") and o.name not in taken
                 and all(c == bpy.context.scene.collection or c.name == "Collection" for c in o.users_collection)]
        if loose:
            plan.append(("Stage", loose, "COLOR_05"))
    instanced = {o.instance_collection for o in bpy.data.objects if o.instance_collection}
    for name, objs, color in plan:
        fixed = [o.name for o in objs if any(c in instanced for c in o.users_collection)]
        if fixed:
            raise ToolError(f"{fixed[:5]} belong to an instanced collection; moving them would change the scene")
        c = _collection(name, color)
        for o in objs:
            if c.name in [u.name for u in o.users_collection]:
                continue
            c.objects.link(o)
            for u in list(o.users_collection):
                if u != c:
                    u.objects.unlink(o)
        out.append(f"{name}: {len(objs)} objects")
    old = bpy.data.collections.get("Collection")
    if plan and old and not old.objects and not old.children and old not in instanced:
        bpy.data.collections.remove(old)
    if a.get("purge"):
        n = bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=False, do_recursive=True)
        out.append(f"purged {n} unused data-blocks")
    return "cleanup: " + "; ".join(out or ["nothing to do"])


OPS = {"cleanup": op_cleanup}
