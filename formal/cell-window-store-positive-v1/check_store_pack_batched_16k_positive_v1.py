#!/usr/bin/env python3
"""Ordinary independent byte reference only; never opens SQLite or project code."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat

CASES = [("tail-37.bin", 37, 11), ("one-chunk-16384.bin", 16384, 29),
         ("batch-tail-131109.bin", 131109, 47)]
FAMILY = b"trnm-store-batch16k-positive-v1"
CONTEXT = [b"pack16k/base", b"pack16k/origin", b"pack16k/no-tokenizer",
           b"pack16k/byte-layout", b"pack16k/research-runtime-not-attested"]

def require(value, label):
    if not value:
        raise ValueError(label)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def identity(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= cap, "bounded regular artifact")
        with os.fdopen(os.dup(fd), "rb") as stream:
            data = stream.read(cap+1)
        require(len(data) == before.st_size and identity(before) == identity(os.fstat(fd))
                == identity(path.lstat()), "stable artifact FD/path")
    finally:
        os.close(fd)
    return data, {"path":str(path), "bytes":len(data), "sha256":sha(data),
                  "identity":identity(before)}

def verify(root):
    require(root.is_absolute() and root.is_dir() and not root.is_symlink(), "fixture directory")
    records = []
    checks = 0
    def checked(value, label):
        nonlocal checks
        checks += 1
        require(value, label)
    def original(path, cap):
        data, record = read(path, cap)
        records.append(record)
        return data
    result = json.loads(original(root/"RESULT.json", 65536))
    checked(result["schema"] == "TRNM-STORE-BATCH16K-POSITIVE-FIXTURE1"
            and result["success"] is True, "actual successful normal fixture")
    checked(result["arm_order"] == ["legacy","batch8"]
            and result["input_files"] == 3 and result["input_bytes"] == 147530
            and result["chunks_per_arm"] == 11 and result["manifests_per_arm"] == 3
            and result["logical_bytes_per_cache"] == 149106, "finite real data denominator")
    checked(result["source_derived_expected_chunk_write_calls"] == {
        "legacy_put_chunk":11,"batch8_put_chunk_batch":4,"runtime_instrumented":False},
        "declared call counts do not pretend runtime instrumentation")
    for key in ("causal_speedup_established","failure_prefix_equivalence_tested",
                "new_owner_or_release_authority","whole_file_atomicity",
                "production_qualification","B09_closed","B12_closed"):
        checked(result[key] is False, "scope "+key)
    for key in ("all_three_manifest_wires_and_ids_equal","all_six_restored_files_exact",
                "input_FD_identity_unchanged","ordinary_positive_only"):
        checked(result[key] is True, "positive statement "+key)
    before = json.loads(original(root/"INPUTS_BEFORE.json", 8192))
    after = json.loads(original(root/"INPUTS_AFTER.json", 8192))
    checked(before == after and len(before["identities"]) == 3, "retained input FD equality")
    expected = []
    chunks = {}
    for name, size, seed in CASES:
        data = bytes((17*i + 29*(i >> 8) + 53*(i >> 16) + seed) % 256 for i in range(size))
        parts = [data[i:i+16384] for i in range(0, size, 16384)]
        for part in parts:
            digest = sha(part)
            checked(digest not in chunks or chunks[digest] == part, "normal exact content identity")
            chunks[digest] = part
        wire = b"TCM1" + bytes([len(FAMILY)]) + FAMILY
        wire += b"".join(hashlib.sha256(s).digest() for s in CONTEXT)
        wire += size.to_bytes(8,"big") + hashlib.sha256(data).digest()
        wire += (16384).to_bytes(4,"big") + len(parts).to_bytes(4,"big")
        wire += b"".join(len(part).to_bytes(4,"big")+hashlib.sha256(part).digest() for part in parts)
        expected.append((name, data, wire, parts, sha(b"trnm.cell-manifest.v1\0"+wire)))
    logical = sum(len(data)+32 for data in chunks.values()) + sum(len(row[2])+32 for row in expected)
    checked(len(chunks) == 11 and logical == 149106, "independent complete logical cache state")
    checked(len(result["arms"]) == 2, "two arms only")
    arm_rows = []
    for arm_index, arm in enumerate(("legacy","batch8")):
        directory = root/arm
        checked(directory.is_dir() and not directory.is_symlink(), "ordinary arm directory")
        report = json.loads(original(directory/"ARM_RESULT.json", 32768))
        checked(report == result["arms"][arm_index], "first arm result linked to final result")
        checked(report["success"] is True and report["api"] ==
            ("pack_file" if arm == "legacy" else "pack_file_batched_16k_until"), "actual API arm")
        usage = {"logical_bytes":149106,"chunk_rows":11,"manifest_rows":3}
        checked(report["usage_before_close"] == usage == report["usage_after_cold_readback"],
                "retained cache accounting, not new SQLite execution")
        checked(report["cold_reopen_same_process"] is True
                and report["full_payloads_verified"] is True
                and report["physical_SQL_or_fsync_count"] is None, "bounded readback meaning")
        checked(len(report["files"]) == 3, "three complete manifests")
        for index, (name, data, wire, parts, manifest_id) in enumerate(expected):
            observed_wire = original(directory/f"{index:02}.tcm", 1024)
            restored = original(directory/f"{index:02}.restored", 131109)
            checked(observed_wire == wire, "independent complete canonical TCM1")
            checked(restored == data, "independent complete restored payload")
            row = report["files"][index]
            checked(row == {"input":name,"input_bytes":len(data),"input_sha256":sha(data),
                "manifest_id":manifest_id,"wire_bytes":len(wire),"wire_sha256":sha(wire),
                "chunk_references":len(parts),"manifest_file":f"{index:02}.tcm",
                "restored_file":f"{index:02}.restored"}, "exact output role binding")
        arm_rows.append(report["files"])
    checked(arm_rows[0] == arm_rows[1], "all same successful logical artifacts")
    for record in records:
        _, actual = read(Path(record["path"]), max(record["bytes"],1))
        checked(actual == record, "all data originals unchanged through reference")
    return {"schema":"TRNM-STORE-BATCH16K-INDEPENDENT-REFERENCE1", "success":True,
            "checks":checks,"input_files":3,"input_bytes":147530,"complete_wires_checked":6,
            "complete_restored_files_checked":6,"all_exact":True,"unique_chunk_rows":11,
            "logical_bytes_per_cache":logical,"originals":records,
            "opened_SQLite":False,"ran_project_or_native":False,"causal_speedup_established":False,
            "production_qualification":False,"B09_closed":False,"B12_closed":False}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    result = verify(Path(args.fixture))
    out = Path(args.out)
    require(out.is_absolute(), "absolute new reference output")
    data = (json.dumps(result, indent=2, sort_keys=True)+"\n").encode()
    fd = os.open(out, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({"schema":result["schema"],"success":True,"checks":result["checks"]}))

if __name__ == "__main__":
    main()
