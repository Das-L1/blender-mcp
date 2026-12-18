"""mesh: edit-level modelling with semantic selection (expressions over element centres/normals), bmesh-backed.

Works in object mode and edit mode, headless or GUI. Selection is stored in the mesh, so it persists
between calls and the user sees it in edit mode.
"""
import bpy, bmesh, math
from mathutils import Vector, Matrix, Euler, kdtree
from ..util import ToolError, num, vec, get_obj
from .. import overlay

AX = {"x": Vector((1, 0, 0)), "y": Vector((0, 1, 0)), "z": Vector((0, 0, 1))}
MODES = {"faces": "FACE", "face": "FACE", "f": "FACE", "edges": "EDGE", "edge": "EDGE", "e": "EDGE",
         "verts": "VERT", "vert": "VERT", "vertices": "VERT", "v": "VERT"}
SAFE = {"abs": abs, "min": min, "max": max, "round": round, "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos,
        "atan2": math.atan2, "pi": math.pi, "degrees": math.degrees, "radians": math.radians,
        "near": lambda a, b, t=1e-3: abs(a - b) <= t, "between": lambda a, lo, hi: lo <= a <= hi,
        "True": True, "False": False}


def _axis(a):
    if isinstance(a, (list, tuple)):
        return Vector(a).normalized()
    s = str(a).lower()
    sign = -1 if s.startswith("-") else 1
    s = s.lstrip("+-")
    if s not in AX:
        raise ToolError(f"axis must be x/y/z/-x… or a vector, got {a}")
    return AX[s] * sign


