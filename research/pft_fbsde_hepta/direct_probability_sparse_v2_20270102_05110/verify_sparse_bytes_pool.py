"""Independent post-run bytes-pool join; never import scientific modules."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re

MAX_RAW = MAX_CAPTURE = 64 * 1024 * 1024
MAX_META = MAX_SINGLE = 8 * 1024 * 1024
THRESHOLD = 65536
RAW_PATH = re.compile(r"raw_objects/([0-9a-f]{64})\.bin\Z")
CAPTURE_PATH = re.compile(r"captures/[0-9]{6}_(?:before|after|outer_fatal)\.json\Z")


def _read(root, relative, cap):
    path = root / relative
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or linked evidence file")
    with path.open("rb") as handle:
        value = handle.read(cap + 1)
    if len(value) > cap:
        raise ValueError("bounded evidence read exceeded")
    return value


def verify_bytes_pool(root_path):
    """Read objects once and resolve every raw reference and inline bytes value."""
    root = Path(root_path)
    ledger = json.loads(_read(root, "CALL_LEDGER.json", MAX_META))
    if (ledger["evidence_failure"] is not None or ledger["quiescent"] is not True or
            ledger["active_call_ids"] or not all(ledger["counter_relations_at_quiescence"].values())):
        raise ValueError("normal complete ledger required; failed/partial evidence is not certified")
    pool = ledger["raw_bytes_pool"]
    if pool["schema"] != "hepta.sparse-once.raw-bytes-pool.v1" or pool["failure"] is not None:
        raise ValueError("raw pool absent or failed")
    if pool["limits"] != {"single_raw_bytes": MAX_SINGLE, "raw_total_bytes": MAX_RAW,
                          "raw_objects": 1024, "raw_references": 50000}:
        raise ValueError("pool profile changed")
    if (pool["raw_threshold_bytes"] != THRESHOLD or pool["reference_failures"] != 0 or
            pool["reference_attempts"] != pool["references"] or
            pool["reference_attempts_eq_returns_plus_failures"] is not True or
            pool["pending_fsync_paths"] or pool["pending_admitted_bytes"] != 0 or
            pool["partial_write_attempts"] != 0):
        raise ValueError("incomplete or failed raw evidence")
    objects = pool["objects"]
    if type(objects) is not list or len(objects) > 1024:
        raise ValueError("object index bound")
    cache, refs, raw_total = {}, {}, 0
    for item in objects:
        path, size = item["path"], item["bytes"]
        match = RAW_PATH.fullmatch(path)
        if match is None or match.group(1) != item["sha256"] or path in cache:
            raise ValueError("raw identity/path")
        if type(size) is not int or not THRESHOLD <= size <= MAX_SINGLE:
            raise ValueError("raw size")
        value = _read(root, path, size)
        if len(value) != size or hashlib.sha256(value).hexdigest() != item["sha256"]:
            raise ValueError("complete raw identity")
        raw_total += size
        if raw_total > MAX_RAW:
            raise ValueError("raw total")
        cache[path], refs[path] = value, 0
    if raw_total != pool["raw_unique_bytes"] or len(cache) != pool["object_count"]:
        raise ValueError("raw totals/index")
    if {p.relative_to(root).as_posix() for p in (root / "raw_objects").iterdir()} != set(cache):
        raise ValueError("unindexed or missing raw files")
    counts = {"raw_references": 0, "raw_logical_bytes": 0, "inline_values": 0, "inline_logical_bytes": 0}

    def join(value, depth=0):
        if depth > 128:
            raise ValueError("capture depth")
        if type(value) is list:
            for item in value:
                join(item, depth + 1)
        elif type(value) is dict:
            kind = value.get("$")
            if kind == "bytes_ref":
                if set(value) != {"$", "length", "sha256", "path"}:
                    raise ValueError("raw reference keys")
                path = value["path"]
                if path not in cache or RAW_PATH.fullmatch(path).group(1) != value["sha256"]:
                    raise ValueError("unresolved raw reference")
                original = cache[path]
                if type(value["length"]) is not int or len(original) != value["length"]:
                    raise ValueError("joined byte length")
                refs[path] += 1
                counts["raw_references"] += 1
                counts["raw_logical_bytes"] += len(original)
                if counts["raw_references"] > 50000:
                    raise ValueError("reference cap")
                return original
            if kind == "bytes":
                if set(value) != {"$", "length", "base64"}:
                    raise ValueError("inline byte keys")
                original = base64.b64decode(value["base64"], validate=True)
                if (type(value["length"]) is not int or len(original) != value["length"]
                        or len(original) >= THRESHOLD):
                    raise ValueError("inline byte size")
                if base64.b64encode(original).decode("ascii") != value["base64"]:
                    raise ValueError("inline canonical encoding")
                counts["inline_values"] += 1
                counts["inline_logical_bytes"] += len(original)
                return original
            for item in value.values():
                join(item, depth + 1)
        return None

    captures = ledger["captures"]
    if type(captures) is not list or len(captures) > 20001:
        raise ValueError("capture count")
    paths, capture_total = set(), 0
    for item in captures:
        path, size = item["path"], item["bytes"]
        if CAPTURE_PATH.fullmatch(path) is None or path in paths:
            raise ValueError("capture path/index")
        if type(size) is not int or not 0 < size <= MAX_SINGLE:
            raise ValueError("single capture size")
        data = _read(root, path, size)
        if len(data) != size or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("complete capture identity")
        paths.add(path); capture_total += size
        if capture_total > MAX_CAPTURE:
            raise ValueError("capture total")
        join(json.loads(data))
    if capture_total != ledger["capture_bytes"]:
        raise ValueError("capture total mismatch")
    for item in objects:
        if (refs[item["path"]] != item["references"] or item["references"] < 1 or
                item["repeated_full_comparisons"] != item["references"] - 1 or
                item["new_object_full_readback_verified"] is not True):
            raise ValueError("reference count/full comparisons")
    if (counts["raw_references"] != pool["references"] or
            counts["raw_logical_bytes"] != pool["raw_observed_reference_bytes"]):
        raise ValueError("all references must join")
    if {p.relative_to(root).as_posix() for p in (root / "captures").iterdir()} != paths:
        raise ValueError("unindexed or missing captures")
    indexed = {item["path"]: item for item in captures}
    linked = set()
    for call in ledger["calls"]:
        if call["evidence_complete"] is not True or call["delivered"] is not True:
            raise ValueError("incomplete original boundary")
        for phase in ("before", "after"):
            link = call[phase]
            if indexed.get(link["path"]) != link or link["path"] in linked:
                raise ValueError("call/capture binding")
            linked.add(link["path"])
    if linked != paths:
        raise ValueError("capture without original call boundary")
    if (pool["write_completed"] != len(objects) or pool["write_attempts"] != len(objects) or
            pool["new_object_readback_bytes"] != raw_total or
            pool["repeated_full_compare_bytes"] != counts["raw_logical_bytes"] - raw_total or
            pool["attempted_raw_bytes"] != counts["raw_logical_bytes"]):
        raise ValueError("completed readback bookkeeping")
    return {"schema": "hepta.sparse-once.bytes-join-review.v1", "all_byte_values_joined": True,
            "raw_unique_bytes": raw_total, "capture_encoded_bytes": capture_total,
            "raw_object_count": len(cache), "capture_count": len(paths), **counts,
            "object_cache_contains_complete_bytes": True,
            "scientific_function_reexecution": False,
            "review_does_not_validate_model_science_or_original_source_execution": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    args = parser.parse_args()
    print(json.dumps(verify_bytes_pool(args.root), sort_keys=True))
