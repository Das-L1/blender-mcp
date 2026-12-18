"""MCP over Streamable HTTP (JSON responses), stdlib only. Tool calls run on Blender's main thread."""
import bpy, json, threading, queue, secrets, os, pathlib, time, base64, traceback
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from . import guide, overlay
from .util import ToolError, undo_push
from .tools import info, build, mesh, look, check, api, nodes, misc

HANDLERS = {"scene": info.scene, "inspect": info.inspect, "build": build.build, "mesh": mesh.mesh, "nodes": nodes.nodes,
            "look": look.look, "check": check.check, "api": api.api, "python": misc.python, "session": misc.session}
PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
CONFIG_DIR = pathlib.Path.home() / ".config" / "blender-mcp"
TOKEN_FILE = CONFIG_DIR / "token"
DEFAULT_PORT = 9877

state = {"httpd": None, "thread": None, "running": False, "port": None, "log": [], "calls": 0}
jobs: "queue.Queue" = queue.Queue()
MAIN = threading.main_thread()


def token():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not TOKEN_FILE.exists():
        TOKEN_FILE.write_text(secrets.token_urlsafe(24))
        os.chmod(TOKEN_FILE, 0o600)
    return TOKEN_FILE.read_text().strip()


def log(msg):
    state["log"] = (state["log"] + [time.strftime("%H:%M:%S ") + msg])[-30:]
    try:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == "VIEW_3D":
                    a.tag_redraw()
    except Exception:
        pass


# ------------------------------------------------------------------ tool execution (main thread)
def run_tool(name, args):
    t0 = time.time()
    if name not in HANDLERS:
        return {"content": [{"type": "text", "text": f"unknown tool {name}"}], "isError": True}
    is_err = False
    image = None
    overlay.busy(name, True)
    _pre_event(name, args or {})
    changed = [0]
    watch = name in guide.MUTATING and not bpy.app.background
    if watch:
        # only push an undo step if the call really changed data: a read-only python call or a
        # batch that failed before applying anything must not eat an undo step
        try:
            bpy.context.view_layer.update()  # flush updates pending from earlier calls
        except Exception:
            pass
        def _changed(scene, depsgraph):
            changed[0] += 1
        bpy.app.handlers.depsgraph_update_post.append(_changed)
    try:
        r = HANDLERS[name](args or {})
        if isinstance(r, dict):
            text, image, is_err = r.get("text", ""), r.get("image"), bool(r.get("error"))
        else:
            text = str(r)
        if name in ("build", "mesh") and "\nstopped;" in text:
            is_err = True  # partially applied; the text says which ops went through
    except ToolError as e:
        text, is_err = f"error: {e}", True
    except RuntimeError as e:
        # bpy operator failures ("Operator ... poll() failed", "Error: ...") are user-facing, not crashes
        traceback.print_exc()
        msg = str(e).strip().removeprefix("Error:").strip().splitlines()
        text, is_err = f"error in {name}: {msg[0] if msg else type(e).__name__}", True
    except Exception as e:
        traceback.print_exc()  # full trace stays in Blender's console
        tb = [l for l in traceback.format_exc().splitlines() if l.strip()]
        text, is_err = f"internal error in {name}: {type(e).__name__}: {e}\n" + "\n".join(tb[-3:-1]), True
    if watch:
        try:
            bpy.context.view_layer.update()
        except Exception:
            pass
        try:
            bpy.app.handlers.depsgraph_update_post.remove(_changed)
        except ValueError:
            pass
    overlay.busy(name, False)
    if is_err:
        overlay.event("error", "delete", detail=text.splitlines()[-1][:70] if text else "")
    if name in guide.MUTATING and (changed[0] or bpy.app.background):
        undo_push(f"{name}")
    content = [{"type": "text", "text": text}]
    if image and os.path.exists(image):
        with open(image, "rb") as f:
            mime = "image/jpeg" if image.lower().endswith((".jpg", ".jpeg")) else "image/png"
            content.append({"type": "image", "data": base64.b64encode(f.read()).decode(), "mimeType": mime})
    state["calls"] += 1
    summary = json.dumps(args)[:50] if args else ""
    log(f"{'✗' if is_err else '✓'} {name} {summary} ({time.time() - t0:.1f}s)")
    return {"content": content, "isError": is_err}


def _pre_event(name, args):
    """Show what the AI is about to do for tools that don't emit their own step events."""
    try:
        o = args.get("obj")
        o = o[0] if isinstance(o, list) and o else o
        if name == "look":
            overlay.event("look", "look", obj=o, keep=True, detail=f"{args.get('mode', 'solid')} · {','.join(args.get('views') or ['4 views']) if isinstance(args.get('views'), list) else args.get('views', '4 views')}")
        elif name == "check":
            overlay.event("check", "check", obj=o, keep=True)
        elif name == "inspect":
            overlay.event("inspect", "look", obj=o, keep=True)
        elif name == "nodes":
            t = args.get("tree", "")
            overlay.event("nodes", "nodes", obj=t.split(":", 1)[1] if t.startswith(("geo:", "gn:")) else None, detail=t)
        elif name == "python":
            overlay.event("python", "python", detail=(args.get("code", "").strip().splitlines() or [""])[0][:60])
        elif name == "api":
            overlay.event("api", "api", keep=True, detail=str(args.get("search") or args.get("type") or args.get("node") or args.get("operator") or "")[:60])
        elif name == "session":
            overlay.event(args.get("action", "session"), "session", detail=str(args.get("path", ""))[-60:])
        elif name == "scene":
            overlay.event("scene", "scene", keep=True)
    except Exception:
        pass