class Ed:
    def __init__(self, o):
        if o.type != "MESH":
            raise ToolError(f"'{o.name}' is {o.type}, not MESH (convert it first: build op convert)")
        self.o, self.me = o, o.data
        self.edit = o.mode == "EDIT"
        if self.edit:
            self.bm = bmesh.from_edit_mesh(self.me)
        else:
            self.bm = bmesh.new()
            self.bm.from_mesh(self.me)
        self.mode = "FACE"  # every call starts in face mode; select steps switch with "mode"
        self.log = []
        self.M = o.matrix_world.copy()
        # MIRROR with clip: verts on the mirror plane must stay on it (like Blender's edit-mode clipping)
        self.clip = sorted({i for m in o.modifiers if m.type == "MIRROR" and m.use_clip and m.mirror_object is None
                            for i in range(3) if m.use_axis[i]})

    # -------------------------------------------------------------- selection
    def elems(self, mode=None):
        mode = mode or self.mode
        return {"FACE": self.bm.faces, "EDGE": self.bm.edges, "VERT": self.bm.verts}[mode]

    def sel(self, mode=None):
        return [e for e in self.elems(mode) if e.select]

    def sel_faces(self):
        return [f for f in self.bm.faces if f.select]

    def sel_edges(self):
        if self.mode == "FACE":
            return list({e for f in self.sel_faces() for e in f.edges})
        return [e for e in self.bm.edges if e.select]

    def sel_verts(self):
        if self.mode == "FACE":
            return list({v for f in self.sel_faces() for v in f.verts})
        if self.mode == "EDGE":
            return list({v for e in self.bm.edges if e.select for v in e.verts})
        return [v for v in self.bm.verts if v.select]

    def clear(self):
        for seq in (self.bm.verts, self.bm.edges, self.bm.faces):
            for e in seq:
                e.select = False

    def set_sel(self, elems, mode=None, add=False):
        if mode:
            self.mode = mode
        if not add:
            self.clear()
        for e in elems:
            if e.is_valid:
                e.select_set(True)
        self.bm.select_mode = {self.mode}
        self.bm.select_flush_mode()

    def bounds(self, space_world):
        cos = [(self.M @ v.co) if space_world else v.co for v in self.bm.verts] or [Vector()]
        mn = Vector((min(c[i] for c in cos) for i in range(3)))
        mx = Vector((max(c[i] for c in cos) for i in range(3)))
        return mn, mx

    def evalsel(self, expr, mode, space_world=False):
        code = compile(expr, "<select>", "eval")
        mn, mx = self.bounds(space_world)
        size = mx - mn
        base = dict(SAFE, xmin=mn.x, ymin=mn.y, zmin=mn.z, xmax=mx.x, ymax=mx.y, zmax=mx.z)
        R = self.M.to_3x3().normalized()
        out = []
        self.bm.normal_update()
        seq = self.elems(mode)
        seq.ensure_lookup_table()
        for e in seq:
            d = {}
            if mode == "FACE":
                c, n = e.calc_center_median(), e.normal
                d.update(area=e.calc_area(), sides=len(e.verts), mat=e.material_index, smooth=e.smooth)
            elif mode == "EDGE":
                c = (e.verts[0].co + e.verts[1].co) / 2
                lf = e.link_faces
                n = sum((f.normal for f in lf), Vector()) / len(lf) if lf else Vector()
                dv = (e.verts[1].co - e.verts[0].co)
                if space_world:
                    dv = R @ dv
                dv = dv.normalized() if dv.length else dv
                ang = math.degrees(e.calc_face_angle(0.0)) if len(lf) == 2 else 0.0
                d.update(len=e.calc_length(), dx=abs(dv.x), dy=abs(dv.y), dz=abs(dv.z), angle=ang,
                         boundary=e.is_boundary, manifold=e.is_manifold, seam=e.seam, sharp=not e.smooth)
            else:
                c, n = e.co, e.normal
                d.update(valence=len(e.link_edges), boundary=e.is_boundary)
            if space_world:
                c, n = self.M @ c, (R @ n)
            d.update(x=c.x, y=c.y, z=c.z, nx=n.x, ny=n.y, nz=n.z, i=e.index, sel=e.select,
                     fx=(c.x - mn.x) / size.x if size.x > 1e-9 else 0.5,
                     fy=(c.y - mn.y) / size.y if size.y > 1e-9 else 0.5,
                     fz=(c.z - mn.z) / size.z if size.z > 1e-9 else 0.5)
            base.update(d)
            try:
                if eval(code, {"__builtins__": {}}, base):
                    out.append(e)
            except NameError as ex:
                raise ToolError(f"select '{expr}': {ex}. Vars: x y z nx ny nz fx fy fz i sel xmin..zmax; faces: area sides mat smooth; edges: len dx dy dz angle boundary manifold seam sharp; verts: valence boundary")
        return out

    # -------------------------------------------------------------- helpers
    def pivot(self, spec, verts):
        if isinstance(spec, (list, tuple)):
            return Vector(spec)
        if spec in (None, "median", "center", "selection"):
            return sum((v.co for v in verts), Vector()) / max(len(verts), 1)
        if spec == "origin":
            return Vector()
        if spec == "bounds":
            mn = Vector((min(v.co[i] for v in verts) for i in range(3)))
            mx = Vector((max(v.co[i] for v in verts) for i in range(3)))
            return (mn + mx) / 2
        raise ToolError("pivot: median|origin|bounds|[x,y,z]")

    def _connected_dist(self, verts, limit):
        """geodesic distance along edges from the selection (original positions), up to limit — 'connected only'."""
        import heapq
        dist = {v: 0.0 for v in verts}
        h = [(0.0, i, v) for i, v in enumerate(verts)]
        heapq.heapify(h)
        n = len(h)
        while h:
            d, _, v = heapq.heappop(h)
            if d > dist.get(v, 1e30):
                continue
            for e in v.link_edges:
                u = e.other_vert(v)
                nd = d + (self._orig.get(u, u.co) - self._orig.get(v, v.co)).length
                if nd < limit and nd < dist.get(u, 1e30):
                    dist[u] = nd; n += 1
                    heapq.heappush(h, (nd, n, u))
        return dist

    def transform(self, fn, verts, falloff=None, connected=False):
        """fn(co, weight) -> new co. falloff = proportional radius (smooth); connected = only verts linked to the
        selection by edges, distance measured along the surface. Mirror-clipped axes stay on the plane."""
        if self.clip:
            inner = fn
            def fn(c, w, inner=inner):
                n = inner(c.copy(), w)
                for i in self.clip:
                    if abs(c[i]) < 1e-5:
                        n[i] = 0.0
                return n
        vs = set(verts)
        for v in verts:
            v.co = fn(v.co.copy(), 1.0)
        if falloff and connected:
            for v, dist in self._connected_dist(verts, falloff).items():
                if v in vs:
                    continue
                t = 1 - dist / falloff
                v.co = fn(v.co.copy(), t * t * (3 - 2 * t))
        elif falloff:
            # proportional edit: distances measured against the ORIGINAL selected positions
            kd = kdtree.KDTree(len(verts))
            for i, v in enumerate(verts):
                kd.insert(self._orig[v], i)
            kd.balance()
            for v in self.bm.verts:
                if v in vs:
                    continue
                _, _, dist = kd.find(v.co)
                if dist < falloff:
                    t = 1 - dist / falloff
                    w = t * t * (3 - 2 * t)
                    v.co = fn(v.co.copy(), w)

    def islands(self, faces):
        fs, out = set(faces), []
        while fs:
            stack = [fs.pop()]; isl = [stack[0]]
            while stack:
                f = stack.pop()
                for e in f.edges:
                    for g in e.link_faces:
                        if g in fs:
                            fs.remove(g); stack.append(g); isl.append(g)
            out.append(isl)
        return out

    def sync(self):
        """Push the in-progress bmesh to the mesh so the viewport shows each step (watch mode)."""
        self.bm.normal_update()
        if self.edit:
            bmesh.update_edit_mesh(self.me)
        else:
            self.bm.to_mesh(self.me)
            self.me.update()

    def finish(self):
        self.bm.normal_update()
        if self.edit:
            bmesh.update_edit_mesh(self.me)
        else:
            self.bm.to_mesh(self.me)
            self.me.update()
            self.bm.free()


