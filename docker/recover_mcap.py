#!/usr/bin/env python3
"""Rewrite a truncated MCAP file (e.g. the first GB of a dataset bag fetched
with an HTTP range request) into a valid MCAP with summary and statistics,
so that rosbag2_py and mcap.reader.get_summary() can open it.

Usage: recover_mcap.py <truncated.mcap> <out.mcap>
"""
import sys

from mcap.records import Channel, Message, Schema
from mcap.stream_reader import StreamReader
from mcap.writer import Writer


def main():
    src, dst = sys.argv[1], sys.argv[2]
    schema_map, channel_map = {}, {}
    count = 0
    last_complete = None
    with open(src, "rb") as fin, open(dst, "wb") as fout:
        writer = Writer(fout)
        writer.start(profile="ros2", library="evmapper-replication")
        try:
            for record in StreamReader(fin, skip_magic=False).records:
                if isinstance(record, Schema) and record.id not in schema_map:
                    schema_map[record.id] = writer.register_schema(
                        record.name, record.encoding, record.data)
                elif isinstance(record, Channel) and record.id not in channel_map:
                    channel_map[record.id] = writer.register_channel(
                        record.topic, record.message_encoding,
                        schema_map.get(record.schema_id, 0), record.metadata)
                elif isinstance(record, Message):
                    writer.add_message(channel_map[record.channel_id], record.log_time,
                                       record.data, record.publish_time, record.sequence)
                    count += 1
                    last_complete = record.log_time
        except Exception as err:  # the cut lands inside a chunk
            print(f"[recover_mcap] input truncated ({type(err).__name__}); keeping complete chunks")
        writer.finish()
    print(f"[recover_mcap] {count} messages, last log_time {last_complete} -> {dst}")


if __name__ == "__main__":
    main()
