"""AI presence in the viewport: its own cursor, tool icons + labels, AI-coloured selection highlights, watch mode.

Pure add-on drawing (gpu + blf draw handlers); nothing here touches the user's own cursor or selection.
"""
import bpy, blf, gpu, math, time
from mathutils import Vector, geometry
from gpu_extras.batch import batch_for_shader
from bpy_extras.view3d_utils import location_3d_to_region_2d

AI = (0.85, 0.47, 0.34)       # Claude-ish orange
AI_DARK = (0.16, 0.09, 0.07)
FPS = 60

S = {  # overlay state (world-space)
    "enabled": True, "watch": True, "speed": 1.0, "focus": [], "rect": None, "t_draw": 0.0, "capture": None, "cap_n": 0,
    "pos": None, "target": None, "label": "", "icon": None, "detail": "",
    "faces": [], "edges": [], "box": [], "t_event": 0.0, "busy": False, "tool": "",
    "handles": [], "trail": [],
}


def prefs():
    try:
        return bpy.context.preferences.addons[__package__].preferences
    except Exception:
        return None


def active():
    return S["enabled"] and not bpy.app.background


# ------------------------------------------------------------------ icons: polylines in a 0..1 box (y up)
def _circle(cx, cy, r, a0=0, a1=360, n=20):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


