#!/usr/bin/env python3
"""Compare pipeline output with the synthetic ground truth; print RESULT line."""
import csv, math, sys
gt_file, est_file, avg_file, params_file, n_clusters_file, cluster_dir = sys.argv[1:7]

gt = list(csv.DictReader(open(gt_file)))
est = {}
for row in list(csv.reader(open(est_file)))[1:]:
    if row and row[0].strip():
        est[int(row[0])] = float(row[1])
avg = [float(v) for v in open(avg_file).read().strip().split(",")]
params = list(csv.reader(open(params_file)))[1:]

print("\n[demo] plot  x       y       GT(m)   est(m)  err(cm)")
errs = []
for g in gt:
    n = int(g["plot"]); h = float(g["gt_height"])
    if n in est:
        e = est[n] - h; errs.append(e)
        if n % 8 == 0:
            print("[demo] %4d %7.2f %7.2f  %6.3f  %6.3f  %+6.1f" % (n, float(g["x"]), float(g["y"]), h, est[n], 100 * e))
N = len(errs)
rmse = math.sqrt(sum(e * e for e in errs) / N) if N else float("nan")
mae = sum(abs(e) for e in errs) / N if N else float("nan")
bias = sum(errs) / N if N else float("nan")

# plot segmentation (voting scheme): compare voted orientation / dims with GT plot geometry
yaw_gt = float(gt[0]["yaw"]); L = float(gt[0]["length"]); S = float(gt[0]["width"])
d = (avg[0] - yaw_gt + math.pi / 2) % math.pi - math.pi / 2
print("\n[demo] K-means clusters written: %s (expected 112)" % open(n_clusters_file).read().strip())
# how many K-means clusters cover exactly one GT plot (assign points to nearest plot centre)
import numpy as np, open3d
C = np.array([[float(g["x"]), float(g["y"])] for g in gt])
single = 0
for i in range(int(open(n_clusters_file).read())):
    p = np.asarray(open3d.io.read_point_cloud("%s/cluster_%d.pcd" % (cluster_dir, i)).points)[:, :2]
    lab = ((p[:, None, :] - C[None]) ** 2).sum(-1).argmin(1)
    single += np.bincount(lab).max() > 0.95 * len(lab)
print("[demo] K-means clusters covering a single plot: %d/112" % single)
print("[demo] voted plot orientation %.3f rad (GT %.3f, diff %.1f deg), long side %.2f m (GT %.2f), short side %.2f m (GT %.2f)"
      % (avg[0], yaw_gt, math.degrees(d), avg[1], L, avg[2], S))
print("[demo] fill_clusters grid boxes: %d (expected 112)" % len(params))
print("[demo] heights estimated for %d/%d plots" % (N, len(gt)))
print("[demo] crop height RMSE = %.1f cm, MAE = %.1f cm, bias = %+.1f cm (paper, real 112-plot wheat field: RMSE 6.1 cm)"
      % (100 * rmse, 100 * mae, 100 * bias))
ok = N == len(gt) == 112 and len(params) == 112 and rmse < 0.10 and abs(math.degrees(d)) < 5
print("[demo] RESULT: %s" % ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
