---
venue: IROS
year: 2020
repo: hsd1121__PointCloudProcessing
url: https://github.com/hsd1121/PointCloudProcessing
commit: b31a54c
paper: Crop Height and Plot Estimation for Phenotyping from Unmanned Aerial Vehicles using 3D LiDAR
languages: C++, Python
ros: ROS 1 (written for Melodic; built on Noetic)
upstream_docker: none
replication_files: CLAUDE.md, Dockerfile, docker/run_demo.sh, docker/gen_field.py, docker/run_py_headless.py, docker/compare.py
base_image: osrf/ros:noetic-desktop-full
gpu_required: "no"
data: synthetic (Kentland and Gazebo datasets on Google Drive return 404)
demo: synthetic 112-plot wheat field in the Kentland 28x4 grid -> segment.py (K-means) -> voting_scheme -> voting.py -> fill_clusters (Xvfb) -> cluster_height_estimate; compares per-plot heights and voted plot geometry with GT
run_command: docker build --progress=plain -t osrr/hsd1121__pointcloudprocessing:demo . && docker run --rm --cpus=3 --name osrr_pcp osrr/hsd1121__pointcloudprocessing:demo
result: partial
result_detail: "synthetic 112-plot field (2.2x1.0 m plots): 101/112 K-means clusters cover a single plot, voted orientation off by 0.2 deg and size 2.20x1.04 m (GT 2.20x1.00), 112/112 heights, RMSE 3.4 cm (paper 6.1 cm on real data), RESULT: PASS; with 2.8 m-long plots K-means straddles plots (15/112 single), the vote is off by 89 deg and RMSE is 24.4 cm (FAIL); real datasets 404, so the paper's number was not checked"
fixes: pip upgraded to 23.3.2 so the open3d/sklearn wheels resolve (open3d 0.13, sklearn 0.24.2 for KMeans n_jobs); --ignore-installed PyYAML; PCL visualization/registration/segmentation and VTK libs appended via CMAKE_CXX_STANDARD_LIBRARIES (Noetic pcl_ros no longer exports them); hardcoded /home/user01 and /home/naik paths created and symlinked in the container; open3d Visualizer stubbed for segment.py; fill_clusters run under xvfb-run and killed after it writes its CSV
image_size: 6.44 GB
build_minutes: 4
work_minutes: 20
date: "2026-12-06"
---

## Summary

I replicated the paper's plot-segmentation and crop-height pipeline on CPU in Docker (ROS Noetic, PCL 1.10). All 38 C++ tools build. The paper's two datasets (Kentland wheat farm, Gazebo soybean farms) are Google Drive links that now return 404, so the demo runs on a synthetic field instead.

The synthetic field is built so the hardcoded code paths apply unchanged. It uses the exact 28x4 plot grid hardcoded in `fill_clusters.cpp` (112 plots), with a random ground-truth height per plot. The upstream tools run in sequence:

1. `segment.py`: K-means.
2. `voting_scheme`: an oriented bounding box per cluster.
3. `voting.py`: a histogram vote over orientation and size.
4. `fill_clusters`: lays out the grid.
5. `cluster_height_estimate`: a RANSAC ground plane and the maximum distance from it, per plot.

On the default field (2.2 m x 1.0 m plots), the vote recovers the plot geometry and the crop height RMSE is 3.4 cm, against 6.1 cm in the paper on real data. The method is fragile, though. With more elongated plots (2.8 m), K-means splits clusters across neighbouring plots and the vote locks onto the row direction. Every box is then rotated 90 degrees and the RMSE rises to 24.4 cm.

## Repository

- `point_cloud_processing/` is a catkin package with one executable per `.cpp` (38 in total).
  - Acquisition tools need ROS topics and TF from the DJI and Velodyne drivers.
  - Offline tools read PCD files. Many write to hardcoded paths under `/home/user01/Data` or `/home/naik/Data`, and several open PCL viewers or ask for interactive y/n input.
- `Python Scripts/` holds the K-means segmentation (`segment.py`), the voting step (`voting.py`), a height estimate against a known ground plane (`height.py`), and the Gazebo farm generator (`farm_generation.py`).
- There is no launch file or README for the offline pipeline; I reconstructed the order from the code and the paper.
- No neural networks.

## Steps

1. **Data.** I tried both README links with gdown (as folders and as files) and with curl (`/drive/folders/<id>`, `/open?id=`, `embeddedfolderview`). All return HTTP 404, so no public data is left.
2. **Base image.** I chose `osrf/ros:noetic-desktop-full` (Python 3.8, PCL 1.10) over Melodic to avoid Python 3.6 wheel problems. I added the apt packages `octomap_ros`, `pcl_ros`, `xvfb` and `mesa`.
3. **pip, first attempt.** `open3d==0.17.0` was not found; only versions up to 0.13 are visible. I pinned `open3d==0.13.0`, upgraded pip to 23.3.2 with `python3 -m pip`, and pinned `scikit-learn==0.24.2`, because `segment.py` passes `KMeans(n_jobs=-1)`, which was removed in 1.0.
4. **pip, second attempt.** The install stopped at `Cannot uninstall 'PyYAML'. It is a distutils installed project`. I added `--ignore-installed PyYAML`.
5. **catkin_make.** Linking `view_single_cloud` and other viewer tools failed with `undefined reference to pcl::visualization::PCLVisualizer::PCLVisualizer(...)`. Melodic's `pcl_ros` exported every PCL library and Noetic's no longer does. I fixed it without editing upstream by appending the PCL and VTK libraries through `-DCMAKE_CXX_STANDARD_LIBRARIES=...`. All 38 binaries then built; catkin took about 2 minutes with 3 jobs.
6. **Headless pipeline.**
   - `docker/run_demo.sh` creates the hardcoded directories. It symlinks `/home/user01/Data/clusters_data.csv` to the path `voting_scheme` writes (`/home/naik/.../2-22-2020_Simulated/`).
   - `docker/run_py_headless.py` stubs `open3d.visualization.Visualizer`, because `segment.py` ends in a blocking `vis.run()`.
   - `fill_clusters` writes its CSV and then loops forever in a PCLVisualizer, so it runs under `xvfb-run` and is killed once all 113 lines of `correct_clusters_params.csv` exist.