SQ = [(0.15, 0.15), (0.85, 0.15), (0.85, 0.85), (0.15, 0.85), (0.15, 0.15)]
ICONS = {
    "extrude": [[(0.1, 0.1), (0.9, 0.1), (0.9, 0.35), (0.1, 0.35), (0.1, 0.1)], [(0.5, 0.4), (0.5, 0.95)], [(0.32, 0.75), (0.5, 0.95), (0.68, 0.75)]],
    "inset": [SQ, [(0.35, 0.35), (0.65, 0.35), (0.65, 0.65), (0.35, 0.65), (0.35, 0.35)], [(0.15, 0.15), (0.35, 0.35)], [(0.85, 0.85), (0.65, 0.65)]],
    "bevel": [[(0.15, 0.15), (0.85, 0.15), (0.85, 0.55), (0.55, 0.85), (0.15, 0.85), (0.15, 0.15)], [(0.7, 0.4), (0.4, 0.7)]],
    "cut": [SQ, [(0.05, 0.5), (0.95, 0.5)], [(0.05, 0.32), (0.95, 0.32)]],
    "half": [[(0.5, 0.05), (0.5, 0.2)], [(0.5, 0.35), (0.5, 0.5)], [(0.5, 0.65), (0.5, 0.8)], [(0.4, 0.3), (0.1, 0.5), (0.4, 0.7), (0.4, 0.3)], [(0.6, 0.3), (0.9, 0.5), (0.6, 0.7), (0.6, 0.3)]],
    "select": [[(0.15, 0.15), (0.4, 0.15)], [(0.6, 0.15), (0.85, 0.15)], [(0.85, 0.15), (0.85, 0.4)], [(0.85, 0.6), (0.85, 0.85)], [(0.85, 0.85), (0.6, 0.85)], [(0.4, 0.85), (0.15, 0.85)], [(0.15, 0.85), (0.15, 0.6)], [(0.15, 0.4), (0.15, 0.15)], [(0.4, 0.4), (0.6, 0.4), (0.6, 0.6), (0.4, 0.6), (0.4, 0.4)]],
    "move": [[(0.5, 0.05), (0.5, 0.95)], [(0.05, 0.5), (0.95, 0.5)], [(0.38, 0.83), (0.5, 0.95), (0.62, 0.83)], [(0.38, 0.17), (0.5, 0.05), (0.62, 0.17)], [(0.17, 0.38), (0.05, 0.5), (0.17, 0.62)], [(0.83, 0.38), (0.95, 0.5), (0.83, 0.62)]],
    "scale": [[(0.1, 0.1), (0.45, 0.1), (0.45, 0.45), (0.1, 0.45), (0.1, 0.1)], [(0.45, 0.45), (0.9, 0.9)], [(0.62, 0.9), (0.9, 0.9), (0.9, 0.62)]],
    "rotate": [_circle(0.5, 0.5, 0.36, 30, 330), [(0.72, 0.95), (0.81, 0.68), (0.55, 0.62)]],
    "delete": [[(0.15, 0.15), (0.85, 0.85)], [(0.15, 0.85), (0.85, 0.15)]],
    "merge": [[(0.05, 0.5), (0.4, 0.5)], [(0.28, 0.38), (0.4, 0.5), (0.28, 0.62)], [(0.95, 0.5), (0.6, 0.5)], [(0.72, 0.38), (0.6, 0.5), (0.72, 0.62)]],
    "subdivide": [SQ, [(0.5, 0.15), (0.5, 0.85)], [(0.15, 0.5), (0.85, 0.5)]],
    "bridge": [[(0.15, 0.1), (0.15, 0.9)], [(0.85, 0.1), (0.85, 0.9)], [(0.15, 0.3), (0.85, 0.3)], [(0.15, 0.5), (0.85, 0.5)], [(0.15, 0.7), (0.85, 0.7)]],
    "spin": [_circle(0.5, 0.5, 0.38, 0, 300), [(0.95, 0.4), (0.88, 0.62), (0.7, 0.45)], [(0.5, 0.5), (0.5, 0.88)]],
    "fill": [SQ, [(0.15, 0.4), (0.4, 0.15)], [(0.15, 0.65), (0.65, 0.15)], [(0.15, 0.85), (0.85, 0.15)], [(0.35, 0.85), (0.85, 0.35)], [(0.6, 0.85), (0.85, 0.6)]],
    "crease": [[(0.05, 0.3), (0.3, 0.7), (0.5, 0.3), (0.7, 0.7), (0.95, 0.3)]],
    "shade": [_circle(0.5, 0.5, 0.4), _circle(0.6, 0.6, 0.15)],
    "relax": [[(0.05, 0.5)] + [(0.05 + 0.9 * i / 16, 0.5 + 0.2 * math.sin(i / 16 * 2 * math.pi * 2)) for i in range(17)]],
    "add": [[(0.5, 0.1), (0.5, 0.9)], [(0.1, 0.5), (0.9, 0.5)]],
    "mod": [[(0.2, 0.2), (0.62, 0.62)], _circle(0.72, 0.72, 0.18, 200, 520), [(0.12, 0.28), (0.28, 0.12)]],
    "material": [_circle(0.5, 0.42, 0.32, 300, 600), [(0.27, 0.65), (0.5, 0.95), (0.73, 0.65)]],
    "dup": [[(0.1, 0.1), (0.6, 0.1), (0.6, 0.6), (0.1, 0.6), (0.1, 0.1)], [(0.4, 0.6), (0.4, 0.9), (0.9, 0.9), (0.9, 0.4), (0.6, 0.4)]],
    "nodes": [[(0.05, 0.6), (0.35, 0.6), (0.35, 0.9), (0.05, 0.9), (0.05, 0.6)], [(0.65, 0.1), (0.95, 0.1), (0.95, 0.4), (0.65, 0.4), (0.65, 0.1)], [(0.35, 0.75), (0.5, 0.75), (0.5, 0.25), (0.65, 0.25)]],
    "look": [_circle(0.5, 0.5, 0.42, 20, 160, 12) + _circle(0.5, 0.5, 0.42, 200, 340, 12) + [_circle(0.5, 0.5, 0.42, 20, 160, 12)[0]], _circle(0.5, 0.5, 0.14)],
    "check": [[(0.1, 0.5), (0.4, 0.2), (0.9, 0.85)]],
    "python": [[(0.35, 0.2), (0.08, 0.5), (0.35, 0.8)], [(0.65, 0.2), (0.92, 0.5), (0.65, 0.8)], [(0.58, 0.9), (0.42, 0.1)]],
    "session": [[(0.1, 0.1), (0.9, 0.1), (0.9, 0.75), (0.75, 0.9), (0.1, 0.9), (0.1, 0.1)], [(0.3, 0.9), (0.3, 0.65), (0.65, 0.65), (0.65, 0.9)], [(0.25, 0.1), (0.25, 0.42), (0.75, 0.42), (0.75, 0.1)]],
    "api": [_circle(0.5, 0.62, 0.22, 160, -60), [(0.6, 0.45), (0.5, 0.35), (0.5, 0.25)], [(0.5, 0.12), (0.5, 0.08)]],
    "scene": [[(0.1, 0.85), (0.9, 0.85)], [(0.25, 0.6), (0.9, 0.6)], [(0.25, 0.35), (0.9, 0.35)], [(0.4, 0.1), (0.9, 0.1)], [(0.1, 0.85), (0.1, 0.6), (0.25, 0.6)], [(0.25, 0.6), (0.25, 0.1), (0.4, 0.1)]],
}
ICON_ALIAS = {"grow": "select", "shrink": "select", "align": "scale", "dissolve": "delete", "flip": "rotate", "normals": "rotate",
              "sharp": "crease", "seam": "crease", "set_material": "material", "duplicate": "dup", "connect": "bridge",
              "profile": "spin", "unmod": "mod", "apply": "mod", "set": "mod", "apply_transform": "scale", "origin": "move",
              "parent": "bridge", "join": "merge", "convert": "mod", "collection": "scene", "instance": "dup",
              "uv": "inset", "cleanup": "scene", "bake": "material", "mode": "select", "mesh": "select", "inspect": "look", "build": "add"}


