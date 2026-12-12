#!/usr/bin/env python3
"""Independently read retained public wire observations; execute no native code."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct

DOMAIN = b"trnm.migration.export-row.v0"


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, expected=None):
    require(path.is_file() and not path.is_symlink(), "Missing or aliased record: " + str(path))
    raw = path.read_bytes()
    if expected is not None:
        require(identity(raw) == expected, "Record identity differs: " + str(path))
    return raw


def leaf(fields):
    h = hashlib.sha256()
    h.update(len(DOMAIN).to_bytes(8, "big")); h.update(DOMAIN)
    for field in fields:
        h.update(len(field).to_bytes(8, "big")); h.update(field)
    return h.digest()


def original_rows(raw):
    require(len(raw) >= 272, "Short original full snapshot")
    view = memoryview(raw); cursor = 272; result = []
    while cursor < len(raw):
        require(len(raw) - cursor >= 44, "Short original row header")
        n, k, v = struct.unpack_from("<3I", raw, cursor)
        digest = raw[cursor + 12:cursor + 44]; cursor += 44
        require(n <= 128 and k <= 65536 and v <= 16777216, "Original row exceeds admitted widths")
        require(cursor + n + k + v <= len(raw), "Short original row payload")
        fields = (view[cursor:cursor+n], view[cursor+n:cursor+n+k], view[cursor+n+k:cursor+n+k+v])
        require(leaf(fields) == digest, "Original complete row digest differs")
        h = hashlib.sha256(struct.pack("<3Q", n, k, v))
        for field in fields:
            h.update(field)
        h.update(digest)
        result.append((24 + n + k + v + 32, h.hexdigest(), v))
        cursor += n + k + v
    require(cursor == len(raw) and len(result) == int.from_bytes(raw[192:200], "big"),
            "Original full snapshot count differs")
    return result


def verify(directory):
    directory = directory.absolute()
    report_path = directory / "report.json"
    report_raw = read(report_path); report = json.loads(report_raw)
    require(report["schema"] == "trnm.snapshot-private-custody-qualification.v1", "Wrong qualification schema")
    require(report["status"] == "SEMANTIC_PASS" and report["source_after"] == {"status": "PASS", "errors": []},
            "Canonical ordinary qualification did not pass")
    require(report["strict_qualification"]["status"] == "FAIL" and not report["full_snapshot_qualification"],
            "Scoped observation was promoted to full qualification")
    public = directory / "public-custody"
    observed = report["public_custody"]
    require(observed == json.loads(read(public / "report.json")), "Embedded public report differs")
    require(len(observed["controls"]) == 12 and all(c["status"] == "PASS" for c in observed["controls"]),
            "Incomplete public corpus")
    require(observed["artifact_fence"]["status"] == "PASS" and observed["source_equal"],
            "Recorded public source/artifact fence failed")
    originals = observed["original_calls"]
    require(len(originals) == 21 and len({r["name"] for r in originals}) == 21, "Original call inventory differs")
    allowed_metadata = set(); allowed_rows = {}; original_count = 0; maximum_value = 0
    retained_files = {}
    for row in originals:
        name = row["name"]
        require(Path(name).name == name, "Noncanonical original record name")
        streams = {}
        for suffix in ("stdout", "stderr"):
            path = public / (name + ".rust." + suffix)
            streams[suffix] = read(path, row[suffix]); retained_files[str(path)] = row[suffix]
        if row["exit_code"] != 0:
            require(name.endswith("-refused") or name == "root-export-integrity", "Unexpected original refusal")
            continue
        require(not streams["stderr"], "Original successful command wrote stderr")
        raw = streams["stdout"]
        if name.startswith("export-") or name == "retained-before":
            rows = original_rows(raw); original_count += len(rows)
            allowed_metadata.add(identity(raw[:240])["sha256"])
            for index, (size, digest, value_size) in enumerate(rows):
                allowed_rows.setdefault(index, set()).add((size, digest))
                maximum_value = max(maximum_value, value_size)
        elif name.startswith("digest-") or name == "root-readback":
            require(len(raw) == 240, "Original metadata extent differs")
            allowed_metadata.add(identity(raw)["sha256"])
        else:
            require(name.startswith("seed-") and not raw, "Unexpected original command shape")
    calls_path = public / "calls.json"; calls_raw = read(calls_path); calls = json.loads(calls_raw)
    require(len(calls) == observed["native_public_calls"] == 132, "Native call inventory differs")
    rows_checked = metadata_checked = missing_rows = carrier_refusals = complete_closes = repeated_closes = 0
    for index, call in enumerate(calls):
        require(call["index"] == index, "Native call order differs")
        base = public / ("call-%04d" % index)
        request = read(base.with_suffix(".input.raw"), call["input"])
        retained_files[str(base.with_suffix(".input.raw"))] = call["input"]
        require(call["driver"] == call["expected_driver"], "Native carrier result differs")
        if call["driver"]:
            require(call["driver"] == 104 and len(request) == 641 and call["result_bytes"] == 0
                    and "output" not in call, "Carrier refusal published a result")
            carrier_refusals += 1
            continue
        raw = read(base.with_suffix(".output.raw"), call["output"])
        retained_files[str(base.with_suffix(".output.raw"))] = call["output"]
        require(len(raw) == call["result_bytes"], "Native result extent differs")
        if raw[:8] == b"SNPR0001":
            require(len(raw) >= 32, "Short snapshot response")
            op, status, size = struct.unpack_from("<3Q", raw, 8)
            require(size == len(raw) - 32 and status in (0, 64, 65, 100), "Snapshot response shape differs")
            if status == 0 and op == 1:
                require(size == 240 and identity(raw[32:])["sha256"] in allowed_metadata,
                        "Complete metadata differs from every actual original response")
                metadata_checked += 1
            elif status == 0 and op == 3:
                require(raw[32:] in (b"", bytes(8)), "Successful close has a nonzero reset count")
                complete_closes += size == 8; repeated_closes += size == 0
            else:
                require(status != 0, "Unexpected successful public operation")
        else:
            require(len(raw) >= 64 and raw[:8] == b"SVPR0001", "Unexpected row wire")
            op, sequence, status, result, size, owners, blocks = struct.unpack_from("<7Q", raw, 8)
            require(op == 6 and sequence > 0 and size == len(raw) - 64, "Row header differs")
            if status == 86:
                require(size == 0, "Missing row returned a payload"); missing_rows += 1
                continue
            require(status == 0 and (size, identity(raw[64:])["sha256"]) in allowed_rows.get(result, set()),
                    "Complete native row differs from actual original row at the same index")
            require(size >= 56, "Short complete row")
            n, k, v = struct.unpack_from("<3Q", raw, 64)
            require(n <= 128 and k <= 65536 and v <= 16777216 and size == 24 + n + k + v + 32,
                    "Native complete row widths differ")
            view = memoryview(raw); start = 88
            fields = (view[start:start+n], view[start+n:start+n+k], view[start+n+k:start+n+k+v])
            require(leaf(fields) == raw[-32:], "Native complete row digest differs")
            rows_checked += 1
    require(carrier_refusals == 4 and missing_rows == 8 and maximum_value == 16777216,
            "Required boundary observations missing")
    for path, expected in retained_files.items():
        read(Path(path), expected)
    require(read(calls_path) == calls_raw and read(report_path) == report_raw, "Evidence changed during readback")
    return {"schema": "trnm.hia.snapshot-public-independent-readback.v1", "status": "PASS",
            "qualification_directory": str(directory), "qualification_report": identity(report_raw),
            "calls_record": identity(calls_raw), "original_calls": len(originals), "native_calls": len(calls),
            "original_full_rows": original_count, "complete_native_rows_checked": rows_checked,
            "complete_metadata_checked": metadata_checked, "actual_maximum_value_bytes": maximum_value,
            "missing_row_responses": missing_rows, "precopy_carrier_refusals": carrier_refusals,
            "zero_resource_close_responses": complete_closes, "repeated_close_responses": repeated_closes,
            "retained_stream_files_checked": len(retained_files), "all_streams_unchanged_at_end": True,
            "native_execution_performed": False, "source_qualification_rerun": False,
            "full_snapshot_qualification": False, "physical_qualified": False,
            "limit": "Reads actual stored wires and full row hashes. Does not independently prove opaque pointer identity or post-destruction memory reads; those remain scoped runtime assertions in the retained qualifier."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qualification", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(); result = verify(args.qualification)
    with args.output.open("x") as out:
        out.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
