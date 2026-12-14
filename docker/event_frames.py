#!/usr/bin/env python3
"""Run ha_python_utils/event_extractor.py on a short cut of a synchronized bag
and render event frames next to the time-matched RGB frames.

Usage: event_frames.py <synchronized_0.mcap> <out_dir> [cut_seconds]

1. Copies the last <cut_seconds> (default 0.2 s; the sequence starts with the
   UAV static on the ground, where the event camera sees almost nothing) of
   /event_camera/events and /flir/image_raw/compressed into
   <out_dir>/cut/synchronized/synchronized_0.mcap (event_extractor.py only
   accepts files with that name).
2. Runs the repository's event_extractor.py on it (E2VID text format).
3. Accumulates 5 ms of events (the window used for the paper's E2VID
   reconstructions) around three RGB frames, and writes PNGs with the RGB
   frame cropped/resized to the event camera field of view as in
   Notebooks/image_extractor.ipynb.
"""
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import rosbag2_py
from mcap.reader import make_reader

EC = "/event_camera/events"
FLIR = "/flir/image_raw/compressed"
REPO = Path(__file__).resolve().parents[1]


def options(uri):
    return (rosbag2_py.StorageOptions(uri=str(uri), storage_id="mcap"),
            rosbag2_py.ConverterOptions(input_serialization_format="cdr",
                                        output_serialization_format="cdr"))


def cut_bag(src, dst_dir, skip_s, cut_s):
    reader = rosbag2_py.SequentialReader()
    reader.open(*options(src))
    types = {t.name: t for t in reader.get_all_topics_and_types()}
    reader.set_filter(rosbag2_py.StorageFilter(topics=[EC, FLIR]))
    writer = rosbag2_py.SequentialWriter()
    writer.open(*options(dst_dir))
    for topic in (EC, FLIR):
        writer.create_topic(types[topic])
    t0, images, n = None, [], 0
    while reader.has_next():
        topic, data, t = reader.read_next()
        t0 = t if t0 is None else t0
        if t < t0 + skip_s * 1e9:
            continue
        if t > t0 + (skip_s + cut_s) * 1e9:
            break
        writer.write(topic, data, t)
        n += 1
        if topic == FLIR:
            images.append((t, data))
    del writer
    return n, images


def crop_rgb_image(rgb_image):
    """Same crop as Notebooks/image_extractor.ipynb (RGB -> event camera FoV)."""
    half = cv2.resize(rgb_image, (1450, 1088))
    return half[168:168 + 720, 122:122 + 1280]


def main():
    bag, out = Path(sys.argv[1]), Path(sys.argv[2])
    cut_s = float(sys.argv[3]) if len(sys.argv) > 3 else 0.2
    with open(bag, "rb") as f:
        stats = make_reader(f).get_summary().statistics
    skip_s = (stats.message_end_time - stats.message_start_time) / 1e9 - cut_s - 0.1
    cut_dir = out / "cut" / "synchronized"
    if cut_dir.exists():
        for f in cut_dir.iterdir():
            f.unlink()
        cut_dir.rmdir()
    n, images = cut_bag(bag, cut_dir, skip_s, cut_s)
    print(f"[events] cut bag: {n} messages, {len(images)} RGB frames -> {cut_dir}")
    subprocess.run([sys.executable, str(REPO / "ha_python_utils" / "event_extractor.py"),
                    "--input_bag", str(cut_dir / "synchronized_0.mcap")],
                   check=True, cwd=str(REPO / "ha_python_utils"), stdout=subprocess.DEVNULL)
    txt = out / "cut" / "extracted_events" / "events.txt"
    with open(txt) as f:
        width, height = map(int, f.readline().split())
        ev = np.array(f.read().split(), dtype=np.float64).reshape(-1, 4)
    t, x, y, p = ev[:, 0], ev[:, 1].astype(int), ev[:, 2].astype(int), ev[:, 3].astype(int)
    assert np.all(np.diff(t) >= 0), "event timestamps not monotonic"
    duration = t[-1] - t[0]
    print(f"[events] event_extractor.py: {len(t)} events ({width}x{height}) over {duration:.3f} s "
          f"= {len(t) / max(duration, 1e-9) / 1e6:.2f} Mev/s, ON fraction {p.mean():.2f}")
    from rclpy.serialization import deserialize_message
    from sensor_msgs.msg import CompressedImage
    written = 0
    for k in sorted({0, len(images) // 2, len(images) - 1}):
        stamp_ns, data = images[k]
        msg = deserialize_message(data, CompressedImage)
        bayer = cv2.imdecode(np.frombuffer(msg.data, np.uint8), cv2.IMREAD_UNCHANGED)
        rgb = crop_rgb_image(cv2.cvtColor(bayer, cv2.COLOR_BayerRG2BGR))
        ts = stamp_ns / 1e9
        sel = (t >= ts) & (t < ts + 0.005)
        frame = np.full((height, width), 128, np.int32)
        np.add.at(frame, (y[sel], x[sel]), np.where(p[sel] > 0, 40, -40))
        frame = cv2.cvtColor(np.clip(frame, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
        path = out / f"event_vs_rgb_{k:03d}.png"
        cv2.imwrite(str(path), np.hstack([rgb, frame]))
        assert sel.sum() > 0, "no events in the 5 ms window"
        print(f"[events] frame {k}: t={ts:.3f} s, {int(sel.sum())} events in 5 ms -> {path}")
        written += 1
    print(f"[events] OK {written} event/RGB frame pairs")


if __name__ == "__main__":
    main()