def icon_for(name):
    return ICONS.get(name) or ICONS.get(ICON_ALIAS.get(name, ""), None)


# ------------------------------------------------------------------ public API (called from tools; all no-ops headless)
def busy(tool, on):
    if not active():
        return
    S["busy"], S["tool"] = on, tool
    if on:
        S["t_event"] = time.time()
        if S["pos"] is None:
            S["pos"] = S["target"] = Vector()
    _kick()


def event(*a, **kw):
    """Move the AI cursor to `point` (world) / the object's centre, show icon+label, highlight geometry. Never raises."""
    if not active():
        return
    try:
        _event(*a, **kw)
    except Exception as ex:
        print("[blender-mcp] overlay:", ex)


def _event(label, icon=None, obj=None, point=None, faces=None, edges=None, detail="", keep=False):
    if obj is not None and isinstance(obj, str):
        obj = bpy.data.objects.get(obj)
    box = []
    if obj is not None and point is None:
        try:
            from .util import world_bounds
            b = world_bounds([obj])
            if b:
                mn, mx = b
                point = (mn + mx) / 2
                c = [Vector((x, y, z)) for x in (mn.x, mx.x) for y in (mn.y, mx.y) for z in (mn.z, mx.z)]
                for i, j in ((0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)):
                    box += [c[i], c[j]]
        except Exception:
            pass
    if point is None:
        point = S["target"] or Vector()
    if keep:  # passive tools (look/check/…) keep the current highlight
        S.update(label=label, icon=icon, detail=detail, t_event=time.time())
        if obj is None:
            _kick()
            return
    else:
        S.update(label=label, icon=icon, detail=detail, faces=faces or [], edges=edges or [], box=box if not (faces or edges) else [],
                 t_event=time.time())
    S["target"] = Vector(point)
    if S["pos"] is None:
        S["pos"] = Vector(point)
    if not keep or obj is not None:
        if faces:
            S["focus"] = faces[:3000:1]
        elif edges:
            S["focus"] = edges[:3000]
        elif box:
            S["focus"] = box[::2] + box[1::2]
        else:
            S["focus"] = [Vector(point)]
    _kick()


def mesh_highlight(o, bm, limit=6000):
    """World-space tris + edges of the current bmesh selection (for the AI-colour highlight)."""
    M = o.matrix_world
    faces, edges = [], []
    sel_f = [f for f in bm.faces if f.select][:limit]
    for f in sel_f:
        vs = [M @ v.co for v in f.verts]
        for i in range(1, len(vs) - 1):
            faces += [vs[0], vs[i], vs[i + 1]]
    for e in [e for e in bm.edges if e.select][: limit * 2]:
        edges += [M @ e.verts[0].co, M @ e.verts[1].co]
    pts = [M @ v.co for v in bm.verts if v.select]
    centre = sum(pts, Vector()) / len(pts) if pts else None
    return faces, edges, centre


# ------------------------------------------------------------------ animation
def _areas():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                yield w, a


def _redraw():
    for _, a in _areas():
        a.tag_redraw()


def _step(dt):
    if S["pos"] is None or S["target"] is None:
        return False
    d = S["target"] - S["pos"]
    if d.length < 1e-4:
        S["pos"] = S["target"].copy()
        return False
    k = 1 - math.exp(-dt * 12 * S["speed"])
    S["pos"] = S["pos"] + d * k
    return True


