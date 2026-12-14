---
venue: ICRA
year: 2025
repo: fcladera__EvMAPPER
url: https://github.com/fcladera/EvMAPPER
commit: b9d0fc9
paper: "EvMAPPER: High-Altitude Orthomapping with Event Cameras"
languages: Python, Jupyter Notebook
ros: ROS 2 Jazzy (bags recorded with ROS 2 Iron)
upstream_docker: none
replication_files: CLAUDE.md, Dockerfile, .dockerignore, docker/run_demo.sh, docker/fetch_sample.sh, docker/recover_mcap.py, docker/run_notebook.py, docker/run_synchronizer.py, docker/fetch_reference.py, docker/compare_sync.py, docker/event_frames.py, docker/extract_msgs.py, docker/msgs/{vectornav_msgs,sf000_driver}
base_image: ros:jazzy-ros-base
gpu_required: "no"
data: downloaded prefixes of public sequence f2.d.1 (2.5 GB raw bag + 2 GB synchronized bag + 249 MB of chunks of the synchronized bag)
demo: offset_computation notebook on the raw bag prefix -> bag_synchronizer.py -> comparison with the authors' published synchronized bag -> sync_verification notebook -> event_extractor.py + event/RGB frames
run_command: docker build -t osrr/fcladera__evmapper:demo . && docker run --rm --name osrr_evmapper --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void -e ROS_DOMAIN_ID=75 -v <data>:/data osrr/fcladera__evmapper:demo
result: partial
result_detail: "f2.d.1 (first 9.6 s after the sync pattern): sync pattern found in all sensors (gaps within -5.1..+0.6 us of golden), EC offset 6.447245 s = authors' bag start; our synchronized bag identical to the published one (20,556 messages, 0 ns timestamp diff; all 20,077 non-image messages equal field by field; 3 sampled FLIR images pixel-identical); sync_verification OK except SF000 range-rate warning (same in authors' bag); 5.5 M events extracted (27.6 Mev/s). Orthomosaics (E2VID + ODM) not in repo, not reproduced"
fixes: offset_computation.ipynb has every BAG line commented out (inject path, run with nbclient); vectornav_msgs and sf000_driver not packaged (extracted .msg from bag schemas, built with colcon); truncated MCAP prefixes rewritten with summary (recover_mcap.py); rosbag2_py.TopicMetadata needs id on Jazzy (runpy wrapper); IPython 9 incompatible with Ubuntu matplotlib 3.6 (pin ipython 8.31); synchronized bag is topic-ordered, so reference chunks fetched through the MCAP chunk index; dataset server rejects Python urllib (use curl)
image_size: 2.15 GB
build_minutes: 5
work_minutes: 45
date: "2026-12-14"
---

## Summary

The repository holds the hardware (CAD, synchronization PCB, F9P config) and the **data-processing
code** of EvMAPPER: the multi-sensor time synchronization (`Notebooks/offset_computation.ipynb`,
`ha_python_utils/bag_synchronizer.py`, `Notebooks/sync_verification.ipynb`), event export for E2VID
(`event_extractor.py`) and the RGB/E2VID frame selection for OpenDroneMap (`image_extractor.ipynb`).
The orthomapping itself (E2VID reconstruction, ODM orthomosaics, fusion, comparison against ground
truth) uses external tools and is not in the repository.

The dataset is public (https://tnl.treescope.org/EvMAPPER/, 14 sequences, raw bags 85-311 GB). The
demo fetches the first 2.5 GB of the raw bag of sequence f2.d.1 by HTTP range request and runs the
authors' pipeline on it. The sync pattern is found in all four clocks (FLIR, VN100, event camera,
u-blox). The resulting synchronized bag matches the authors' published synchronized bag exactly:
0 ns timestamp difference on all 20,556 messages of the 10 topics, identical field values for all non-image messages, and identical pixels for the FLIR images checked. The
repository's verification notebook passes except for a range-sensor rate warning that the authors'
own bag has too. `event_extractor.py` runs on the synchronized bag. CPU only, no GPU needed.

Result **partial**: everything the repository contains was replicated, with an exact match to the
published intermediate data. The paper's headline results (orthomosaic quality and success rates
for events vs RGB vs fusion) depend on E2VID and ODM steps that are not released and were not run.

## Repository

- `ha_python_utils/`: `constants.py` (topics, 50 Hz trigger, golden gap durations of the sync
  pattern), `bag_reader.py` (rosbag2_py + mcap summary), `bag_synchronizer.py`,
  `event_extractor.py`.
