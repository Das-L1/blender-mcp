#!/bin/sh
# Build an installable extension zip (Blender: drag it into the window, or Preferences > Get Extensions > Install from Disk)
cd "$(dirname "$0")" && python3 - <<'PY'
import zipfile, pathlib
with zipfile.ZipFile("blender_mcp.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for p in pathlib.Path("blender_mcp").rglob("*"):
        if p.is_file() and "__pycache__" not in p.parts:
            z.write(p, p.relative_to("blender_mcp"))
print("built", pathlib.Path("blender_mcp.zip").resolve())
PY
