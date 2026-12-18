"""check: mesh-quality + workflow lint, with actionable hints."""
import bpy, bmesh, math
from mathutils import kdtree, Vector
from ..util import ToolError, get_objs, num, vec, short


class _E:
    def __init__(self, a, b): self.a, self.b = a, b
    def calc_length(self): return (self.a - self.b).length


def _edges(me):
    return [_E(me.vertices[e.vertices[0]].co, me.vertices[e.vertices[1]].co) for e in me.edges]


def _lint(o):
    issues, info = [], []
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    nv, nf = len(bm.verts), len(bm.faces)
    info.append(f"{nv}v {nf}f")
    mods = [m.type for m in o.modifiers if m.show_viewport]
    has_sub = "SUBSURF" in mods or "MULTIRES" in mods
    nm = [e for e in bm.edges if not e.is_manifold and not e.is_boundary]
    bd = [e for e in bm.edges if e.is_boundary]
    if nm:
        issues.append(f"✗ {len(nm)} non-manifold edges (3+ faces share an edge: internal faces / bad extrude). Fix: mesh select nonmanifold → inspect/delete")
    if bd and "MIRROR" not in mods and "SOLIDIFY" not in mods:
        issues.append(f"• {len(bd)} boundary (open) edges — fine for planes/shells, otherwise holes. Fix: mesh fill holes")
    loose_v = [v for v in bm.verts if not v.link_edges]
    loose_e = [e for e in bm.edges if not e.link_faces]
    if loose_v or loose_e:
        issues.append(f"✗ loose geometry: {len(loose_v)} verts, {len(loose_e)} wire edges. Fix: select them and delete")
    if nv:
        kd = kdtree.KDTree(nv)
        for i, v in enumerate(bm.verts):
            kd.insert(v.co, i)
        kd.balance()
        size = max(o.dimensions) or 1
        dup = sum(1 for v in bm.verts if len(kd.find_range(v.co, size * 1e-5)) > 1) // 2
        if dup:
            issues.append(f"✗ ~{dup} duplicate vertex pairs (overlapping geometry). Fix: mesh merge 0.0001")
    zero = [f for f in bm.faces if f.calc_area() < 1e-10]
    if zero:
        issues.append(f"✗ {len(zero)} zero-area faces. Fix: mesh dissolve/merge")
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    tris = [f for f in bm.faces if len(f.verts) == 3]
    if ngons:
        sev = "✗" if has_sub else "•"
        issues.append(f"{sev} {len(ngons)} ngons" + (" under SUBSURF → pinching/artifacts. Fix: cut support loops or inset+fill grid" if has_sub else " (OK on flat caps; avoid on curved/deforming areas)"))
    if tris and has_sub and len(tris) > nf * 0.05:
        issues.append(f"• {len(tris)} triangles under SUBSURF can pinch; prefer quads")
    # normals consistency: compare with a recalculated copy
    bm2 = bm.copy()
    bmesh.ops.recalc_face_normals(bm2, faces=list(bm2.faces))
    flipped = sum(1 for a, b in zip(bm.faces, bm2.faces) if a.normal.dot(b.normal) < 0)
    bm2.free()
    if flipped and not bd:
        issues.append(f"✗ {flipped} faces point inward. Fix: mesh normals")
    # mirror sanity
    for m in o.modifiers:
        if m.type == "MIRROR" and m.show_viewport and m.mirror_object is None:
            for i, ax in enumerate("XYZ"):
                if m.use_axis[i]:
                    cross = sum(1 for v in bm.verts if v.co[i] < -1e-4)
                    if cross:
                        issues.append(f"✗ MIRROR {ax}: {cross} verts on the -{ax} side overlap the mirrored copy. Fix: mesh half '+{ax.lower()}'")
    bm.free()
    # object level
    if any(s < 0 for s in o.scale):
        issues.append("• negative scale (normals/bevel/solidify may flip). Fine for linked mirror-instances")
    elif any(abs(s - 1) > 1e-4 for s in o.scale) and any(t in mods for t in ("BEVEL", "SOLIDIFY", "ARRAY", "WIREFRAME")) and getattr(o.data, "users", 1) > 1:
        issues.append(f"• scale {vec(o.scale)} on a shared (linked) mesh with BEVEL/SOLIDIFY: widths scale per axis, can't apply. Fine if the thickness axis is 1")
    elif any(abs(s - 1) > 1e-4 for s in o.scale) and any(t in mods for t in ("BEVEL", "SOLIDIFY", "ARRAY", "WIREFRAME")):
        issues.append(f"✗ unapplied scale {vec(o.scale)} with BEVEL/SOLIDIFY/ARRAY → uneven widths. Fix: build apply_transform")
    if nf and not any(p.use_smooth for p in me.polygons) and (has_sub or nf > 200):
        issues.append("• all faces flat-shaded on a curved/subdivided mesh → faceted look. Fix: build shade smooth (angle 30)")
    if has_sub:
        sub_i = mods.index("SUBSURF") if "SUBSURF" in mods else 99
        bev_before = any(t == "BEVEL" for t in mods[:sub_i])
        try:
            crease = me.attributes.get("crease_edge")
            has_crease = crease is not None and any(d.value > 0 for d in crease.data)
        except Exception:
            has_crease = False
        size = max(o.dimensions) / max(max(o.scale), 1e-9) or 1.0
        shortest = min((e.calc_length() for e in bm_edges), default=size) if (bm_edges := _edges(me)) else size
        has_support = shortest < 0.12 * size  # tight edge loops near borders = support loops
        if nv <= 64 and not bev_before and not has_crease and not has_support:
            issues.append("• SUBSURF on a very low-poly cage with no support loops/crease/bevel → turns into a blob. "
                          "If edges should stay crisp: add BEVEL (segments 2-3) before SUBSURF, cut support loops, or crease edges")
        for i, t in enumerate(mods):
            if t == "BEVEL" and i > sub_i:
                issues.append("• BEVEL after SUBSURF bevels the dense mesh (slow, ugly). Usually move BEVEL before SUBSURF")
    if "MIRROR" in mods and mods.index("MIRROR") > min((mods.index(t) for t in ("SUBSURF", "BEVEL") if t in mods), default=99):
        issues.append("✗ MIRROR should come before SUBSURF/BEVEL in the stack (seam at the centre otherwise). Fix: build mod index 0")
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        ev = o.evaluated_get(dg).data
        ev.calc_loop_triangles()
        info.append(f"final {short(len(ev.loop_triangles))} tris")
    except Exception:
        pass
    return issues, info