7. **Synthetic field (`docker/gen_field.py`).**
   - Plot centres follow the `fill_clusters` formula, with the long side along the row offset direction (yaw = atan2(3.85, -3.25) = 2.273 rad).
   - Each plot has a ground-truth height drawn uniformly from 0.45-1.05 m.
   - Each plot has 1200 ground returns between drill rows, 900 canopy returns at H - |N(0, 5 cm)|, 250 stem returns, and 1.5 cm range noise.
   - Background ground covers the field at 40 points/m², on terrain undulating by ±5 cm.
   - The field has 350k points in total.
8. **Plot geometry runs.**
   - First run, 4.0 x 1.2 m plots (0.27 m gaps): FAIL. The voted orientation was 0.73 rad, along the row, and RMSE was 24 cm.
   - 4.0 x 0.9 m: same result.
   - 2.8 x 1.0 m, roughly the box proportions in the paper's Fig. 5(c): still FAIL. A diagnostic showed only 15/112 clusters cover a single plot and 87 straddle two.
   - 2.2 m and 2.0 m plots: PASS, with RMSE 3.4-3.5 cm and voted yaw within 0.2 degrees.
   - I made 2.2 m the default and kept `-e PLOT_LENGTH=2.8` as the documented failure case. The paper's Fig. 5(b) shows the same failure mode on real data: many K-means boxes are misoriented and the voting step is meant to absorb them. Here it can only do so while most clusters are correct.

## Result

Default run (load average about 7.1-7.5 on the shared host; steps 2-6 took 20 s on `--cpus=3`):

```
[gen_field] 350362 points, 112 plots, GT height range 0.45-1.05 m
[demo] averages.csv: 2.2758043,2.2035415,1.0387422
[demo] grid boxes: 112
[demo] pipeline time (steps 2-6): 20 s
[demo] plot  x       y       GT(m)   est(m)  err(cm)
[demo]    0  -10.54  -18.07   0.731   0.765    +3.4
[demo]   40    0.68   -8.52   0.461   0.489    +2.8
[demo]   96   16.39    4.86   0.936   0.982    +4.5
[demo] K-means clusters written: 112 (expected 112)
[demo] K-means clusters covering a single plot: 101/112
[demo] voted plot orientation 2.276 rad (GT 2.272, diff 0.2 deg), long side 2.20 m (GT 2.20), short side 1.04 m (GT 1.00)
[demo] fill_clusters grid boxes: 112 (expected 112)
[demo] heights estimated for 112/112 plots
[demo] crop height RMSE = 3.4 cm, MAE = 3.4 cm, bias = +3.4 cm (paper, real 112-plot wheat field: RMSE 6.1 cm)
[demo] RESULT: PASS
```

The same pipeline with `-e PLOT_LENGTH=2.8`:

```
[demo] K-means clusters covering a single plot: 15/112
[demo] voted plot orientation 0.721 rad (GT 2.272, diff -88.8 deg), long side 2.50 m (GT 2.80), short side 1.74 m (GT 1.00)
[demo] crop height RMSE = 24.4 cm, MAE = 17.9 cm, bias = +17.9 cm (paper, real 112-plot wheat field: RMSE 6.1 cm)
[demo] RESULT: FAIL
```

The +3.4 cm bias is expected from a maximum-distance estimator. It takes the maximum over about 900 noisy canopy returns, so range noise pushes it slightly above the true top.

## How to reproduce

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/hsd1121__PointCloudProcessing.git
cd hsd1121__PointCloudProcessing
docker build --progress=plain -t osrr/hsd1121__pointcloudprocessing:demo .
docker run --rm --cpus=3 --name osrr_pcp osrr/hsd1121__pointcloudprocessing:demo
# sensitivity: elongated plots break the K-means step
docker run --rm --cpus=3 --name osrr_pcp -e PLOT_LENGTH=2.8 osrr/hsd1121__pointcloudprocessing:demo
```

Build and run logs are in `/data/ecervera/replication_scratch/hsd1121__PointCloudProcessing/`: `build3.log`, `demo_final.log` and `demo_L28.log`.

## Limitations / notes

- **No real data.** Both dataset links are dead, so the paper's 6.1 cm RMSE on Kentland and its Gazebo results could not be checked. The synthetic field is idealised: uniform density, simple canopy model, and a layout that matches the hardcoded grid exactly. Its RMSE says nothing about accuracy on the real field.
- **Synthetic geometry was tuned.** I shortened the plots from 2.8 m to 2.2 m so the K-means step would work. The pipeline is sensitive to plot aspect ratio and gap size. `fill_clusters` also contains Kentland-specific constants: the grid origin and pitch, +0.03 rad on the orientation, and -0.4 m on the width.
- **Not exercised:**
  - The UAV acquisition chain: DJI and Velodyne TF broadcasters, `transform_cloud_and_save`, `concatenate_cloud`, ICP registration. These need rosbags that are not available.
  - The Gazebo farm generator `farm_generation.py`.
  - The interactive viewers.
- **Era deviation.** It builds on Noetic instead of the original Melodic. That required one link-line fix; no source changes.
- No GPU is used or needed.