def _tick():
    if not S["enabled"]:
        return None
    moving = _step(1 / FPS)
    age = time.time() - S["t_event"]
    if not moving and S["trail"]:
        S["trail"] = S["trail"][2:]
    _redraw()
    return 1 / FPS if (moving or S["busy"] or age < 4 or S["trail"]) else 0.25


def _kick():
    try:
        if not bpy.app.timers.is_registered(_tick):
            bpy.app.timers.register(_tick, first_interval=0.0, persistent=True)
    except Exception:
        pass


def animating(n_verts=0):
    return active() and S["watch"] and n_verts < 60000 and next(_areas(), None) is not None


def ease_out(t):
    return 1 - (1 - t) ** 3


def ease_back(t, k=1.7):
    t -= 1
    return t * t * ((k + 1) * t + k) + 1


def _capture(g):
    """Debug/demo recording: save the 3D view each animation frame (S['capture'] = folder)."""
    import os
    w, a = g
    reg = next(r for r in a.regions if r.type == "WINDOW")
    os.makedirs(S["capture"], exist_ok=True)
    with bpy.context.temp_override(window=w, area=a, region=reg):
        bpy.ops.screen.screenshot_area(filepath=os.path.join(S["capture"], f"f{S['cap_n']:05d}.png"))
    S["cap_n"] += 1


def animate(apply, dur=0.16, ease=ease_out):
    """Run apply(eased_t) for t 0→1 over `dur` seconds, forcing viewport redraws. The tool call is on the
    main thread, so this blocks briefly — that IS the effect: the user watches each step happen."""
    g = next(_areas(), None)
    if g is None:
        apply(1.0)
        return
    dur = dur / max(S["speed"], 0.1)
    t0 = time.time()
    with bpy.context.temp_override(window=g[0]):
        while True:
            t = min(1.0, (time.time() - t0) / dur)
            apply(ease(t))
            S["t_event"] = time.time()
            try:
                bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
                if S["capture"]:
                    _capture(g)
            except Exception:
                apply(1.0)
                return
            if t >= 1.0:
                return


# ------------------------------------------------------------------ drawing
_sh = {}


def _shader(name):
    if name not in _sh:
        _sh[name] = gpu.shader.from_builtin(name)
    return _sh[name]


def _draw_3d():
    if not S["enabled"]:
        return
    age = time.time() - S["t_event"]
    fade = 1.0 if S["busy"] else max(0.0, 1 - max(0.0, age - 2.5) / 1.5)
    if fade <= 0:
        return
    gpu.state.blend_set("ALPHA")
    if S["faces"]:
        sh = _shader("UNIFORM_COLOR")
        gpu.state.depth_test_set("LESS_EQUAL")
        gpu.state.depth_mask_set(False)
        b = batch_for_shader(sh, "TRIS", {"pos": S["faces"]})
        sh.uniform_float("color", (*AI, 0.35 * fade))
        b.draw(sh)
        gpu.state.depth_test_set("NONE")
        sh.uniform_float("color", (*AI, 0.08 * fade))  # faint see-through so hidden selections still read
        b.draw(sh)
    lines = S["edges"]
    if lines:
        sh = _shader("POLYLINE_UNIFORM_COLOR")
        r = bpy.context.region
        sh.uniform_float("viewportSize", (r.width, r.height))
        sh.uniform_float("lineWidth", 2.5 if S["edges"] else 1.5)
        sh.uniform_float("color", (*AI, (0.95 if S["edges"] else 0.6) * fade))
        gpu.state.depth_test_set("NONE")
        batch_for_shader(sh, "LINES", {"pos": lines}).draw(sh)
    gpu.state.depth_test_set("NONE")
    gpu.state.blend_set("NONE")


ARROW = [(x * 0.8, y * 0.8) for x, y in [(0, 0), (0, -19), (5, -14.5), (9, -23), (12.5, -21.5), (8.5, -13.2), (14.5, -13.2)]]


def _poly_tris(pts):
    tris = geometry.tessellate_polygon([[Vector((x, y, 0)) for x, y in pts]])
    return [pts[i] for t in tris for i in t]