def _solid_parts():
    """Visible objects that render as surfaces: meshes and beveled/extruded curves/text (not cutters or wire helpers)."""
    out = []
    for o in bpy.context.scene.objects:
        if not o.visible_get() or o.display_type in ("WIRE", "BOUNDS"):
            continue
        if o.type == "MESH" or (o.type in ("CURVE", "FONT") and (o.data.bevel_depth > 0 or o.data.extrude > 0 or o.data.bevel_object)):
            out.append(o)
    return out


def _world_bvh(o, dg):
    from mathutils.bvhtree import BVHTree
    eo = o.evaluated_get(dg)
    try:
        me = eo.to_mesh()
    except RuntimeError:
        return None
    try:
        mw = eo.matrix_world
        verts = [mw @ v.co for v in me.vertices]
        polys = [tuple(p.vertices) for p in me.polygons]
    finally:
        eo.to_mesh_clear()
    if not polys:
        return None
    lo = Vector((min(v[i] for v in verts) for i in range(3)))
    hi = Vector((max(v[i] for v in verts) for i in range(3)))
    return BVHTree.FromPolygons(verts, polys), verts, lo, hi


def _thin(dims):
    """Smallest non-flat bounding-box dimension (planes count by their extent, not their zero thickness)."""
    ds = [d for d in dims if d > 1e-6]
    return min(ds) if ds else 0.0


