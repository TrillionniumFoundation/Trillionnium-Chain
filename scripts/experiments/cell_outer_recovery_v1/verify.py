"""Recount local encoded bytes, separating whole-set, warm and fallback reads."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PINS = {
    "observed.json": "2edca68c92467bb78277e064dc187e5de929e80f1b50a4f1c75c74e2bb9a72f4",
    "outer_local_v1.rs": "80e6cd93cbc4f7194401cd9e073a3777f6f0f5de2079efffde470c860a1a8055",
}


def unique(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError("duplicate measurement")
    return obj


def exact(a, b):
    if json.dumps(a, sort_keys=True, allow_nan=False) != json.dumps(b, sort_keys=True, allow_nan=False):
        raise ValueError("unexpected fixture shape or byte count")


def duration(value):
    if type(value) is not int or value < 0:
        raise ValueError("missing nonnegative timer")
    return value


def recount(record):
    n, a, block, overhead = 65, 14, 16384, 81
    shard = block // 4 + overhead
    row = 4 * shard
    metadata, release, recipe = 267, 2267, 315
    expected = dict(cas_chunks=n+1, cas_manifests=2*n, verified_hits=n-1,
                    initial_crs1=n*row, delta_crs1=row, target_tcm1=n*metadata,
                    target_tcr1=release, target_tcx1=n*recipe, repair_parity_tcm1=metadata,
                    repair_after_direct_miss_crs1=7*shard)
    versions = []
    for i in range(2):
        r = record["versions"][i]
        versions.append(dict(version=i, cold_materialized=n, one_block_bytes=row,
                             stored_shard_bytes=(n+a)*6*shard, read_shard_bytes=n*row+3*a*shard,
                             read_us=duration(r["read_us"]), repair_us=duration(r["repair_us"]),
                             unreadable_with_one_more_erasure=True))
    exact(record, dict(versions=versions, common_manifest_ids=0, live_operators=0,
                       migration=expected, pn5_qualified=False, unchanged_payloads=n-1,
                       publish_us=duration(record["publish_us"])))
    cold = row*n + metadata*n + release
    warm = row + recipe*n + release
    fallback = 7*shard + recipe*n + metadata + release
    # The recipe contains its target descriptor. The receiver can also
    # derive recipes locally given both ordinary manifests.
    return dict(cold=cold, warm_recipes=warm, warm_descriptors=row+metadata*n+release,
                warm_fallback_recipes=fallback, fraction_saved=1-warm/cold,
                local_only=True, operator_hours=0, pn5_qualified=False)


def verify(path):
    for name, pin in PINS.items():
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != pin:
            raise ValueError("changed archived source or observation")
    return recount(json.loads(path.read_text(), object_pairs_hook=unique))


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise SystemExit("usage: verify.py [fresh_record]")
    print(json.dumps(verify(Path(sys.argv[1]) if len(sys.argv) == 2 else HERE / "observed.json"),
                     indent=2, allow_nan=False))