def _clean(bm):
    """Bisecting along an existing loop makes doubles + zero-area slivers: weld and dissolve them."""
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=list(bm.edges))


# ------------------------------------------------------------------ steps
def step(ed, s):
    bm = ed.bm
    keys = [k for k in s if k not in ("mode", "add", "sub", "space", "individual", "segments", "profile", "pivot",
                                       "falloff", "depth", "smooth", "axis", "at", "n", "abs", "steps", "center",
                                       "angle", "factor", "repeat", "even", "clamp", "closed", "vector", "material", "connected")]
    if not keys and isinstance(s.get("profile"), (list, tuple)):
        keys = ["profile"]  # "profile" is bevel's shape param unless it's a point list (the profile verb)
    if len(keys) != 1:
        raise ToolError(f"each step needs exactly one verb key, got {list(s)}")
    k, v = keys[0], s[keys[0]]
    world = s.get("space") == "world"
    if world and k in ("move", "scale", "rotate", "extrude", "align"):
        raise ToolError("space:world is only supported for select; transforms are in object-local space")

    if k == "select":
        mode = MODES.get(str(s.get("mode", "faces")).lower())
        if mode is None:
            raise ToolError("mode must be faces|edges|verts")
        if v in ("all", "*", True):
            r = list(ed.elems(mode))
        elif v in ("none", False):
            r = []
        elif v == "invert":
            r = [e for e in ed.elems(mode) if not e.select]
        elif v == "boundary":
            r = [e for e in bm.edges if e.is_boundary]; mode = "EDGE"
        elif v == "nonmanifold":
            r = [e for e in bm.edges if not e.is_manifold]; mode = "EDGE"
        elif v == "linked":
            seed = set(ed.sel_verts()); stack = list(seed)
            while stack:
                x = stack.pop()
                for e in x.link_edges:
                    o = e.other_vert(x)
                    if o not in seed:
                        seed.add(o); stack.append(o)
            r = [f for f in bm.faces if all(vv in seed for vv in f.verts)] if mode == "FACE" else \
                [e for e in bm.edges if all(vv in seed for vv in e.verts)] if mode == "EDGE" else list(seed)
        else:
            r = ed.evalsel(str(v), mode, world)
        if s.get("sub"):
            keep = set(ed.sel(mode)) - set(r)
            ed.set_sel(keep, mode)
        else:
            ed.set_sel(r, mode, add=bool(s.get("add")))
        n = len(ed.sel(mode))
        if n == 0 and v not in ("none", False):
            return f"select {v!r}: 0 {mode.lower()}s matched (mesh bounds {vec(ed.bounds(world)[0])}..{vec(ed.bounds(world)[1])})"
        return f"select: {n} {mode.lower()}s"

    if k in ("grow", "shrink"):
        for _ in range(int(v)):
            vs = set(ed.sel_verts())
            if k == "grow":
                ring = {e.other_vert(x) for x in vs for e in x.link_edges}
                vs |= ring
            else:
                edge_vs = {x for x in vs if any(o not in vs for e in x.link_edges for o in e.verts)}
                vs -= edge_vs
            if ed.mode == "FACE":
                r = [f for f in bm.faces if all(x in vs for x in f.verts)]
            elif ed.mode == "EDGE":
                r = [e for e in bm.edges if all(x in vs for x in e.verts)]
            else:
                r = list(vs)
            ed.set_sel(r)
        return f"{k}: {len(ed.sel())} {ed.mode.lower()}s"

    # snapshot positions for proportional falloff
    ed._orig = {x: x.co.copy() for x in bm.verts}

    if k == "extrude":
        vecv = Vector(v) if isinstance(v, (list, tuple)) else None
        dist = float(v) if vecv is None else None
        if ed.mode == "FACE":
            faces = ed.sel_faces()
            if not faces:
                raise ToolError("extrude: no faces selected")
            if s.get("individual"):
                ret = bmesh.ops.extrude_discrete_faces(bm, faces=faces)
                new = ret["faces"]
                for f in new:
                    off = vecv if vecv is not None else f.normal * dist
                    for x in f.verts:
                        x.co += off
                stale = [f for f in faces if f.is_valid and f not in new]  # newer Blenders already removed them
                if stale:
                    bmesh.ops.delete(bm, geom=stale, context="FACES_ONLY")
                ed.set_sel(new, "FACE")
                return f"extrude individual: {len(new)} faces"
            caps = []
            for isl in ed.islands(faces):
                n = sum((f.normal for f in isl), Vector()).normalized()
                ret = bmesh.ops.extrude_face_region(bm, geom=isl)
                nv = {g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)}
                off = vecv if vecv is not None else n * dist
                bmesh.ops.translate(bm, vec=off, verts=list(nv))
                bmesh.ops.delete(bm, geom=isl, context="FACES")
                caps += [g for g in ret["geom"] if isinstance(g, bmesh.types.BMFace) and all(x in nv for x in g.verts)]
            ed.set_sel(caps, "FACE")
            return f"extrude: {len(caps)} faces moved {vec(off) if vecv is not None else num(dist)}"
        if vecv is None:
            raise ToolError("extruding edges/verts needs a vector, e.g. {\"extrude\": [0,0,1]}")
        if ed.mode == "EDGE":
            ret = bmesh.ops.extrude_edge_only(bm, edges=ed.sel_edges())
        else:
            ret = bmesh.ops.extrude_vert_indiv(bm, verts=ed.sel_verts())
            ret = {"geom": ret["verts"] + ret["edges"]}
        nv = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=vecv, verts=nv)
        newsel = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMEdge) and all(x in nv for x in g.verts)] if ed.mode == "EDGE" else nv
        ed.set_sel(newsel)
        return f"extrude {ed.mode.lower()}s by {vec(vecv)}"

    if k == "inset":
        faces = ed.sel_faces()
        if not faces:
            raise ToolError("inset: select faces first")
        kw = dict(faces=faces, thickness=float(v), depth=float(s.get("depth", 0)), use_even_offset=s.get("even", True))
        ret = bmesh.ops.inset_individual(bm, **kw) if s.get("individual") else bmesh.ops.inset_region(bm, **kw)
        ed.set_sel(faces, "FACE")
        return f"inset {num(float(v))}: {len(faces)} faces (+{len(ret['faces'])} rim faces)"

    if k == "bevel":
        if ed.mode == "VERT":
            geom, affect = ed.sel_verts(), "VERTICES"
        else:
            es = ed.sel_edges() if ed.mode == "EDGE" else [e for e in ed.sel_edges() if not all(f.select for f in e.link_faces)] or ed.sel_edges()
            geom, affect = es + list({x for e in es for x in e.verts}), "EDGES"
        if not geom:
            raise ToolError("bevel: nothing selected")
        ret = bmesh.ops.bevel(bm, geom=geom, offset=float(v), offset_type="OFFSET", segments=int(s.get("segments", 2)),
                              profile=float(s.get("profile", 0.5)), affect=affect, clamp_overlap=s.get("clamp", True))
        ed.set_sel(ret["faces"], "FACE")
        return f"bevel {num(float(v))} x{s.get('segments', 2)}: {len(ret['faces'])} new faces"

    if k in ("cut", "half"):
        if k == "half":
            ax = _axis(v)
            keep_pos = not str(v).startswith("-")
            n = ax if keep_pos else -ax
            geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(), plane_no=n, clear_inner=True, dist=1e-5)
            _clean(bm)
            ed.set_sel([e for e in bm.edges if e.is_boundary], "EDGE")
            return f"half: kept {v} side ({len(bm.verts)}v). Add a MIRROR modifier with clip to complete it."
        spec = v if isinstance(v, dict) else {"axis": v}
        spec = {**{kk: s[kk] for kk in ("axis", "at", "n", "abs") if kk in s}, **spec}
        only = ed.sel_faces() if spec.get("selected") else None
        geomf = only if only else list(bm.faces)
        if "co" in spec:  # arbitrary plane
            planes = [(Vector(spec["co"]), Vector(spec.get("no", (0, 0, 1))).normalized())]
        else:
            ax = _axis(spec.get("axis", "z"))
            i = [abs(c) for c in ax].index(max(abs(c) for c in ax))
            vs = {x for f in geomf for x in f.verts}
            lo, hi = min(x.co[i] for x in vs), max(x.co[i] for x in vs)
            if "at" in spec:
                ats = spec["at"] if isinstance(spec["at"], (list, tuple)) else [spec["at"]]
                pos = [float(a) if spec.get("abs") else lo + (hi - lo) * float(a) for a in ats]
            else:
                n = int(spec.get("n", 1))
                pos = [lo + (hi - lo) * (j + 1) / (n + 1) for j in range(n)]
            planes = []
            for p in pos:
                co = Vector(); co[i] = p
                planes.append((co, AX["xyz"[i]]))
        cut = []
        for co, no in planes:
            geom = list({x for f in geomf for x in f.verts}) + list({e for f in geomf for e in f.edges}) + geomf
            ret = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no, dist=1e-5)
            cut += [g for g in ret["geom_cut"] if isinstance(g, bmesh.types.BMEdge)]
            geomf = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMFace)] if only else list(bm.faces)
        _clean(bm)
        cut = [e for e in cut if e.is_valid]
        ed.set_sel(cut, "EDGE")
        return f"cut: {len(planes)} loop(s), {len(cut)} edges (selected)"

    if k == "subdivide":
        es = ed.sel_edges()
        ret = bmesh.ops.subdivide_edges(bm, edges=es, cuts=int(v), use_grid_fill=True, smooth=float(s.get("smooth", 0)))
        if ed.mode == "FACE":
            ed.set_sel([f for f in ret["geom"] if isinstance(f, bmesh.types.BMFace)] + ed.sel_faces(), "FACE")
        return f"subdivide x{v}: {len(bm.faces)}f"

    if k in ("move", "scale", "rotate", "align"):
        verts = ed.sel_verts()
        if not verts:
            raise ToolError(f"{k}: nothing selected")
        fo = s.get("falloff")
        if k == "move":
            d = Vector(v)
            ed.transform(lambda c, w: c + d * w, verts, fo, connected=s.get("connected", False))
            return f"move {len(verts)}v by {vec(d)}" + (f" falloff {num(fo)}" if fo else "")
        piv = ed.pivot(s.get("pivot"), verts)
        if k == "scale":
            sv = Vector(v) if isinstance(v, (list, tuple)) else Vector((v, v, v))
            ed.transform(lambda c, w: piv + Vector(((c - piv)[i] * (1 + (sv[i] - 1) * w) for i in range(3))), verts, fo,
                         connected=s.get("connected", False))
            return f"scale {len(verts)}v by {vec(sv)} about {vec(piv)}"
        if k == "rotate":
            if isinstance(v, (list, tuple)):  # euler degrees XYZ
                ang = Vector(v)
                def rot(c, w):
                    return piv + Euler([math.radians(a * w) for a in ang]).to_matrix() @ (c - piv)
                desc = f"{vec(ang)}°"
            else:  # true axis-angle: any axis vector (e.g. along a finger to twist it)
                ax = _axis(s.get("axis", "z")).normalized()
                deg = float(v)
                def rot(c, w):
                    return piv + Matrix.Rotation(math.radians(deg * w), 3, ax) @ (c - piv)
                desc = f"{num(deg)}° around {vec(ax)}"
            ed.transform(rot, verts, fo, connected=s.get("connected", False))
            return f"rotate {len(verts)}v {desc} about {vec(piv)}"
        # align: {"align": {"z": 1.0}} or {"align": "z"} (flatten to mean)
        tgt = v if isinstance(v, dict) else {v: None}
        for a, p in tgt.items():
            i = "xyz".index(a)
            p = sum(x.co[i] for x in verts) / len(verts) if p is None else float(p)
            for x in verts:
                x.co[i] = p
        return f"align {len(verts)}v {tgt}"

    if k == "delete":
        ctxmap = {"faces": "FACES", "verts": "VERTS", "edges": "EDGES", "only_faces": "FACES_ONLY", "edges_faces": "EDGES_FACES"}
        c = ctxmap.get(v) if isinstance(v, str) else {"FACE": "FACES", "EDGE": "EDGES", "VERT": "VERTS"}[ed.mode]
        if c is None:
            raise ToolError(f"delete: one of {list(ctxmap)} or true")
        geom = ed.sel_faces() if c in ("FACES", "FACES_ONLY") else ed.sel_edges() if c in ("EDGES", "EDGES_FACES") else ed.sel_verts()
        bmesh.ops.delete(bm, geom=geom, context=c)
        return f"delete {len(geom)} ({c.lower()}) → {len(bm.verts)}v {len(bm.faces)}f"

    if k == "dissolve":
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(v), verts=list(bm.verts), edges=list(bm.edges))
        elif ed.mode == "FACE":
            bmesh.ops.dissolve_faces(bm, faces=ed.sel_faces())
        elif ed.mode == "EDGE":
            bmesh.ops.dissolve_edges(bm, edges=ed.sel_edges())
        else:
            bmesh.ops.dissolve_verts(bm, verts=ed.sel_verts())
        return f"dissolve → {len(bm.verts)}v {len(bm.faces)}f"

    if k == "merge":
        vs = ed.sel_verts() or list(bm.verts)
        before = len(bm.verts)
        bmesh.ops.remove_doubles(bm, verts=vs, dist=float(v) if not isinstance(v, bool) else 1e-4)
        return f"merge: removed {before - len(bm.verts)} verts"

    if k == "bridge":
        ret = bmesh.ops.bridge_loops(bm, edges=ed.sel_edges())
        if s.get("segments"):
            bmesh.ops.subdivide_edges(bm, edges=[e for e in ret["edges"]], cuts=int(s["segments"]))
        ed.set_sel(ret["faces"], "FACE")
        return f"bridge: {len(ret['faces'])} faces"

    if k == "fill":
        es = ed.sel_edges()
        if v == "grid":
            ret = bmesh.ops.grid_fill(bm, edges=es)
        elif v == "holes":
            ret = bmesh.ops.holes_fill(bm, edges=es or list(bm.edges), sides=0)
        else:
            ret = bmesh.ops.contextual_create(bm, geom=es + ed.sel_verts())
        ed.set_sel(ret.get("faces", []), "FACE")
        return f"fill: {len(ret.get('faces', []))} faces"

    if k == "flip":
        bmesh.ops.reverse_faces(bm, faces=ed.sel_faces())
        return "flipped normals"
    if k == "normals":
        bmesh.ops.recalc_face_normals(bm, faces=ed.sel_faces() or list(bm.faces))
        return "recalculated normals (outside)"

    if k in ("crease", "sharp", "seam"):
        if k == "crease":  # create the layer BEFORE collecting edges: adding a layer invalidates element refs
            lay = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")
        es = ed.sel_edges()
        if k == "crease":
            for e in es:
                e[lay] = float(v)
        elif k == "sharp":
            for e in es:
                e.smooth = not v
        else:
            for e in es:
                e.seam = bool(v)
        return f"{k}={v} on {len(es)} edges"

    if k == "shade":
        fs = ed.sel_faces() or list(bm.faces)
        for f in fs:
            f.smooth = v == "smooth" or v is True
        return f"shade {v}: {len(fs)} faces"

    if k == "relax":
        vs = ed.sel_verts() or list(bm.verts)
        for _ in range(int(v)):
            bmesh.ops.smooth_vert(bm, verts=vs, factor=float(s.get("factor", 0.5)), use_axis_x=True, use_axis_y=True, use_axis_z=True)
        return f"relax {v}x on {len(vs)} verts"

    if k == "set_material":
        idx = v
        if isinstance(v, str):
            names = [sl.material.name if sl.material else "" for sl in ed.o.material_slots]
            if v not in names:
                raise ToolError(f"material '{v}' not in slots {names}; add it with build op material assign first")
            idx = names.index(v)
        fs = ed.sel_faces()
        for f in fs:
            f.material_index = int(idx)
        return f"material slot {idx} on {len(fs)} faces"

    if k == "spin":
        geom = ed.sel_verts() + ed.sel_edges() + (ed.sel_faces() if ed.mode == "FACE" else [])
        ax = _axis(s.get("axis", "z"))
        ang = float(v)
        steps = int(s.get("steps", max(4, int(abs(ang) / 360 * 32))))
        ret = bmesh.ops.spin(bm, geom=geom, cent=Vector(s.get("center", (0, 0, 0))), axis=ax, angle=math.radians(ang),
                             steps=steps, use_duplicate=False)
        if abs(abs(ang) - 360) < 1e-3:
            bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)
        ed.set_sel([f for f in bm.faces], "FACE")
        return f"spin {num(ang)}° {steps} steps → {len(bm.faces)}f"

    if k == "duplicate":
        geom = ed.sel_verts() + ed.sel_edges() + ed.sel_faces()
        ret = bmesh.ops.duplicate(bm, geom=geom)
        new = ret["geom"]
        ed.set_sel([g for g in new if isinstance(g, {"FACE": bmesh.types.BMFace, "EDGE": bmesh.types.BMEdge, "VERT": bmesh.types.BMVert}[ed.mode])])
        if isinstance(v, (list, tuple)):
            bmesh.ops.translate(bm, vec=Vector(v), verts=[g for g in new if isinstance(g, bmesh.types.BMVert)])
        return f"duplicate: {len(ed.sel())} {ed.mode.lower()}s"

    if k == "connect":
        ret = bmesh.ops.connect_verts(bm, verts=ed.sel_verts())
        ed.set_sel(ret["edges"], "EDGE")
        return f"connect: {len(ret['edges'])} edges"

    if k == "profile":
        pts = [bm.verts.new(Vector(p)) for p in v]
        es = [bm.edges.new((pts[i], pts[i + 1])) for i in range(len(pts) - 1)]
        if s.get("closed"):
            es.append(bm.edges.new((pts[-1], pts[0])))
        ed.set_sel(es, "EDGE")
        return f"profile: {len(pts)} verts as an edge chain (spin/extrude/fill it)"

    if k in ("unwrap", "uv", "bake"):
        raise ToolError("unwrapping and baking are build ops: build {op:'uv', obj, method} / {op:'bake', obj, maps}")
    raise ToolError(f"unknown mesh step '{k}'. Steps: select grow shrink extrude inset bevel cut half subdivide move scale rotate align "
                    "delete dissolve merge bridge fill flip normals crease sharp seam shade relax set_material spin duplicate connect profile")