def gaps(objs=None, ratio=0.12, limit=12):
    """Pairs of parts that almost touch: no surface contact, but closer than ratio × the smaller part's size.
    Joined parts should overlap (one inserted into the other) — a hairline gap reads as broken."""
    dg = bpy.context.evaluated_depsgraph_get()
    parts = _solid_parts()
    data = {}
    for o in parts:
        d = _world_bvh(o, dg)
        if d:
            data[o.name] = d
    focus = {o.name for o in objs} if objs else None
    names = sorted(data)
    found = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if focus and a not in focus and b not in focus:
                continue
            ta, va, loa, hia = data[a]
            tb, vb, lob, hib = data[b]
            size = min((hia - loa).length, (hib - lob).length)
            # a joint gap is small relative to the thinner part (a 2 cm hover over a floor is not a joint of a 1 cm rod)
            thin = min(_thin(hia - loa), _thin(hib - lob))
            tol = max(min(ratio * size, thin), 1e-4)
            if any(loa[k] > hib[k] + tol or lob[k] > hia[k] + tol for k in range(3)):
                continue  # bounding boxes too far apart
            if ta.overlap(tb):
                continue  # surfaces intersect: joined
            best = None
            for src, tree in ((va, tb), (vb, ta)):
                step = max(1, len(src) // 4000)
                for v in src[::step]:
                    hit = tree.find_nearest(v, tol)
                    if hit[0] is not None and (best is None or hit[3] < best[0]):
                        best = (hit[3], (v + hit[0]) / 2)
            if best is None or best[0] < 1e-5:
                continue  # nothing within tolerance, or touching
            # the thinner part is the one that enters (rod into collar, pin into hole)
            if _thin(hia - loa) <= _thin(hib - lob):
                s_name, t_name, lo, hi = a, b, lob, hib
            else:
                s_name, t_name, lo, hi = b, a, loa, hia
            at = best[1]
            inside = all(lo[k] <= at[k] <= hi[k] for k in range(3))
            found.append((best[0], at, inside, s_name, t_name))
    found.sort(key=lambda f: f[0])
    lines = []
    for d, at, inside, s_name, t_name in found[:limit]:
        mm, where = d * 1000, f"near ({at.x:.3f}, {at.y:.3f}, {at.z:.3f})"
        if inside:
            lines.append(f"  ✗ {s_name} ↔ {t_name}: loose fit, {s_name} reaches into {t_name} but never touches it ({mm:.1f} mm "
                         f"clearance {where}) — the air gap shows from some angles: thicken/widen {s_name} or narrow {t_name} so they overlap")
        else:
            lines.append(f"  ✗ {s_name} ↔ {t_name}: {mm:.1f} mm gap {where} — parts that join should overlap, not just meet: "
                         f"push one into the other (end curves/pipes inside the part they enter)")
    if len(found) > limit:
        lines.append(f"  … {len(found) - limit} more near-miss pairs")
    return lines


def check(args):
    objs = get_objs(args["obj"]) if args.get("obj") else [o for o in bpy.context.scene.objects if o.type == "MESH" and o.visible_get()]
    if not objs:
        raise ToolError("no mesh objects to check")
    out = []
    clean = 0
    for o in objs:
        if o.type != "MESH":
            out.append(f"{o.name}: {o.type} (skipped)")
            continue
        issues, info = _lint(o)
        if issues:
            out.append(f"{o.name} ({', '.join(info)}):")
            out += ["  " + i for i in issues]
        else:
            clean += 1
            out.append(f"{o.name} ({', '.join(info)}): clean ✓")
    if args.get("gaps", True):
        g = gaps(None if not args.get("obj") else objs)
        if g:
            out.append("joints (parts that nearly touch but don't):")
            out += g
    return "\n".join(out)