- `Notebooks/`: `offset_computation.ipynb`, `sync_verification.ipynb`, `image_extractor.ipynb`,
  `video_generator.ipynb` (stale, imports a missing `bag_reader_ros2`).
- `CAD/`, `PCB/`, `Configs/`: hardware, not runnable.
- No Dockerfile, no requirements beyond a poetry `pyproject.toml` for the notebooks; it needs ROS 2
  with `event_camera_py`, `event_camera_msgs`, `flir_camera_msgs`, `ublox_msgs`, `vectornav_msgs`
  and the authors' private `sf000_driver` messages.

## Steps

1. Read the code and the paper (arXiv 2409.18120). The project page links the dataset server. Each
   sequence has `01.raw.bag` (85-311 GB) and `02.synchronized` (58-106 GB). Some raw files (f1.d.1,
   f1.d.2 metadata) return HTTP 403. f2.d.1 works and supports range requests.
2. From the synchronized-bag metadata: start time 6.447 s and duration 615.6 s against 623.0 s raw,
   so the sync pattern ends about 7.4 s into the raw recording (~180 MB/s). A 2.5 GB raw prefix
   covers 17 s.
3. Message types: the MCAP files embed `ros2msg` schemas. `docker/extract_msgs.py` dumped them, and
   `vectornav_msgs` (CommonGroup, InsStatus) and `sf000_driver` (RangeMessage) are vendored as
   colcon packages. The others come from the Jazzy apt packages. The bags carry RIHS01 type hashes
   (ROS 2 Iron or later), so the image uses ROS 2 Jazzy.
4. Truncated MCAP files have no summary, and `BagReader` calls `get_summary()`. `recover_mcap.py`
   streams the complete chunks into a new MCAP with summary and statistics: 18,671 messages, 17 s.
5. `offset_computation.ipynb` is committed with **every** `BAG = Path(...)` line commented out
   (NameError as is). `run_notebook.py` appends the assignment and executes the notebook with
   nbclient. First failure:
   `ImportError: cannot import name 'backend2gui' from 'IPython.core.pylabtools'` (IPython 9 with
   Ubuntu matplotlib 3.6). Fixed by pinning `ipython==8.31.0`. The notebook then wrote
   `sync_info.yaml`.
6. `bag_synchronizer.py` failed on Jazzy:
   `TypeError: __init__(): incompatible constructor arguments ... TopicMetadata(id: int, name: str, ...)`.
   `run_synchronizer.py` wraps `rosbag2_py.TopicMetadata` to add an `id` and runs the unmodified
   script with `runpy`.
7. First comparison with the published synchronized bag: its 2 GB prefix only contained FLIR
   topics, because the synchronizer writes sensor after sensor (FLIR, events, range, IMU, GPS).
   `fetch_reference.py` reads the footer and summary of the 87.1 GB file by range request (55,823
   chunk indexes) and fetches only the 278 chunks (249 MB) of the other topics that start before
   our end time. Python `urllib` gets HTTP 403 from the server, so it calls curl.
8. A byte-level comparison showed differences in the IMU, magnetometer, event and GPS payloads.
   Decoding showed they are CDR alignment-padding bytes (uninitialized) and, for NavSatFix,
   `status.status` = -2 on Jazzy (new `STATUS_UNKNOWN` default) against 0 on Iron. All field values
   are equal. `compare_sync.py` now compares deserialized messages and normalizes that one default.
9. `sync_verification.ipynb`: all timestamp assertions pass. The rate check reports
   `/sf000/range - 12 lost triggers`, with an average of 61.999 Hz against a target of 62.63 Hz
   (1 % tolerance). The SF000 is not on the trigger line, and the published bag has exactly the same
   range messages (step 4b). The demo reports this warning but does not fail on it; a rate error on
   any other sensor fails the demo.
