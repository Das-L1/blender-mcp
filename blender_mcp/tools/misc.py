"""python (escape hatch) + session (undo/redo/save/open/import/export/new)."""
import bpy, bmesh, ast, io, contextlib, traceback, os, math
import mathutils
from ..util import ToolError, gui_context, get_objs

_NS = {}


def _ns():
    if not _NS:
        import numpy as np
        from . import mesh as _mesh
        _NS.update(bpy=bpy, bmesh=bmesh, mathutils=mathutils, Vector=mathutils.Vector, Matrix=mathutils.Matrix,
                   Euler=mathutils.Euler, math=math, np=np, D=bpy.data, Ed=_mesh.Ed)
    _NS["C"] = bpy.context
    return _NS


def python(args):
    code = args.get("code", "")
    if not code.strip():
        raise ToolError("empty code")
    ns = _ns()
    buf = io.StringIO()
    result = None
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            tree = ast.parse(code, "<mcp>", "exec")
            last = tree.body[-1] if tree.body else None
            if isinstance(last, ast.Expr):
                tree.body = tree.body[:-1]
                exec(compile(tree, "<mcp>", "exec"), ns)
                result = eval(compile(ast.Expression(last.value), "<mcp>", "eval"), ns)
            else:
                exec(compile(tree, "<mcp>", "exec"), ns)
        except Exception:
            tb = traceback.format_exc().splitlines()
            # keep the user-code frames only
            keep, skip = [], False
            for l in tb:
                if l.startswith("  File"):
                    skip = "<mcp>" not in l
                    if skip:
                        continue
                elif skip and l.startswith("    "):
                    continue  # source line of a server-internal frame
                else:
                    skip = False
                keep.append(l)
            print("\n".join(keep[-12:]))
            return {"text": (buf.getvalue()[-6000:]).rstrip(), "error": True}
    out = buf.getvalue()
    if result is not None:
        out += ("" if not out or out.endswith("\n") else "\n") + repr(result)
    out = out.rstrip()
    if len(out) > 12000:
        out = out[:6000] + f"\n… [{len(out) - 12000} chars cut] …\n" + out[-6000:]
    return out or "(ok, no output)"


IMPORTERS = {".glb": ("import_scene.gltf", "filepath"), ".gltf": ("import_scene.gltf", "filepath"),
             ".fbx": ("import_scene.fbx", "filepath"), ".obj": ("wm.obj_import", "filepath"),
             ".stl": ("wm.stl_import", "filepath"), ".ply": ("wm.ply_import", "filepath"),
             ".usd": ("wm.usd_import", "filepath"), ".usdz": ("wm.usd_import", "filepath"), ".usdc": ("wm.usd_import", "filepath"),
             ".abc": ("wm.alembic_import", "filepath"), ".svg": ("import_curve.svg", "filepath"),
             ".vrm": ("import_scene.vrm", "filepath")}
EXPORTERS = {".glb": ("export_scene.gltf", {"export_format": "GLB"}), ".gltf": ("export_scene.gltf", {"export_format": "GLTF_SEPARATE"}),
             ".fbx": ("export_scene.fbx", {}), ".obj": ("wm.obj_export", {}), ".stl": ("wm.stl_export", {}),
             ".ply": ("wm.ply_export", {}), ".usd": ("wm.usd_export", {}), ".usdc": ("wm.usd_export", {}), ".abc": ("wm.alembic_export", {})}


def _op(path):
    cat, nm = path.split(".")
    return getattr(getattr(bpy.ops, cat), nm)


def _ctx():
    g = gui_context()
    return bpy.context.temp_override(window=g[0], area=g[1], region=g[2]) if g else contextlib.nullcontext()


def session(args):
    a = args.get("action")
    if a in ("undo", "redo"):
        if bpy.app.background:
            raise ToolError("undo/redo needs the GUI (headless has no undo stack). Use save/open checkpoints instead")
        n = int(args.get("steps", 1))
        g = gui_context()
        op = bpy.ops.ed.undo if a == "undo" else bpy.ops.ed.redo
        done = 0
        with bpy.context.temp_override(window=g[0], area=g[1], region=g[2]):
            for _ in range(n):
                if not op.poll():
                    break
                op()
                done += 1
        if not done:
            raise ToolError(f"nothing to {a}" + (" (redo history is cleared by any new change)" if a == "redo" else ""))
        return f"{a} ×{done}" + (f" (only {done} of {n} available)" if done < n else "")
    if a == "history":
        if bpy.app.background:
            return "headless: no undo history"
        wm = bpy.context.window_manager
        try:
            names = [s.name for s in wm.undo_history_items] if hasattr(wm, "undo_history_items") else []
        except Exception:
            names = []
        return "undo history (old→new): " + " | ".join(names[-20:]) if names else "undo history not exposed; use undo steps:n"
    if a == "save":
        p = args.get("path")
        with _ctx():
            if p:
                p = os.path.expanduser(p)
                bpy.ops.wm.save_as_mainfile(filepath=p, copy=bool(args.get("copy", False)))
            else:
                if not bpy.data.filepath:
                    raise ToolError("file never saved; give path")
                bpy.ops.wm.save_mainfile()
        return f"saved {p or bpy.data.filepath}" + (" (copy/checkpoint)" if args.get("copy") else "")
    if a == "open":
        p = os.path.expanduser(args["path"])
        if not os.path.exists(p):
            raise ToolError(f"no such file {p}")
        with _ctx():
            bpy.ops.wm.open_mainfile(filepath=p)
        return f"opened {p}"
    if a == "new":
        with _ctx():
            bpy.ops.wm.read_homefile(use_empty=bool(args.get("empty", True)))
        return "new file" + (" (empty)" if args.get("empty", True) else "")
    if a == "import":
        p = os.path.expanduser(args["path"])
        if not os.path.isfile(p):
            raise ToolError(f"no such file {p}")
        ext = os.path.splitext(p)[1].lower()
        if ext not in IMPORTERS:
            raise ToolError(f"no importer for {ext}: {list(IMPORTERS)}")
        before = set(bpy.data.objects)
        with _ctx():
            _op(IMPORTERS[ext][0])(filepath=p, **(args.get("options") or {}))
        new = [o.name for o in bpy.data.objects if o not in before]
        return f"imported {len(new)} objects: {', '.join(new[:30])}"
    if a == "export":
        p = os.path.expanduser(args["path"])
        ext = os.path.splitext(p)[1].lower()
        if ext not in EXPORTERS:
            raise ToolError(f"no exporter for {ext}: {list(EXPORTERS)}")
        opname, kw = EXPORTERS[ext]
        kw = dict(kw, **(args.get("options") or {}))
        objs = get_objs(args["obj"]) if args.get("obj") else None
        if objs:
            for o in bpy.context.view_layer.objects:
                o.select_set(o in objs)
            key = "use_selection" if "gltf" in opname or "fbx" in opname else "export_selected_objects"
            kw[key] = True
        with _ctx():
            _op(opname)(filepath=p, **kw)
        return f"exported {'selection' if objs else 'scene'} → {p} ({os.path.getsize(p) // 1024} KB)"
    raise ToolError("action: undo|redo|history|save|open|new|import|export")
