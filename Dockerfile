#### Headless, CPU-only replication image for EvMAPPER (ICRA 2025):
#### time synchronization of the high-altitude event camera + RGB + IMU + GPS + range dataset.
####
#### ROS 2 Jazzy (Ubuntu 24.04; the dataset bags carry RIHS01 type hashes, i.e. were recorded
#### with ROS 2 >= Iron). event_camera_py / event_camera_msgs / flir_camera_msgs / ublox_msgs come
#### from the ROS apt repository; vectornav_msgs and sf000_driver (not packaged) are vendored in
#### docker/msgs/, extracted from the schemas embedded in the dataset MCAP files.
####
#### Build (from the repository root):
####   docker build -t osrr/fcladera__evmapper:demo .
####
#### Run the demo (downloads ~4.5 GB of the public dataset with HTTP range requests on the
#### first run: the first 2.5 GB of the raw bag and the first 2 GB of the authors' synchronized
#### bag of sequence f2.d.1; keep them by mounting a host folder on /data):
####   docker run --rm --name osrr_evmapper --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void \
####     -e ROS_DOMAIN_ID=75 -v <data>:/data osrr/fcladera__evmapper:demo
#### It (1) runs Notebooks/offset_computation.ipynb on the raw bag prefix (sync pattern search for
#### FLIR, VN100, event camera, u-blox), (2) runs ha_python_utils/bag_synchronizer.py, (3) compares
#### the result message-by-message with the authors' published synchronized bag (fetching only
#### the needed ~250 MB of chunks through the MCAP chunk index), (4) runs the
#### checks of Notebooks/sync_verification.ipynb, (5) runs ha_python_utils/event_extractor.py on a
#### 0.2 s cut and renders 5 ms event frames next to the matching RGB frames.
#### The container runs as uid 1001: make <data> writable (chmod a+rwX <data>).
#### It prints "[demo] RESULT: PASS|FAIL" and exits 0|1. Outputs go to $EVMAPPER_OUT
#### (default /data/out). Options: -e EVMAPPER_SEQ=f2.d.1, -e RAW_BYTES=..., -e SYNC_BYTES=...
FROM ros:jazzy-ros-base

SHELL ["/bin/bash", "-c"]
ENV DEBIAN_FRONTEND=noninteractive \
    MAKEFLAGS=-j3 \
    PIP_BREAK_SYSTEM_PACKAGES=1 \
    PIP_NO_CACHE_DIR=1 \
    MPLBACKEND=Agg

RUN apt-get update && apt-get install -y --no-install-recommends \
        curl ca-certificates python3-pip python3-numpy python3-opencv python3-matplotlib \
        python3-yaml python3-scipy \
        ros-jazzy-event-camera-py ros-jazzy-event-camera-msgs ros-jazzy-event-camera-codecs \
        ros-jazzy-flir-camera-msgs ros-jazzy-ublox-msgs \
        ros-jazzy-rosbag2-py ros-jazzy-rosbag2-storage-mcap \
    && rm -rf /var/lib/apt/lists/*

# IPython 9 removed pylabtools.backend2gui, which the Ubuntu matplotlib 3.6 needs.
RUN pip3 install --ignore-installed "mcap==1.2.2" "mcap-ros2-support==0.5.5" "utm==0.8.1" \
        "nbclient==0.10.2" "nbformat==5.10.4" "ipykernel==6.29.5" \
        "ipython==8.31.0"

# Message packages that are not in the ROS apt repository.
COPY docker/msgs /opt/evmapper_ws/src
RUN source /opt/ros/jazzy/setup.bash && cd /opt/evmapper_ws && \
    colcon build --parallel-workers 3 --event-handlers console_direct- && \
    rm -rf build log

COPY . /opt/EvMAPPER
RUN chmod +x /opt/EvMAPPER/docker/*.sh && \
    useradd -m -u 1000 -s /bin/bash evmapper 2>/dev/null || useradd -m -s /bin/bash evmapper; \
    mkdir -p /data && chown evmapper /data

WORKDIR /opt/EvMAPPER
ENV EVMAPPER_DATA=/data
USER evmapper
CMD ["/opt/EvMAPPER/docker/run_demo.sh"]
