#!/usr/bin/env python3
"""Fetch, from the authors' published synchronized bag, the chunks that cover
the time span of a locally produced synchronized bag, for every topic.

Usage: fetch_reference.py <url of synchronized_0.mcap> <ours.mcap> <out.mcap> [skip_topic ...]

bag_synchronizer.py writes one sensor after the other (FLIR, events, range,
IMU, GPS), so a plain prefix of the 58-106 GB synchronized bags only contains
FLIR messages. This script reads the MCAP footer and summary (chunk index)
with HTTP range requests and downloads only the chunks of each channel whose
start time falls inside the time span of <ours.mcap> (~300 MB for 10 s).
"""
import io
import subprocess
import sys

from mcap.exceptions import EndOfFile
from mcap.reader import make_reader
from mcap.records import Channel, ChunkIndex, Footer, Message, Schema
from mcap.stream_reader import StreamReader
from mcap.writer import Writer


def get_range(url, start, end):
    """Bytes [start, end] (inclusive) of url, with curl (the dataset server
    rejects Python's default HTTP client)."""
    data = subprocess.run(["curl", "-sSfL", "--retry", "5", "-r", f"{start}-{end}", url],
                          check=True, capture_output=True).stdout
    if len(data) != end - start + 1:
        raise RuntimeError(f"short range read: {len(data)} of {end - start + 1} bytes")
    return data


def file_size(url):
    head = subprocess.run(["curl", "-sSfL", "-r", "0-0", "-D", "-", "-o", "/dev/null", url],
                          check=True, capture_output=True, text=True).stdout
    line = next(h for h in head.splitlines() if h.lower().startswith("content-range"))
    return int(line.split("/")[1])


def records(buf):
    """All records of a buffer that holds a slice of an MCAP file."""
    try:
        yield from StreamReader(io.BytesIO(buf), skip_magic=True).records
    except EndOfFile:  # slice ends without footer/magic
        return


def main():
    url, ours, out = sys.argv[1], sys.argv[2], sys.argv[3]
    skip = set(sys.argv[4:])
    with open(ours, "rb") as f:
        stats = make_reader(f).get_summary().statistics
    t_end = stats.message_end_time
    size = file_size(url)
    tail = get_range(url, size - 37, size - 1)  # footer record (29 B) + magic (8 B)
    footer = next(r for r in records(tail) if isinstance(r, Footer))
    summary = get_range(url, footer.summary_start, size - 38)
    schemas, channels, chunks = {}, {}, []
    for r in records(summary):
        if isinstance(r, Schema):
            schemas[r.id] = r
        elif isinstance(r, Channel):
            channels[r.id] = r
        elif isinstance(r, ChunkIndex):
            chunks.append(r)
    wanted = {cid for cid, ch in channels.items() if ch.topic not in skip}
    selected = sorted({(c.chunk_start_offset, c.chunk_length) for c in chunks
                       if c.message_start_time <= t_end and wanted & set(c.message_index_offsets)})
    total = sum(length for _, length in selected)
    print(f"[reference] {size / 1e9:.1f} GB bag, {len(chunks)} chunks; fetching {len(selected)} chunks "
          f"({total / 1e6:.0f} MB) of {sorted(channels[c].topic for c in wanted)} up to t={t_end / 1e9:.3f} s")
    with open(out, "wb") as fout:
        writer = Writer(fout)
        writer.start(profile="ros2", library="evmapper-replication")
        out_schema, out_channel = {}, {}
        for sid, s in schemas.items():
            out_schema[sid] = writer.register_schema(s.name, s.encoding, s.data)
        for cid in sorted(wanted):
            ch = channels[cid]
            out_channel[cid] = writer.register_channel(ch.topic, ch.message_encoding,
                                                       out_schema.get(ch.schema_id, 0), ch.metadata)
        n = 0
        for start, length in selected:
            buf = get_range(url, start, start + length - 1)
            msgs = [r for r in records(buf) if isinstance(r, Message) and r.channel_id in wanted]
            for m in sorted(msgs, key=lambda m: m.log_time):
                if m.log_time <= t_end:
                    writer.add_message(out_channel[m.channel_id], m.log_time, m.data,
                                       m.publish_time, m.sequence)
                    n += 1
        writer.finish()
    print(f"[reference] wrote {n} messages -> {out}")


if __name__ == "__main__":
    main()