def on_main(fn, timeout=600):
    if threading.current_thread() is MAIN:
        return fn()
    box, done = {}, threading.Event()
    jobs.put((fn, box, done))
    if not done.wait(timeout):
        return {"content": [{"type": "text", "text": "timeout: Blender main thread busy (modal operator / render / dialog open?)"}], "isError": True}
    if "exc" in box:
        raise box["exc"]
    return box["res"]


def pump_once(block=0.0):
    try:
        fn, box, done = jobs.get(timeout=block) if block else jobs.get_nowait()
    except queue.Empty:
        return False
    try:
        box["res"] = fn()
    except BaseException as e:
        box["exc"] = e
    done.set()
    return True


def _timer():
    n = 0
    while n < 8 and pump_once():
        n += 1
    return 0.03 if state["running"] else None


# ------------------------------------------------------------------ JSON-RPC
def handle(msg):
    mid, method, params = msg.get("id"), msg.get("method", ""), msg.get("params") or {}
    if mid is None:  # notification
        return None
    try:
        if method == "initialize":
            pv = params.get("protocolVersion")
            res = {"protocolVersion": pv if pv in PROTOCOLS else PROTOCOLS[1],
                   "capabilities": {"tools": {"listChanged": False}},
                   "serverInfo": {"name": "blender", "title": "Blender (AI modelling)", "version": "0.3.0"},
                   "instructions": guide.INSTRUCTIONS + f"\nBlender {bpy.app.version_string}, {'headless' if bpy.app.background else 'GUI session (the user can see your changes live)'}."}
        elif method == "ping":
            res = {}
        elif method == "tools/list":
            res = {"tools": guide.TOOLS}
        elif method == "tools/call":
            name, args = params.get("name"), params.get("arguments") or {}
            res = on_main(lambda: run_tool(name, args))
        elif method in ("resources/list", "prompts/list"):
            res = {method.split("/")[0]: []}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
        return {"jsonrpc": "2.0", "id": mid, "result": res}
    except Exception as e:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": f"{type(e).__name__}: {e}"}}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, body=None, extra=None):
        data = json.dumps(body).encode() if body is not None else b""
        self.send_response(code)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if data:
            self.wfile.write(data)

    def _auth(self):
        origin = self.headers.get("Origin")
        if origin and not any(h in origin for h in ("://localhost", "://127.0.0.1", "://[::1]")):
            self._send(403, {"error": "bad origin"}); return False
        got = self.headers.get("Authorization", "")
        if not secrets.compare_digest(got.encode(), f"Bearer {token()}".encode()):
            self._send(401, {"error": "missing/bad bearer token (see ~/.config/blender-mcp/token)"}); return False
        return True

    def do_POST(self):
        if self.path.split("?")[0].rstrip("/") != "/mcp":
            return self._send(404, {"error": "use /mcp"})
        if not self._auth():
            return
        try:
            msg = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"null")
        except Exception:
            return self._send(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
        extra = {}
        if isinstance(msg, dict) and msg.get("method") == "initialize":
            extra["Mcp-Session-Id"] = secrets.token_hex(8)
        if isinstance(msg, list):
            out = [r for r in (handle(m) for m in msg) if r is not None]
            return self._send(200, out, extra) if out else self._send(202)
        r = handle(msg) if isinstance(msg, dict) else None
        return self._send(200, r, extra) if r is not None else self._send(202)

    def do_GET(self):
        if self.path.rstrip("/") == "/health":
            return self._send(200, {"ok": True, "blender": bpy.app.version_string, "calls": state["calls"]})
        self._send(405, {"error": "no SSE stream; POST JSON-RPC to /mcp"}, {"Allow": "POST"})

    def do_DELETE(self):
        self._send(200, {})


def start(port=DEFAULT_PORT):
    if state["running"]:
        return
    token()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.daemon_threads = True
    state.update(httpd=httpd, running=True, port=port)
    state["thread"] = threading.Thread(target=httpd.serve_forever, daemon=True)
    state["thread"].start()
    if not bpy.app.background:
        bpy.app.timers.register(_timer, first_interval=0.05, persistent=True)
    log(f"listening on 127.0.0.1:{port}/mcp")
    print(f"[blender-mcp] listening on http://127.0.0.1:{port}/mcp")


def stop():
    state["running"] = False
    if state["httpd"]:
        threading.Thread(target=state["httpd"].shutdown, daemon=True).start()
        state["httpd"].server_close()
    state["httpd"] = None
    try:
        if bpy.app.timers.is_registered(_timer):
            bpy.app.timers.unregister(_timer)
    except Exception:
        pass
    log("stopped")
    print("[blender-mcp] stopped")


def serve_headless(port=DEFAULT_PORT):
    """Blocking loop for `blender -b --python headless.py`: no timers in background mode, so pump here."""
    start(port)
    try:
        while state["running"]:
            pump_once(block=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        stop()
