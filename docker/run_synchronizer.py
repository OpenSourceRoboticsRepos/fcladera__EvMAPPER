#!/usr/bin/env python3
"""Run ha_python_utils/bag_synchronizer.py on ROS 2 Jazzy.

The script was written for ROS 2 Iron, where rosbag2_py.TopicMetadata(name=...,
type=..., serialization_format=...) was valid. Since Jazzy the constructor also
requires an `id` argument. This wrapper supplies one and then runs the
unmodified upstream script with runpy.

Usage: run_synchronizer.py --input_bag <raw.mcap>
"""
import itertools
import runpy
import sys
from pathlib import Path

import rosbag2_py

_TopicMetadata = rosbag2_py.TopicMetadata
_ids = itertools.count()


def topic_metadata_compat(*args, **kwargs):
    """TopicMetadata that accepts the pre-Jazzy keyword-only call."""
    if not args and "id" not in kwargs:
        kwargs["id"] = next(_ids)
    return _TopicMetadata(*args, **kwargs)


rosbag2_py.TopicMetadata = topic_metadata_compat

if __name__ == "__main__":
    script = Path(__file__).resolve().parents[1] / "ha_python_utils" / "bag_synchronizer.py"
    sys.argv = [str(script)] + sys.argv[1:]
    runpy.run_path(str(script), run_name="__main__")
