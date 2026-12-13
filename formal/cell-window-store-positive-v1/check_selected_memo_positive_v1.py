#!/usr/bin/env python3
"""Independent standard-library reference for the ordinary QW positive fixture.
This new reconstruction does not train, import project code, open SQLite or run Rust.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
import sys

ABI = b"TRNM/research/QW1:row-major;groups-of-32;positive-finite-f32le-scale;Q4=20bytes(scale4,16packed-low-even-high-odd-signed-twos-complement);Q8=36bytes(scale4,32i8);output=f32(scale*q);reject-nonfinite-output;no-zero-point;no-tail-padding;no-code-execution"
ENVIRONMENT = b"Synthetic fixture Configuration data. No runtime-closure attestation.\n"
REQUESTS = [(0, 818, 4, 3, 16640), (1, 0, 4, 1, 144), (0, 0, 832, 3, 16640),
            (0, 819, 1, 2, 16400), (0, 820, 12, 1, 240)]
EXPECTED_BACKEND = [(3,16640,0),(1,144,0),(0,0,3),(0,0,2),(0,0,1)]
LIMIT = 8 * 1024 * 1024

def require(value, label):
    if not value:
        raise ValueError(label)

def identity(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns]

def read(path):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size <= LIMIT, "ordinary bounded input: " + str(path))
        with os.fdopen(os.dup(fd), "rb") as stream:
            data = stream.read(LIMIT + 1)
        after = os.fstat(fd)
        require(len(data) == before.st_size and identity(before) == identity(after)
                == identity(path.lstat()), "stable input: " + str(path))
    finally:
        os.close(fd)
    return data, {"path":str(path), "bytes":len(data),
                  "sha256":hashlib.sha256(data).hexdigest(), "identity":identity(before)}

def write_new(path, value):
    data = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(os.dup(fd), "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)

def normal_reference(bits, groups):
    encoded = bytearray()
    values = []
    for group in range(groups):
        scale = math.ldexp(1.0, group % 4 - (2 if bits == 4 else 3))
        codes = [((group * 3 + k * 5) % 16) - 8 for k in range(32)] if bits == 4 else [
            ((group * 17 + k * 11) % 256) - 128 for k in range(32)]
        encoded += struct.pack("<f", scale)
        if bits == 4:
            encoded += bytes((codes[k] & 15) | ((codes[k+1] & 15) << 4)
                             for k in range(0, 32, 2))
        else:
            encoded += struct.pack("<32b", *codes)
        values += [scale * q for q in codes]
    require(all(math.isfinite(x) for x in values), "finite positive reference")
    return bytes(encoded), values

def f32(values):
    return struct.pack("<" + str(len(values)) + "f", *values)

def roster_wire():
    out = bytearray(struct.pack(">H", 2))
    entries = [
        (b"a_q4_weight", 1, [832, 32], [(0, 0, 820, 0), (1, 820, 12, 0)]),
        (b"b_q8_weight", 2, [4, 32], [(2, 0, 4, 0)]),
    ]
    for name, encoding, shape, parts in entries:
        out += struct.pack(">H", len(name)) + name
        out += bytes([encoding, len(shape)])
        out += b"".join(struct.pack(">Q", v) for v in shape)
        out += struct.pack(">I", len(parts))
        out += b"".join(struct.pack(">HQQQ", *part) for part in parts)
    return bytes(out)

def framed_version_model(data):
    """Read framing only; deliberately not a replacement TCV validator."""
    require(data[:4] == b"TCV1" and len(data) >= 12, "actual TCV framing")
    count = struct.unpack(">I", data[4:8])[0]
    require(0 < count <= len(data)-8, "actual model frame bound")
    model = data[8:8+count]
    require(model[:4] == b"TMR1", "actual model frame tag")
    return model

def verify(root):
    root = Path(root)
    require(root.is_absolute() and root.is_dir(), "absolute actual fixture root")
    originals, checks = [], []
    def observe(relative):
        data, record = read(root / relative)
        originals.append(record)
        return data
    def check(value, label):
        require(value, label)
        checks.append(label)

    result = json.loads(observe("RESULT.json"))
    check(result.get("schema") == "TRNM-QW-SELECTED-MEMO-POSITIVE-FIXTURE1"
          and result.get("success") is True and result.get("ordinary_positive_fixture") is True,
          "actual ordinary native result namespace")
    q4, reference4 = normal_reference(4, 832)
    q8, reference8 = normal_reference(8, 4)
    expected_inputs = {
        "model-q4-a.bin":q4[:16400], "model-q4-b.bin":q4[16400:],
        "model-q8.bin":q8, "environment-declared-data.bin":ENVIRONMENT,
    }
    check(len(result["inputs"]) == 4, "exact four declared input records")
    for row, (name, expected) in zip(result["inputs"], expected_inputs.items()):
        observed = observe("inputs/" + name)
        check(observed == expected, "normal encoded input " + name)
        check(row["path"] == str(root/"inputs"/name) and row["bytes"] == len(observed)
              and row["sha256"] == hashlib.sha256(observed).hexdigest(),
              "actual encoded record " + name)
    check(observe("inputs/reference-q4.f32le") == f32(reference4), "original Q4 F32 grid")
    check(observe("inputs/reference-q8.f32le") == f32(reference8), "original Q8 F32 grid")
    version = observe("inputs/version.tcv")
    model = framed_version_model(version)
    version_pin = hashlib.sha512(b"TRNM/Cell/CompleteVersion/v1\0" + version).digest()
    model_pin = hashlib.sha256(b"trnm.cell-model-release-root.v1\0" + model).digest()
    abi_pin = hashlib.sha256(ABI).digest()
    layout = hashlib.sha256(b"TRNM/research/QuantizedLayout/v1\0"
                            + abi_pin + roster_wire()).digest()
    expected_plan = b"TQW1" + abi_pin + version_pin + model_pin + roster_wire()
    plan = observe("inputs/plan.tqw")
    check(plan == expected_plan, "exact quantized ABI and complete declared roster")
    plan_pin = hashlib.sha512(b"TRNM/research/QuantizedWindowPlan/v1\0" + plan).digest()
    for key, pin in [("abi",abi_pin),("layout",layout),("model_root",model_pin),
                     ("version",version_pin),("plan",plan_pin)]:
        check(result[key] == pin.hex(), "actual identity " + key)
    check(len(result["windows"]) == 5, "exact five windows")
    max_difference = 0.0
    total_returned = 0
    for index, (tensor, first, groups, reads, byte_count) in enumerate(REQUESTS):
        row = result["windows"][index]
        values = reference4 if tensor == 0 else reference8
        expected = values[first*32:(first+groups)*32]
        name = "outputs/window-%02d.f32le" % index
        data = observe(name)
        check(data == f32(expected), "independent decoded normal window %d" % index)
        actual = struct.unpack("<%df" % len(expected), data)
        max_difference = max(max_difference, *(abs(a-b) for a,b in zip(actual,expected)))
        total_returned += len(actual)
        backend_reads, backend_bytes, memo_hits = EXPECTED_BACKEND[index]
        for key, value in {
            "index":index,"tensor_index":tensor,"first_group":first,"group_count":groups,
            "returned_elements":groups*32,"charged_chunk_reads":reads,
            "charged_chunk_bytes":byte_count,"plan":plan_pin.hex(),"version":version_pin.hex(),
            "backend_reads":backend_reads,"backend_requested_bytes":backend_bytes,
            "backend_verified_reads":backend_reads,"backend_verified_bytes":backend_bytes,
            "memo_hits":memo_hits,"memo_misses":backend_reads,
            "scope":"DeclaredChunkWindowOnly",
        }.items():
            check(row[key] == value, "window %d field %s" % (index,key))
        check(row["file"] == {"path":str(root/name),"bytes":len(data),
                              "sha256":hashlib.sha256(data).hexdigest()},
              "window %d actual file record" % index)

    for key, value in {
        "model_parameters":26752,"model_bytes":16784,"model_cells":3,"model_chunks":4,
        "TCV_manifests":4,"TCV_chunk_references":5,
        "TCV_payload_bytes":16784+len(ENVIRONMENT),"complete_release_cap_bytes":16*1024**3,
        "complete_release_cap_chunks":4096,"selected_revision":1,
    }.items():
        check(result[key] == value, "native field " + key)
    expected_usage = {
        "selection_scopes_attempted":1,"attempts":5,"reserved_chunk_reads":10,
        "reserved_chunk_bytes":50064,"reserved_output_elements":27296,
        "callback_entries":5,"selected_guard_returns":1,
        "backend_reads":4,"backend_requested_bytes":16784,
        "backend_verified_reads":4,"backend_verified_bytes":16784,
        "memo_hits":6,"memo_misses":4,"memo_peak_payload_bytes":16784,
        "memo_peak_entries":4,
    }
    observed_usage = result["usage"]
    check(set(observed_usage) == set(expected_usage) | {"memo_peak_capacity_bytes"},
          "exact legacy and backend usage fields")
    check({k:observed_usage[k] for k in expected_usage} == expected_usage,
          "unchanged logical reservations and actual backend work separately")
    capacity = observed_usage["memo_peak_capacity_bytes"]
    check(isinstance(capacity,int) and not isinstance(capacity,bool)
          and 16784 <= capacity <= 32768,"bounded actual retained Vec capacity")
    check(result["memo_policy"] == {
        "scope":"one existing selected owner guard","max_entries":4,
        "max_retained_vec_capacity_bytes":32768,
        "legacy_logical_reservations_preserved":True,"decoded_groups_cached":False,
        "survives_guard":False,"current_store_availability_proved_by_hit":False,
        "backend_counters_measure_Store_calls_not_disk_IO":True,
    }, "explicit memo semantics without new authority")
    for name in ("pack_and_adoption_wall_seconds","selected_scope_wall_seconds","total_wall_seconds"):
        value = result[name]
        check(isinstance(value,(int,float)) and not isinstance(value,bool)
              and math.isfinite(value) and value >= 0, "finite observed timer " + name)
    for name in ("source_reconstruction","output_publication_after_complete_guard",
                 "selected_scope_timer_includes_owner_audit_and_commit",
                 "native_result_requires_outer_terminal_and_original_streams"):
        check(result[name] is True, "explicit result boundary " + name)
    for name in ("whole_file_SHA_relation_proved_by_window_loader","complete_closure_readback",
                 "runtime_closure_attested","CURRENT_or_FinalUse_authority","Hepta_adoption",
                 "production_qualification","PQ_qualification",
                 "large_model_or_quality_or_throughput_claim","network_used"):
        check(result[name] is False, "unclaimed qualification " + name)
    for record in originals:
        _, after = read(record["path"])
        check(after == record, "reference source unchanged " + record["path"])
    return {
        "schema":"TRNM-QW-SELECTED-MEMO-INDEPENDENT-REFERENCE1","success":True,
        "checks":checks,"check_count":len(checks),"originals":originals,
        "distinct_reference_parameters":26752,"returned_elements_with_repeat":total_returned,
        "maximum_absolute_F32_difference":max_difference,"exact_roundtrip":True,
        "native_execution_by_this_reader":False,"SQLite_opened":False,"training":False,
        "TCV_full_semantic_parser_reimplemented":False,
        "native_outer_terminal_and_capture_still_required":True,"qualification":False,
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture",required=True)
    parser.add_argument("--out",required=True)
    args = parser.parse_args()
    try:
        report = verify(args.fixture)
    except Exception as error:
        report = {"schema":"TRNM-QW-SELECTED-MEMO-INDEPENDENT-REFERENCE1",
                  "success":False,"error":repr(error),"qualification":False}
    write_new(args.out,report)
    print(json.dumps({"success":report["success"],"schema":report["schema"]}))
    return 0 if report["success"] else 1

if __name__ == "__main__":
    sys.exit(main())