def _draw_2d():
    if not S["enabled"] or S["pos"] is None:
        return
    r, rv3d = bpy.context.region, bpy.context.region_data
    if rv3d is None:
        return
    p = location_3d_to_region_2d(r, rv3d, S["pos"])
    age = time.time() - S["t_event"]
    idle = not S["busy"] and age > 4
    alpha = 0.45 if idle else 1.0
    gpu.state.blend_set("ALPHA")
    sh = _shader("UNIFORM_COLOR")
    line = _shader("POLYLINE_UNIFORM_COLOR")
    line.uniform_float("viewportSize", (r.width, r.height))
    # selection box: projected bounds of the focus geometry, eased toward its target every frame
    now = time.time()
    dt = min(0.1, now - S["t_draw"]) if S["t_draw"] else 0.016
    S["t_draw"] = now
    tgt = None
    if S["focus"]:
        pts = [location_3d_to_region_2d(r, rv3d, q) for q in S["focus"][::max(1, len(S["focus"]) // 400)]]
        pts = [q for q in pts if q is not None]
        if pts:
            m = 7
            tgt = [min(q.x for q in pts) - m, min(q.y for q in pts) - m, max(q.x for q in pts) + m, max(q.y for q in pts) + m]
            if tgt[2] - tgt[0] < 24:
                c = (tgt[0] + tgt[2]) / 2; tgt[0], tgt[2] = c - 12, c + 12
            if tgt[3] - tgt[1] < 24:
                c = (tgt[1] + tgt[3]) / 2; tgt[1], tgt[3] = c - 12, c + 12
    if tgt:
        cur = S["rect"] or tgt
        k = 1 - math.exp(-dt * 22 * S["speed"])
        S["rect"] = [a + (b - a) * k for a, b in zip(cur, tgt)]
        if any(abs(a - b) > 0.5 for a, b in zip(S["rect"], tgt)):
            _kick()
    rect_alpha = alpha * (1.0 if S["busy"] else max(0.0, 1 - max(0.0, age - 2.5) / 1.5))
    if S["rect"] and rect_alpha > 0.01:
        x0r, y0r, x1r, y1r = S["rect"]
        frame = [(x0r, y0r), (x1r, y0r), (x1r, y1r), (x0r, y1r), (x0r, y0r)]
        line.uniform_float("lineWidth", 1.4)
        line.uniform_float("color", (*AI, 0.95 * rect_alpha))
        batch_for_shader(line, "LINE_STRIP", {"pos": frame}).draw(line)
        xm, ym = (x0r + x1r) / 2, (y0r + y1r) / 2
        line.uniform_float("color", (*AI, 0.95 * rect_alpha))
        batch_for_shader(line, "LINES", {"pos": [(xm, y1r), (xm, y1r + 14)]}).draw(line)
        hs = 3.5
        handles = [(x0r, y0r), (xm, y0r), (x1r, y0r), (x1r, ym), (x1r, y1r), (xm, y1r), (x0r, y1r), (x0r, ym)]
        quads = []
        for hx, hy in handles:
            quads += [(hx - hs, hy - hs), (hx + hs, hy - hs), (hx + hs, hy + hs), (hx - hs, hy - hs), (hx + hs, hy + hs), (hx - hs, hy + hs)]
        ring = [(xm + 4 * math.cos(a / 12 * 2 * math.pi), y1r + 18 + 4 * math.sin(a / 12 * 2 * math.pi)) for a in range(13)]
        sh.uniform_float("color", (1, 1, 1, rect_alpha))
        batch_for_shader(sh, "TRIS", {"pos": quads}).draw(sh)
        line.uniform_float("lineWidth", 1.2)
        batch_for_shader(line, "LINES", {"pos": [x for hx, hy in handles for x in ((hx - hs, hy - hs), (hx + hs, hy - hs), (hx + hs, hy - hs), (hx + hs, hy + hs), (hx + hs, hy + hs), (hx - hs, hy + hs), (hx - hs, hy + hs), (hx - hs, hy - hs))]}).draw(line)
        batch_for_shader(line, "LINE_STRIP", {"pos": ring}).draw(line)
        p = Vector((x1r + 2, y0r - 2))  # cursor + badge ride on the box's corner
    elif p is None:
        return
    if p is None:
        gpu.state.blend_set("NONE")
        return
    # pulse ring while working
    if S["busy"]:
        ph = (time.time() * 1.6) % 1.0
        ring = [(p.x + (8 + 16 * ph) * math.cos(a / 24 * 2 * math.pi), p.y + (8 + 16 * ph) * math.sin(a / 24 * 2 * math.pi)) for a in range(25)]
        line.uniform_float("lineWidth", 2.0)
        line.uniform_float("color", (*AI, 0.8 * (1 - ph)))
        batch_for_shader(line, "LINE_STRIP", {"pos": ring}).draw(line)
    # the cursor itself: filled arrow + light outline
    arrow = [(p.x + x, p.y + y) for x, y in ARROW]
    sh.uniform_float("color", (*AI, alpha))
    batch_for_shader(sh, "TRIS", {"pos": _poly_tris(arrow)}).draw(sh)
    line.uniform_float("lineWidth", 1.5)
    line.uniform_float("color", (1, 1, 1, 0.9 * alpha))
    batch_for_shader(line, "LINE_STRIP", {"pos": arrow + [arrow[0]]}).draw(line)
    # badge: icon + label
    label = S["label"] if not idle else "Claude"
    detail = S["detail"] if not idle else ""
    x0, y0 = p.x + 14, p.y - 30
    font = 0
    ui = bpy.context.preferences.system.ui_scale
    blf.size(font, 12 * ui)
    tw, th = blf.dimensions(font, label)
    dw = 0
    if detail:
        blf.size(font, 10 * ui)
        dw, _ = blf.dimensions(font, detail)
    icon = icon_for(S["icon"]) if not idle else None
    isz = 16 * ui
    pad = 6 * ui
    w = pad * 2 + (isz + pad if icon else 0) + max(tw, dw)
    h = pad * 2 + max(isz, th) + (12 * ui if detail else 0)
    box = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)]
    sh.uniform_float("color", (*AI_DARK, 0.88 * alpha))
    batch_for_shader(sh, "TRIS", {"pos": [box[0], box[1], box[2], box[0], box[2], box[3]]}).draw(sh)
    sh.uniform_float("color", (*AI, alpha))
    batch_for_shader(sh, "TRIS", {"pos": [(x0, y0), (x0 + 3 * ui, y0), (x0 + 3 * ui, y0 + h), (x0, y0), (x0 + 3 * ui, y0 + h), (x0, y0 + h)]}).draw(sh)
    tx = x0 + pad + 2 * ui
    ty_top = y0 + h - pad
    if icon:
        ix, iy = tx, ty_top - isz
        segs = []
        for pl in icon:
            for a, b in zip(pl, pl[1:]):
                segs += [(ix + a[0] * isz, iy + a[1] * isz), (ix + b[0] * isz, iy + b[1] * isz)]
        line.uniform_float("lineWidth", 1.6)
        line.uniform_float("color", (1.0, 0.82, 0.7, alpha))
        batch_for_shader(line, "LINES", {"pos": segs}).draw(line)
        tx += isz + pad
    blf.size(font, 12 * ui)
    blf.color(font, 1, 1, 1, alpha)
    blf.position(font, tx, ty_top - max(isz, th) / 2 - th / 2 + 2 * ui, 0)
    blf.draw(font, label)
    if detail:
        blf.size(font, 10 * ui)
        blf.color(font, 1.0, 0.8, 0.7, 0.85 * alpha)
        blf.position(font, x0 + pad + 2 * ui, y0 + pad, 0)
        blf.draw(font, detail)
    gpu.state.blend_set("NONE")


def register():
    if bpy.app.background or S["handles"]:
        return
    S["handles"] = [bpy.types.SpaceView3D.draw_handler_add(_draw_3d, (), "WINDOW", "POST_VIEW"),
                    bpy.types.SpaceView3D.draw_handler_add(_draw_2d, (), "WINDOW", "POST_PIXEL")]
    _kick()


def unregister():
    for h in S["handles"]:
        try:
            bpy.types.SpaceView3D.draw_handler_remove(h, "WINDOW")
        except Exception:
            pass
    S["handles"] = []
    try:
        if bpy.app.timers.is_registered(_tick):
            bpy.app.timers.unregister(_tick)
    except Exception:
        pass
