#!/bin/sh
# restart the headless dev server (only the one started by this script)
PIDF=${TMPDIR:-/tmp}/blender-mcp-headless.pid
[ -f "$PIDF" ] && kill "$(cat "$PIDF")" 2>/dev/null && sleep 1
setsid blender -b --factory-startup ${1:+"$1"} --python "$(dirname "$0")/headless.py" > "${TMPDIR:-/tmp}/blender-mcp-headless.log" 2>&1 &
echo $! > "$PIDF"
for i in $(seq 20); do curl -s 127.0.0.1:9877/health >/dev/null && echo "up" && exit 0; sleep 0.5; done
echo "failed"; tail -20 "${TMPDIR:-/tmp}/blender-mcp-headless.log"; exit 1
