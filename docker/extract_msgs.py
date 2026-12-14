#!/usr/bin/env python3
"""Extract ROS 2 .msg definitions embedded in an MCAP file (even a truncated one).

Usage: extract_msgs.py <bag.mcap> <out_dir> [pkg ...]

Writes <out_dir>/<pkg>/msg/<Name>.msg for every message type found in the
schemas (main type and its dependencies). If package names are given, only
those packages are written. Used to vendor the interface packages that are
not available as Debian packages (vectornav_msgs, sf000_driver).
"""
import sys
from pathlib import Path

from mcap.records import Schema
from mcap.stream_reader import StreamReader


def split_schema(name, text):
    """Yield (pkg/Name, definition) for the main type and every MSG: block."""
    blocks = text.split("\n" + "=" * 80 + "\n")
    yield name.replace("/msg/", "/"), blocks[0]
    for block in blocks[1:]:
        header, _, body = block.partition("\n")
        yield header.replace("MSG: ", "").strip().replace("/msg/", "/"), body


def main():
    bag, out_dir, wanted = sys.argv[1], Path(sys.argv[2]), set(sys.argv[3:])
    found = {}
    with open(bag, "rb") as f:
        try:
            for record in StreamReader(f, skip_magic=False).records:
                if isinstance(record, Schema) and record.encoding == "ros2msg":
                    for full, body in split_schema(record.name, record.data.decode()):
                        found.setdefault(full, body)
        except Exception as err:  # truncated file: stop at the cut
            print(f"[extract_msgs] stopped reading: {type(err).__name__}")
    for full, body in sorted(found.items()):
        pkg, msg = full.split("/")
        if wanted and pkg not in wanted:
            continue
        path = out_dir / pkg / "msg" / f"{msg}.msg"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body.rstrip("\n") + "\n")
        print(f"[extract_msgs] wrote {path}")


if __name__ == "__main__":
    main()
