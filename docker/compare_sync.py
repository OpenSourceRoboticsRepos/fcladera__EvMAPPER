#!/usr/bin/env python3
"""Compare a synchronized bag produced here with the authors' published one.

Usage: compare_sync.py <ours.mcap> <reference.mcap> [<reference2.mcap> ...]

Several reference files (prefix + fetched chunks) are merged per topic.

For every output topic, the first N messages (N = messages in both bags) are
compared: log time, and the deserialized message (field by field; the raw CDR
bytes differ in uninitialized alignment padding). FLIR images are PNG
re-encoded by OpenCV, so for them the decoded pixels are compared. In
NavSatFix, status.status is left at the message default by the synchronizer,
which is 0 in ROS 2 Iron (used by the authors) and -2 (STATUS_UNKNOWN) since
Jazzy; it is normalized before comparing.
Prints one line per topic and a final "[compare] MATCH" or "[compare] MISMATCH".
"""
import hashlib
import sys
from collections import defaultdict

import cv2
import numpy as np
from mcap.reader import make_reader
from mcap_ros2.decoder import DecoderFactory
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message

IMAGE_TOPIC = "/flir/image_raw/compressed"


def normalized(schema_name, data):
    """Deserialized message, made comparable and small."""
    msg = deserialize_message(data, get_message(schema_name))
    if schema_name == "event_camera_msgs/msg/EventPacket":
        digest = hashlib.sha256(bytes(msg.events)).hexdigest()
        msg.events = []
        return (msg, digest)
    if schema_name == "sensor_msgs/msg/NavSatFix" and msg.status.status == -2:
        msg.status.status = 0
    return msg


def load(path):
    times, payloads = defaultdict(list), defaultdict(list)
    with open(path, "rb") as f:
        for schema, channel, message in make_reader(f).iter_messages(log_time_order=False):
            times[channel.topic].append(message.log_time)
            if channel.topic != IMAGE_TOPIC:
                payloads[channel.topic].append(normalized(schema.name, message.data))
    return times, payloads


def png_pixels(path, idx):
    """Decode the idx-th FLIR image of a bag."""
    with open(path, "rb") as f:
        reader = make_reader(f, decoder_factories=[DecoderFactory()])
        for i, (_, _, _, msg) in enumerate(reader.iter_decoded_messages(topics=[IMAGE_TOPIC])):
            if i == idx:
                return cv2.imdecode(np.frombuffer(msg.data, np.uint8), cv2.IMREAD_UNCHANGED)
    return None


def main():
    ours_path, ref_paths = sys.argv[1], sys.argv[2:]
    t_ours, p_ours = load(ours_path)
    t_ref, p_ref = defaultdict(list), defaultdict(list)
    ref_path = ref_paths[0]
    for path in ref_paths:
        times, payloads = load(path)
        for topic in times:
            if topic not in t_ref:
                t_ref[topic], p_ref[topic] = times[topic], payloads[topic]
                if topic == IMAGE_TOPIC:
                    ref_path = path
    ok = True
    for topic in sorted(set(t_ours) | set(t_ref)):
        n = min(len(t_ours[topic]), len(t_ref[topic]))
        if n == 0:
            print(f"[compare] {topic:32s} missing in one bag (ours {len(t_ours[topic])}, ref {len(t_ref[topic])})")
            ok = False
            continue
        dt = np.abs(np.array(t_ours[topic][:n], dtype=np.int64) - np.array(t_ref[topic][:n], dtype=np.int64))
        if topic == IMAGE_TOPIC:
            same_payload = "pixels compared below"
        else:
            eq = sum(a == b for a, b in zip(p_ours[topic][:n], p_ref[topic][:n]))
            same_payload = f"{eq}/{n} messages identical"
            ok &= eq == n
        ok &= int(dt.max()) == 0
        print(f"[compare] {topic:32s} n={n:6d}  max |dt| = {int(dt.max())} ns  {same_payload}")
    n_img = min(len(t_ours[IMAGE_TOPIC]), len(t_ref[IMAGE_TOPIC]))
    for idx in sorted({0, n_img // 2, n_img - 1}):
        a, b = png_pixels(ours_path, idx), png_pixels(ref_path, idx)
        same = a is not None and b is not None and a.shape == b.shape and np.array_equal(a, b)
        ok &= same
        print(f"[compare] FLIR image #{idx}: decoded pixels {'identical' if same else 'DIFFER'}")
    print(f"[compare] {'MATCH' if ok else 'MISMATCH'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
