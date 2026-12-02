"""Blender MCP — an MCP server inside Blender, designed for AI modelling (modifier-first, semantic selection, sees its renders)."""
bl_info = {
    "name": "Blender MCP (AI modelling)",
    "author": "Lu + Claude",
    "version": (0, 1, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > MCP",
    "description": "Hosts an MCP server (http://127.0.0.1:9877/mcp) so AI agents can model with Blender's real workflow",
    "category": "Development",
}

import bpy
from . import server, overlay


def _prefs():
    try:
        return bpy.context.preferences.addons[__package__].preferences
    except Exception:
        return None


class MCPPrefs(bpy.types.AddonPreferences):
    bl_idname = __package__
    port: bpy.props.IntProperty(name="Port", default=server.DEFAULT_PORT, min=1024, max=65535)
    autostart: bpy.props.BoolProperty(name="Start server when Blender starts", default=True)

    def draw(self, ctx):
        self.layout.prop(self, "port")
        self.layout.prop(self, "autostart")
        self.layout.label(text=f"Token file: {server.TOKEN_FILE}")


class MCP_OT_toggle(bpy.types.Operator):
    bl_idname = "mcp.toggle"
    bl_label = "Start/Stop MCP server"

    def execute(self, ctx):
        if server.state["running"]:
            server.stop()
        else:
            p = _prefs()
            server.start(p.port if p else server.DEFAULT_PORT)
        return {"FINISHED"}


class MCP_OT_copy_cmd(bpy.types.Operator):
    bl_idname = "mcp.copy_claude_cmd"
    bl_label = "Copy 'claude mcp add' command"

    def execute(self, ctx):
        port = server.state["port"] or server.DEFAULT_PORT
        ctx.window_manager.clipboard = (f'claude mcp add --scope user --transport http blender http://127.0.0.1:{port}/mcp '
                                        f'--header "Authorization: Bearer {server.token()}"')
        self.report({"INFO"}, "copied")
        return {"FINISHED"}


def _upd(self, ctx):
    overlay.S["enabled"] = ctx.window_manager.mcp_overlay
    overlay.S["watch"] = ctx.window_manager.mcp_watch
    overlay.S["speed"] = ctx.window_manager.mcp_speed
    overlay._redraw()


class MCP_PT_panel(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "MCP"
    bl_label = "AI (MCP server)"

    def draw(self, ctx):
        col = self.layout.column()
        on = server.state["running"]
        col.label(text=f"● :{server.state['port']}/mcp  ({server.state['calls']} calls)" if on else "○ off",
                  icon="LINKED" if on else "UNLINKED")
        row = col.row(align=True)
        row.operator("mcp.toggle", text="Stop" if on else "Start")
        row.operator("mcp.copy_claude_cmd", text="", icon="COPYDOWN")
        wm = ctx.window_manager
        row = col.row(align=True)
        row.prop(wm, "mcp_overlay", text="AI cursor", toggle=True, icon="RESTRICT_SELECT_OFF")
        row.prop(wm, "mcp_watch", text="Animate", toggle=True, icon="PLAY")
        if wm.mcp_watch:
            col.prop(wm, "mcp_speed", text="Speed", slider=True)
        if server.state["log"]:
            box = col.box()
            box.scale_y = 0.7
            for line in server.state["log"][-12:]:
                box.label(text=line)


classes = (MCPPrefs, MCP_OT_toggle, MCP_OT_copy_cmd, MCP_PT_panel)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.mcp_overlay = bpy.props.BoolProperty(default=True, update=_upd, description="Show the AI's cursor, tool icons and highlights")
    bpy.types.WindowManager.mcp_watch = bpy.props.BoolProperty(default=True, update=_upd, description="Animate each AI step (extrudes grow, objects pop in, modifier values ramp)")
    bpy.types.WindowManager.mcp_speed = bpy.props.FloatProperty(default=1.0, min=0.2, max=4.0, update=_upd)
    overlay.register()
    p = _prefs()
    if (p is None or p.autostart) and not bpy.app.background:  # headless runs use headless.py's loop
        try:
            server.start(p.port if p else server.DEFAULT_PORT)
        except OSError as e:
            print(f"[blender-mcp] could not start: {e} (another Blender already serving?)")


def unregister():
    server.stop()
    overlay.unregister()
    for k in ("mcp_overlay", "mcp_watch", "mcp_speed"):
        if hasattr(bpy.types.WindowManager, k):
            delattr(bpy.types.WindowManager, k)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