def _morph(ed, old):
    """Animate the step: every vertex glides from where it was (new verts from the nearest old position)."""
    verts = [v for v in ed.bm.verts]
    if not verts or not old:
        ed.sync(); return
    kd = kdtree.KDTree(len(old))
    olds = list(old.values())
    for i, c in enumerate(olds):
        kd.insert(c, i)
    kd.balance()
    end = [v.co.copy() for v in verts]
    start = []
    for v, e in zip(verts, end):
        st = old.get(v)
        if st is None:
            st = kd.find(e)[0]
        start.append(st)
    if all((a - b).length < 1e-7 for a, b in zip(start, end)):
        ed.sync(); return

    def apply(t):
        for v, a, b in zip(verts, start, end):
            v.co = a.lerp(b, t)
        ed.sync()
    overlay.animate(apply, 0.17)


def mesh(args):
    o = get_obj(args.get("obj"))
    steps = args.get("steps") or []
    if isinstance(steps, dict):
        steps = [steps]
    ed = Ed(o)
    out = []
    try:
        for i, s in enumerate(steps):
            try:
                anim = overlay.animating(len(ed.bm.verts))
                old = {v: v.co.copy() for v in ed.bm.verts} if anim else None
                res = step(ed, s)
                out.append(f"{i + 1}. " + res)
                if overlay.active():
                  try:
                    verb = next((k for k in s if k in overlay.ICONS or k in overlay.ICON_ALIAS), "select")
                    if overlay.S["watch"]:
                        ed.sync()
                    f, e, c = overlay.mesh_highlight(o, ed.bm)
                    overlay.event(verb, verb, obj=None if c else o, point=c, faces=f, edges=[] if f else e, detail=res[:70])
                    if anim:
                        if verb in ("select", "grow", "shrink"):
                            overlay.animate(lambda t: None, 0.09)
                        else:
                            _morph(ed, old)
                  except Exception as ex:
                    print("[blender-mcp] overlay:", ex)
            except ToolError as e:
                out.append(f"{i + 1}. ✗ {e}")
                out.append(f"stopped; steps 1-{i} applied" if i else "stopped; nothing applied")
                break
    finally:
        ed.finish()
    me = o.data
    out.append(f"→ {o.name}: {len(me.vertices)}v {len(me.edges)}e {len(me.polygons)}f; selected {sum(1 for p in me.polygons if p.select)}f/{sum(1 for e in me.edges if e.select)}e/{sum(1 for x in me.vertices if x.select)}v")
    return "\n".join(out)
