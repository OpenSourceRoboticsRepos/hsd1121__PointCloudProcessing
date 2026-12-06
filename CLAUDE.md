# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Code for "Crop Height and Plot Estimation for Phenotyping from Unmanned Aerial Vehicles using 3D LiDAR" (Dhami et al., IROS 2020). A UAV with a Velodyne LiDAR (DJI M600 + Velodyne VLP-16) maps a wheat field. Offline tools then split the map into plots and estimate a crop height for each plot. The paper reports an RMSE of 6.1 cm over 112 plots at the Kentland wheat farm.

The repo is a loose collection of single-file tools with hardcoded paths, not a library:

- `point_cloud_processing/` is a ROS 1 catkin package with 38 executables, one per `src/*.cpp`.
  - Acquisition, which needs ROS topics and TF: `dji_tf_broadcast`, `velodyne_tf_broadcast`, `tf_listener`, `transform_cloud_and_save`, `transform_sim_and_save`, `save_cloud`, `box_filter`, `map_height`, ... These write to `/home/user01/Data/PointCloud/<m-d-y>/` or `/home/naik/Data/...`.
  - Offline PCD tools, which take argv:
    - `concatenate_cloud`, `icp`, `voxel_filter`, `recenter_cloud`: build the map.
    - `max_height_estimate`, `plane_height_estimate`, `known_ground_plane_max_height_estimate`: single-plot height, i.e. the RANSAC ground plane plus the maximum point-to-plane distance.
    - `voting_scheme`: an oriented bounding box (PCL `MomentOfInertiaEstimation`) for each K-means cluster. It writes `clusters_data.csv`.
    - `fill_clusters`: lays the 28x4 Kentland plot grid using the voted orientation and size. The grid origin and pitch are hardcoded. It applies fudge terms of +0.03 rad and -0.4 m. It needs a PCLVisualizer and loops forever after writing `correct_clusters_params.csv`.
    - `cluster_height_estimate`: per-plot CropBox, then RANSAC plane, then max distance. It writes `/home/naik/Data/PointCloud/heights.csv`.
    - Viewers: `view_*`, `bounding_box` (an interactive y/n prompt), `cluster_extraction` (a CloudViewer).
- `Python Scripts/`:
  - `segment.py`: z > 0.15 filter, then K-means with 112 clusters, writing `cluster_i.pcd`. It ends with a blocking open3d viewer.
  - `voting.py`: histogram vote over orientation, width and height, writing `/home/user01/Data/averages.csv`.
  - `height.py`: height against a known ground plane.
  - `farm_generation.py`: Gazebo farm generator, which needs pycollada and sympy.

Plot pipeline used in the paper (and in the demo): `segment.py` -> `voting_scheme` -> `voting.py` -> `fill_clusters` -> `cluster_height_estimate`.

## Build

The package was written for ROS Melodic. It builds on Noetic only if the PCL libraries are added at link time, because Noetic's `pcl_ros` no longer exports `pcl_visualization` and related libraries:

```bash
catkin_make -j3 -DCMAKE_CXX_STANDARD_LIBRARIES="-lpcl_visualization -lpcl_registration -lpcl_segmentation ... -lvtkCommonCore-7.1 ..."
```

The full flag is in `Dockerfile`.

## Docker (replication)

```bash
docker build --progress=plain -t osrr/hsd1121__pointcloudprocessing:demo .
docker run --rm --cpus=3 --name osrr_pcp osrr/hsd1121__pointcloudprocessing:demo                      # PASS demo
docker run --rm --cpus=3 --name osrr_pcp -e PLOT_LENGTH=2.8 osrr/hsd1121__pointcloudprocessing:demo   # K-means failure case
```

- The datasets (Google Drive links in the README) return 404. `docker/gen_field.py` therefore generates a synthetic field in the exact grid that `fill_clusters.cpp` hardcodes: 112 plots, a random ground-truth height per plot, ground returns between drill rows, and a gently undulating terrain.
- `docker/run_demo.sh` creates the hardcoded `/home/user01/Data` and `/home/naik/Data` paths and the symlink between them, then runs the five pipeline steps:
  - `docker/run_py_headless.py` runs the upstream Python scripts with the open3d Visualizer stubbed.
  - `fill_clusters` runs under `xvfb-run` and is killed once its CSV is written.
- `docker/compare.py` reports per-plot GT against the estimate, RMSE, MAE and bias, the number of K-means clusters that cover a single plot, and the voted plot geometry against GT. It ends with `[demo] RESULT: PASS|FAIL`; PASS needs RMSE < 10 cm and orientation within 5 degrees.
- CPU only; the demo takes about 20 s.
