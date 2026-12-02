#!/bin/sh
# (re)start a throwaway GUI Blender (factory settings, no splash) with the add-on from this repo — for testing
PIDF=${TMPDIR:-/tmp}/blender-mcp-gui.pid
[ -f "$PIDF" ] && kill "$(cat "$PIDF")" 2>/dev/null && sleep 1.5
setsid blender --factory-startup --python-expr "import bpy; bpy.context.preferences.view.show_splash=False" --python "$(dirname "$0")/gui.py" > "${TMPDIR:-/tmp}/blender-mcp-gui.log" 2>&1 &
echo $! > "$PIDF"
for i in $(seq 40); do curl -s 127.0.0.1:9877/health >/dev/null && echo up && exit 0; sleep 0.5; done; echo failed; exit 1
