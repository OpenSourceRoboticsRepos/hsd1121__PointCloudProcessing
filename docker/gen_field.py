#!/usr/bin/env python3
"""Synthetic UAV-LiDAR wheat field in the Kentland layout hardcoded in fill_clusters.cpp.

112 plots = 28 plots/row x 4 rows; plot centres are exactly the grid fill_clusters.cpp
generates: (-10.54 + k*1.122222 - i*3.25, -18.07222 + k*0.955555 + i*3.85).
Each plot is a 2.2 x 1.0 m rectangle (default; roughly the proportions in the paper's Fig. 5) whose long side points along the row offset
direction (yaw = atan2(3.85, -3.25)). Each plot gets a random ground-truth crop height
(the "manual measurement"); canopy returns lie near that height, stems below it, and
ground returns are visible between drill rows. Writes an ASCII PCD + GT CSV.
"""
import argparse, math
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--gt", required=True)
ap.add_argument("--seed", type=int, default=2020)
ap.add_argument("--plot-width", type=float, default=1.0, help="short side of a plot (m); plot pitch is 1.47 m")
ap.add_argument("--plot-length", type=float, default=2.2, help="long side of a plot (m); row pitch is 5.04 m. K-means (segment.py) breaks down at >= ~2.8 m")
a = ap.parse_args()
rng = np.random.default_rng(a.seed)

YAW = math.atan2(3.85, -3.25)   # long axis of each plot
L, S = a.plot_length, a.plot_width   # plot length / width (m), ~ figure 5 of the paper
SIGMA = 0.015                    # LiDAR range noise (m)

def ground_z(x, y):  # gentle undulation, the per-plot RANSAC plane must cope with it
    return 0.03 * np.sin(0.15 * x) + 0.02 * np.cos(0.2 * y)

centres, heights = [], []
for k in range(28):
    for i in range(4):
        cx = -10.54 + k * 1.122222 - i * 3.25
        cy = -18.07222222222 + k * 0.955555 + i * 3.85
        centres.append((cx, cy))
        heights.append(rng.uniform(0.45, 1.05))
centres = np.array(centres); heights = np.array(heights)

pts = []
c, s = math.cos(YAW), math.sin(YAW)
# background ground everywhere (alleys, borders)
xmin, ymin = centres.min(0) - 4; xmax, ymax = centres.max(0) + 4
n_bg = int((xmax - xmin) * (ymax - ymin) * 40)
gx = rng.uniform(xmin, xmax, n_bg); gy = rng.uniform(ymin, ymax, n_bg)
pts.append(np.c_[gx, gy, ground_z(gx, gy) + rng.normal(0, SIGMA, n_bg)])

for (cx, cy), H in zip(centres, heights):
    def place(n):
        u = rng.uniform(-L / 2, L / 2, n); v = rng.uniform(-S / 2, S / 2, n)
        return cx + c * u - s * v, cy + s * u + c * v
    # ground seen between drill rows inside the plot
    x, y = place(1200); pts.append(np.c_[x, y, ground_z(x, y) + rng.normal(0, SIGMA, x.size)])
    # canopy top (wheat heads): at most H, spread below it
    x, y = place(900); z = H - np.abs(rng.normal(0, 0.05, x.size))
    pts.append(np.c_[x, y, ground_z(x, y) + z + rng.normal(0, SIGMA, x.size)])
    # stems / leaves
    x, y = place(250); z = rng.uniform(0.2, H, x.size)
    pts.append(np.c_[x, y, ground_z(x, y) + z])

P = np.vstack(pts).astype(np.float32)
with open(a.out, "w") as f:
    f.write("# .PCD v0.7 - Point Cloud Data file format\nVERSION 0.7\nFIELDS x y z\nSIZE 4 4 4\n"
            "TYPE F F F\nCOUNT 1 1 1\nWIDTH %d\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS %d\nDATA ascii\n"
            % (len(P), len(P)))
    np.savetxt(f, P, fmt="%.4f")
with open(a.gt, "w") as f:
    f.write("plot,x,y,yaw,length,width,gt_height\n")
    for n, ((cx, cy), H) in enumerate(zip(centres, heights)):
        f.write("%d,%.4f,%.4f,%.4f,%.2f,%.2f,%.4f\n" % (n, cx, cy, YAW, L, S, H))
print("[gen_field] %d points, %d plots, GT height range %.2f-%.2f m -> %s"
      % (len(P), len(heights), heights.min(), heights.max(), a.out))
