"""Headless server: blender -b [file.blend] --python headless.py -- [--port 9877]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blender_mcp.server as s
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
port = int(argv[argv.index("--port") + 1]) if "--port" in argv else s.DEFAULT_PORT
s.serve_headless(port)
