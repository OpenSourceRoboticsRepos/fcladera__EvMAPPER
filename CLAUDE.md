# CLAUDE.md

This file gives guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

EvMAPPER (Cladera et al., ICRA 2025, arXiv:2409.18120): high-altitude orthomapping with an event
camera. The repository holds the **hardware and data-processing side** of the paper, not a
self-contained orthomapping program:

- `CAD/` (SolidWorks) and `PCB/` (KiCad): the sensor mount for the Falcon 4 UAV and the STM32 time
  synchronization board that inserts a fixed pattern of silences into the 50 Hz trigger line.
- `Configs/F9P/`: u-blox ZED-F9P configuration (u-center).
- `ha_python_utils/`: ROS 2 bag tools.
  - `constants.py`: topic names, trigger frequency, "golden" gap durations of the sync pattern.
  - `bag_reader.py`: `BagReader` (rosbag2_py SequentialReader + mcap summary for message counts).
  - `bag_synchronizer.py`: rewrites a raw bag into `../synchronized/` with every sensor on the event
    camera clock, using the offsets in `../sync_info.yaml`.
  - `event_extractor.py`: dumps `/event_camera/events` of a synchronized bag to E2VID text format.
- `Notebooks/`:
  - `offset_computation.ipynb`: finds the sync pattern in each sensor's own clock (FLIR camera
    meta, VN100 `timesyncin`, event camera external trigger events, u-blox TIM-TM2) and writes
    `sync_info.yaml`.
  - `sync_verification.ipynb`: asserts that a synchronized bag is consistent (counts, first stamps).
  - `image_extractor.ipynb`: selects RGB / E2VID frames above 20 m with GPS `geo.txt` for ODM.
  - `video_generator.ipynb`: RGB video from an old bag layout (stale imports).

The rest of the paper's pipeline uses external tools: E2VID (event-to-frame reconstruction, 5 ms
windows), OpenDroneMap (orthomosaics), Kalibr (calibration). They are not in this repository.

Dataset: https://tnl.treescope.org/EvMAPPER/ (14 sequences, raw bags 85-311 GB, synchronized bags
58-106 GB, MCAP). Some raw bags (e.g. f1.d.1) return HTTP 403.

## Build / run (Docker)

```
docker build -t osrr/fcladera__evmapper:demo .
docker run --rm --name osrr_evmapper --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void \
  -e ROS_DOMAIN_ID=75 -v <data>:/data osrr/fcladera__evmapper:demo
```

Image: `ros:jazzy-ros-base` + `ros-jazzy-event-camera-py`, `event-camera-msgs`, `flir-camera-msgs`,
`ublox-msgs`, `rosbag2-storage-mcap`; pip `mcap`, `mcap-ros2-support`, `utm`, `nbclient`.
`vectornav_msgs` and `sf000_driver` are not packaged: `docker/msgs/` holds them, extracted from the
schemas embedded in the dataset MCAP (`docker/extract_msgs.py`), built with colcon in the image.

## Docker demo (docker/)

- `fetch_sample.sh`: HTTP range download of the first 2.5 GB of the raw bag and 2 GB of the
  authors' synchronized bag of one sequence (default `f2.d.1`; `EVMAPPER_SEQ`, `RAW_BYTES`,
  `SYNC_BYTES`). Resumes partial downloads.
- `recover_mcap.py`: rewrites a truncated MCAP into a valid one with summary/statistics (the repo
  code needs `get_summary()`).
- `run_notebook.py`: runs a notebook with nbclient after replacing its hard-coded `BAG = Path(...)`.
- `run_synchronizer.py`: runs the unmodified `bag_synchronizer.py` on Jazzy (supplies the `id`
  argument that `rosbag2_py.TopicMetadata` requires since Jazzy).
- `fetch_reference.py`: the synchronizer writes one sensor after another, so a prefix of the
  authors' synchronized bag only holds FLIR messages; this reads the MCAP summary (chunk index) by
  range requests and fetches only the chunks of the other topics covering our time span (~250 MB).
- `compare_sync.py`: compares our synchronized bag against the authors' one (log times,
  deserialized messages, decoded FLIR pixels). Raw CDR bytes differ only in alignment padding;
  `NavSatFix.status.status` defaults to -2 on Jazzy vs 0 on Iron and is normalized.
- `event_frames.py`: runs `event_extractor.py` on the last 0.2 s of the synchronized bag (the
  sequence starts with the UAV static on the ground: almost no events) and saves 5 ms event frames
  next to the RGB frames cropped as in `image_extractor.ipynb`.
- `run_demo.sh` (default CMD): fetch -> recover -> offset_computation -> bag_synchronizer ->
  fetch_reference + compare -> sync_verification -> events; prints `[demo] RESULT: PASS|FAIL`.
  SF000 range-rate warnings of sync_verification are reported but tolerated (the sensor is not
  triggered; the authors' bag has the same readings).
- Mounted `/data` must be writable by uid 1001 (`chmod a+rwX <data>`).

Path conventions of the repository code: for a bag `<root>/raw_bag/x.mcap`, the sync file is
`<root>/sync_info.yaml` and the output `<root>/synchronized/synchronized_0.mcap`; the event
extractor writes `<root>/extracted_events/events.txt` and requires the name `synchronized_0.mcap`.
