#!/usr/bin/env python3
"""Run an upstream Python script with open3d's interactive Visualizer stubbed out
(segment.py ends with vis.run(), which blocks forever in a headless container)."""
import runpy, sys
import open3d

class _NoVis:
    def __init__(self, *a, **k): pass
    def __getattr__(self, name): return lambda *a, **k: True

open3d.visualization.Visualizer = _NoVis
open3d.visualization.draw_geometries = lambda *a, **k: None
script = sys.argv[1]
sys.argv = sys.argv[1:]
runpy.run_path(script, run_name="__main__")
