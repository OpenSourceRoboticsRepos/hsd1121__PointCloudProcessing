# PointCloudProcessing (IROS 2020, Dhami et al.) -- crop height & plot estimation from UAV LiDAR.
#
# Build (from the repo root):
#   docker build --progress=plain -t osrr/hsd1121__pointcloudprocessing:demo .
# Run the headless demo (synthetic 112-plot field in the Kentland 28x4 layout, CPU only):
#   docker run --rm --cpus=3 --name osrr_pcp osrr/hsd1121__pointcloudprocessing:demo
#   -> prints per-plot GT vs estimated heights, RMSE, and "[demo] RESULT: PASS|FAIL"
# Interactive shell:
#   docker run --rm -it --cpus=3 osrr/hsd1121__pointcloudprocessing:demo bash
#
# The paper's datasets (Google Drive links in README) return 404, so the demo generates
# a synthetic field (docker/gen_field.py) and runs the upstream pipeline on it:
#   segment.py (K-means) -> voting_scheme (OBB per cluster) -> voting.py (vote) ->
#   fill_clusters (grid of plot boxes) -> cluster_height_estimate (RANSAC ground + max dist)
# Upstream code hardcodes /home/user01/Data and /home/naik/Data; those paths are created
# (and symlinked) inside the image instead of editing the sources.
FROM osrf/ros:noetic-desktop-full

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        ros-noetic-pcl-ros ros-noetic-pcl-conversions ros-noetic-octomap-ros \
        ros-noetic-eigen-conversions ros-noetic-tf-conversions ros-noetic-cmake-modules \
        python3-pip python3-catkin-tools xvfb xauth libgl1-mesa-dri procps \
    && rm -rf /var/lib/apt/lists/*

# Python deps of "Python Scripts/" (pip 20 on focal cannot see open3d manylinux2014 wheels)
# (segment.py uses KMeans(n_jobs=...), removed in sklearn 1.0)
RUN python3 -m pip install --no-cache-dir "pip==23.3.2" && \
    python3 -m pip install --no-cache-dir --ignore-installed PyYAML "numpy<1.25" "scikit-learn==0.24.2" "open3d==0.13.0" \
        "opencv-python-headless==4.8.1.78" UliEngineering

WORKDIR /catkin_ws
COPY point_cloud_processing /catkin_ws/src/point_cloud_processing
# Noetic's pcl_ros no longer exports the PCL visualization/registration/segmentation libs
# (Melodic did), so the viewer tools fail to link; append them at the end of every link line.
RUN . /opt/ros/noetic/setup.sh && catkin_make -j3 -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_CXX_STANDARD_LIBRARIES="-lpcl_visualization -lpcl_registration -lpcl_segmentation -lpcl_features -lpcl_filters -lpcl_sample_consensus -lpcl_search -lpcl_kdtree -lpcl_octree -lpcl_io -lpcl_common -lvtkCommonCore-7.1 -lvtkCommonDataModel-7.1 -lvtkRenderingCore-7.1 -lvtkCommonMath-7.1 -lvtkFiltersSources-7.1 -lboost_system" \
    && ls /catkin_ws/devel/lib/point_cloud_processing | wc -l

COPY ["Python Scripts", "/opt/pcp/python_scripts"]
COPY docker /opt/pcp/docker
RUN chmod +x /opt/pcp/docker/*.sh

CMD ["/opt/pcp/docker/run_demo.sh"]
