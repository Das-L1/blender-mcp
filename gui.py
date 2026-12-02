"""Load the add-on straight from this repo into a GUI Blender: blender [file.blend] --python gui.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blender_mcp
blender_mcp.register()