10. Event extraction: the first cut, 0.5 s at t = 8.5 s, held only 609 events because the UAV is
    static on the ground and the event camera sees almost nothing. Events start at about 13.6 s.
    The demo now cuts the last 0.2 s: 5.5 M events at 27.6 Mev/s. It renders 5 ms event frames (the
    paper's E2VID window) next to RGB frames, using the crop from `image_extractor.ipynb`.
11. The final clean run (new output folder, cached downloads) takes about 5 min, most of it the
    249 MB reference fetch. Build time is about 5 min.

## Result

```
Diff with golden in us: [-5.08200006  0.59800014 -2.488     ]      (FLIR)
Diff with golden in us: [-1.386 -2.37  -2.216]                      (VN100 and event camera)
Time offset pre cut: 23224461
Time offset post cut: 6447245          <- authors' synchronized bag starts at 6.447245 s
Estimated drift ns - mean: 2242.75 - min: 2046 - max: 2360 - std: 109.7   (vs GPS PPS, per s)
Gap timing comparison: EC 3245693000  FLIR 3245694272  VNAV 3245697000  UBLOX 3245727191
[reference] 87.1 GB bag, 55823 chunks; fetching 278 chunks (249 MB) ... up to t=16.027 s
[compare] /VN100T/imu                      n=  3833  max |dt| = 0 ns  3833/3833 messages identical
[compare] /VN100T/mag                      n=  3833  max |dt| = 0 ns  3833/3833 messages identical
[compare] /VN100T/pres                     n=  3833  max |dt| = 0 ns  3833/3833 messages identical
[compare] /VN100T/temp                     n=  3833  max |dt| = 0 ns  3833/3833 messages identical
[compare] /event_camera/events             n=  3153  max |dt| = 0 ns  3153/3153 messages identical
[compare] /event_camera/trigger            n=   479  max |dt| = 0 ns  479/479 messages identical
[compare] /flir/image_raw/compressed       n=   479  max |dt| = 0 ns  pixels compared below
[compare] /flir/meta                       n=   479  max |dt| = 0 ns  479/479 messages identical
[compare] /sf000/range                     n=   587  max |dt| = 0 ns  587/587 messages identical
[compare] /ublox/fix                       n=    47  max |dt| = 0 ns  47/47 messages identical
[compare] FLIR image #0 / #239 / #478: decoded pixels identical
[compare] MATCH
[demo] sync verification: FLIR, events, IMU, GPS checks OK (SF000 range warnings: /sf000/range - 12 lost triggers detected Error checking avg frequency for /sf000/range. Target frequency: 62.63. Average frequency: 61.99907632571383 )
[events] event_extractor.py: 5535596 events (1280x720) over 0.201 s = 27.60 Mev/s, ON fraction 0.49
[events] frame 5: t=15.847 s, 113766 events in 5 ms -> .../event_vs_rgb_005.png
[demo] RESULT: PASS (outputs in /data/out_final2/f2.d.1)
```

The event frames show the paving-stone edges seen by the RGB camera. The notebook's fixed crop
does not register the two views exactly; the paper remaps RGB with the Kalibr calibration.

## How to reproduce

```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/fcladera__EvMAPPER.git
cd fcladera__EvMAPPER
docker build -t osrr/fcladera__evmapper:demo .
mkdir -p <data> && chmod a+rwX <data>        # container user is uid 1001
docker run --rm --name osrr_evmapper --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void \
  -e ROS_DOMAIN_ID=75 -v <data>:/data osrr/fcladera__evmapper:demo
```

The first run downloads about 4.7 GB from tnl.treescope.org (curl range requests; later runs reuse
`<data>/download`). Outputs go to `<data>/out/f2.d.1/`: `sync_info.yaml`,
`synchronized/synchronized_0.mcap`, executed notebooks, `cut/extracted_events/events.txt` and
`event_vs_rgb_*.png`. `-e EVMAPPER_SEQ=f2.d.4` selects another sequence (the raw files of some
sequences return HTTP 403).

## Limitations / notes

- Only the first ~9.6 s after the sync pattern of one sequence are processed, which covers the
  takeoff phase. The sync pattern is at the start of every bag, so the offset computation runs in
  full. The u-blox drift estimate uses ~14 PPS samples instead of the full flight.
- Not reproduced: E2VID reconstruction (pretrained network, external repository), ODM orthomosaics,
  RGB/event fusion, and the paper's orthomosaic quality metrics and success rates. None of these
  are in the repository, and the full sequences are 60-300 GB each.
- `image_extractor.ipynb` needs E2VID output and a `simple_recon_bernd` bag that are not published,
  so it was not run. `video_generator.ipynb` imports a missing module (`bag_reader_ros2`).
- On Jazzy, NavSatFix messages from the synchronizer get `status.status = -2` (Iron gives 0). This
  is a default of the message type, not part of the authors' code.
- Every container was run with `--cpus=3` and `NVIDIA_VISIBLE_DEVICES=void`; the build used
  `MAKEFLAGS=-j3` and `colcon --parallel-workers 3`.
