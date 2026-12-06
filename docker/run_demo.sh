#!/bin/bash
# Headless demo of the crop-height + plot-estimation pipeline on a synthetic 112-plot field.
set -eo pipefail
source /opt/ros/noetic/setup.bash
source /catkin_ws/devel/setup.bash
BIN=/catkin_ws/devel/lib/point_cloud_processing
PY=/opt/pcp/python_scripts
D=/opt/pcp/docker
export OMP_NUM_THREADS=${OMP_NUM_THREADS:-3}

# Paths hardcoded in the upstream sources
U=/home/user01/Data; N=/home/naik/Data
mkdir -p $U/PointCloud/6-4-2019 $U/PointCloud/Clusters $U/CorrectCluster $N/PointCloud/2-22-2020_Simulated
ln -sf $N/PointCloud/2-22-2020_Simulated/clusters_data.csv $U/clusters_data.csv
CLOUD=$U/PointCloud/6-4-2019/recentered.pcd

echo "[demo] 1/6 generating synthetic field"
python3 $D/gen_field.py --out $CLOUD --gt $U/gt_heights.csv ${PLOT_WIDTH:+--plot-width $PLOT_WIDTH} ${PLOT_LENGTH:+--plot-length $PLOT_LENGTH}

echo "[demo] 2/6 segment.py: z>0.15 filter + K-means (112 clusters)"
T0=$(date +%s)
python3 $D/run_py_headless.py $PY/segment.py 2>&1 | grep -v FutureWarning | tail -n 5
ls $U/PointCloud/Clusters/cluster_*.pcd | wc -l > $U/n_clusters.txt

echo "[demo] 3/6 voting_scheme: oriented bounding box per cluster"
$BIN/voting_scheme $U/PointCloud/Clusters/ 112 | tail -n 3

echo "[demo] 4/6 voting.py: vote on orientation / width / height"
python3 $D/run_py_headless.py $PY/voting.py | tail -n 8
echo "[demo] averages.csv: $(cat $U/averages.csv)"

echo "[demo] 5/6 fill_clusters: lay the plot grid (PCLVisualizer under Xvfb, stopped once CSV is written)"
rm -f $U/correct_clusters_params.csv
xvfb-run -a -s "-screen 0 1024x768x24" $BIN/fill_clusters $U/PointCloud/Clusters/ 112 > /tmp/fill.log 2>&1 &
for i in $(seq 1 120); do
  if [ -s $U/correct_clusters_params.csv ] && [ "$(wc -l < $U/correct_clusters_params.csv)" -ge 113 ]; then break; fi
  sleep 1
done
sleep 1; pkill -f "$BIN/fill_clusters" || true; pkill Xvfb || true; wait || true
echo "[demo] grid boxes: $(($(wc -l < $U/correct_clusters_params.csv) - 1))"

echo "[demo] 6/6 cluster_height_estimate: per-plot RANSAC ground plane + max distance"
echo 0.05 > $U/height_params.txt
$BIN/cluster_height_estimate $U/height_params.txt $CLOUD $U/correct_clusters_params.csv 2>&1 | tail -n 3
T1=$(date +%s)
echo "[demo] pipeline time (steps 2-6): $((T1 - T0)) s"

python3 $D/compare.py $U/gt_heights.csv $N/PointCloud/heights.csv $U/averages.csv \
        $U/correct_clusters_params.csv $U/n_clusters.txt $U/PointCloud/Clusters
