#!/usr/bin/env python3
"""Reconstruct the sealed #879 request geometry; no network timing simulation."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path

NATIVE = "195954d3f7b158443a719f2e79ced11c918afbd6a334e7e3513032fa49be92a3"
CAPTURE = "74a2d323765f0df6a447a3fe86bfb32ddba823a93b5f4aef5c27f68d71d93aca"
MANIFEST = "cf945af731b8172d6b093bded63d546ac3f3a15756524e739a50187dcdaebdc5"
PEER = "0acbb7cabd2619415e06a0d593d416ddcc600a823b9fece46d8f605c0cb8d9fc"
CHUNK = 4 * 1024 * 1024
LEAF = 16 * 1024
RTT = Fraction(80, 1000)
LINK = 100_000_000


def require(pred, msg):
    if not pred:
        raise ValueError(msg)


def read(path, expected):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, "input digest mismatch: " + path.name)
    return raw


def ceil_div(n, d):
    return (n + d - 1) // d


def reconstruct(record):
    release = record["bep52"]
    require(record["passed"] and record["original_transport_plan_verified"] and release["complete_readback"],
            "release lacks observed complete readback")
    rows = release["members"]
    require(len(rows) == 30 and [x["index"] for x in rows] == list(range(30)),
            "member order or total changed")
    chunks = []
    for x in rows:
        size = x["payload_bytes"]
        k = ceil_div(size, CHUNK)
        require(size > 0 and x["cached_chunks"] == 0 and x["downloaded_bytes"] == size
                and x["downloaded_chunks"] == k, "captured member does not match observed cold geometry")
        chunks.extend(min(CHUNK, size - j * CHUNK) for j in range(k))
    total = sum(chunks)
    require(total == 280269602 and len(chunks) == 95, "pinned payload or chunk total changed")
    leaves = [ceil_div(s, LEAF) for s in chunks]
    usage = release["consumer_usage"]
    require(usage["completed_fetches"] == len(rows) and usage["readback_reserved_chunks"] == len(chunks)
            and usage["readback_reserved_bytes"] == total, "observed consumer totals changed")
    require(usage["sent_messages"] == usage["received_messages"] == sum(leaves) + 4 * len(rows),
            "journal no longer reconciles with derived leaf and non-leaf frames")
    windows = []
    for w in (1, 8, 32, 62, 64):
        waves = [ceil_div(n, w) for n in leaves]
        floor = sum(max(RTT * groups, Fraction(size * 8, LINK)) for groups, size in zip(waves, chunks))
        tall = [size for size, n in zip(chunks, leaves) if n >= w]
        windows.append({"window": w, "request_waves": sum(waves),
                        "chunks_smaller_than_window": len(chunks) - len(tall),
                        "bytes_in_chunks_that_can_fill_window": sum(tall),
                        "ideal_window_only_mbps": float(w * LEAF * 8 / RTT / 1_000_000),
                        "ideal_one_chunk_link_and_round_floor_seconds": float(floor)})
    return {"status": "RECONSTRUCTED_GEOMETRY_NOT_WAN_MEASUREMENT", "payload_bytes": total,
            "members": len(rows), "chunks": len(chunks), "leaf_requests": sum(leaves),
            "leaf_count_histogram": dict(sorted(Counter(leaves).items())),
            "observed_each_direction_messages": usage["sent_messages"], "rtt_ms": 80,
            "link_bps": LINK, "leaf_bytes": LEAF, "chunk_size_cap": CHUNK,
            "bdp_leaf_window": ceil_div(int(LINK * RTT), 8 * LEAF), "windows": windows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("native", "capture", "manifest", "peer"):
        p.add_argument("--" + name, required=True, type=Path)
    a = p.parse_args()
    capture = read(a.capture, CAPTURE)
    manifest = read(a.manifest, MANIFEST)
    peer = read(a.peer, PEER)
    require(b"let size = remaining.min(chunk_bytes as u64) as usize;" in capture
            and b"pub const MAX_CHUNK_BYTES: u32 = 4 * 1024 * 1024;" in manifest
            and b"while bytes.len() < chunk.size as usize {" in peer
            and b"store.put_chunk_with_deadline(chunk, &bytes" in peer, "captured source contract mismatch")
    r = reconstruct(json.loads(read(a.native, NATIVE)))
    r["input_sha256"] = {"native": NATIVE, "capture": CAPTURE, "manifest": MANIFEST, "peer": PEER}
    print(json.dumps(r, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
