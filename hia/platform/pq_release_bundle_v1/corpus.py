"""Decode input-only fixture transport for the complete original public APIs.

This module does not import a candidate implementation or read candidate output.
Metadata conversion copies typed fields; it computes no signing message, digest,
quorum, authorization result, owner transition, or expected result.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

SCHEMA = "trnm.pq-release-bundle-normal-inputs.v1"
NORMAL_CORPUS_SHA256 = "f263391e60acb90719218f478fb072927274bf1d7a3a80e2e80ac83ce61a71b3"
INITIAL_ID = "__initial_root__"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def keys(value, expected, label):
    require(isinstance(value, dict) and set(value) == set(expected),
            "Input-only fields differ: " + label)


def uint(value, label):
    require(type(value) is int and 0 <= value < 1 << 64, "Unsigned transport field: " + label)
    return value


def hexadecimal(value, label, length=None):
    require(isinstance(value, str), "Hex transport field: " + label)
    raw = bytes.fromhex(value)
    require(raw.hex() == value, "Noncanonical hex transport: " + label)
    require(length is None or len(raw) == length, "Hex transport width: " + label)
    return raw


def signature_rows(values):
    require(isinstance(values, list), "Signature transport is not an array")
    result = []
    for row in values:
        keys(row, ("key_id", "signature"), "signature")
        hexadecimal(row["key_id"], "key_id", 32)
        hexadecimal(row["signature"], "signature")
        result.append(dict(row))
    return result


def metadata(raw):
    require(len(raw) == 184 and raw[:8] == b"RLPMETA1", "Metadata transport namespace/extent")
    role, generation, version, expiry = (
        int.from_bytes(raw[at:at + 8], "little") for at in (40, 48, 56, 64))
    present = int.from_bytes(raw[104:112], "little")
    rollback = int.from_bytes(raw[176:184], "little")
    require(1 <= role <= 4 and present in (0, 1) and rollback in (0, 1),
            "Metadata transport enum/Boolean")
    require(present == 1 or raw[112:144] == bytes(32), "Absent transport option has bytes")
    return {"network": raw[8:40].hex(), "role": role, "generation": generation,
        "version": version, "expiry": expiry, "checkpoint": raw[72:104].hex(),
        "previous": raw[112:144].hex() if present else None,
        "content": raw[144:176].hex(), "rollback": bool(rollback)}


def adapt(path, expected_sha256):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "Use a regular input-only corpus")
    raw = path.read_bytes()
    before = identity(raw)
    require(before["sha256"] == expected_sha256, "Input-only corpus identity differs")
    document = json.loads(raw)
    keys(document, ("schema", "initial", "rows"), "corpus")
    require(document["schema"] == SCHEMA and isinstance(document["rows"], list),
            "Input-only corpus schema differs")
    initial = document["initial"]
    keys(initial, ("root_wire_hex", "pin_hex", "initialized_at"), "initial")
    hexadecimal(initial["root_wire_hex"], "initial root")
    hexadecimal(initial["pin_hex"], "initial pin", 32)
    initialized = uint(initial["initialized_at"], "initialized_at")
    requests = [{"id": INITIAL_ID, "kind": "reset", "root": initial["root_wire_hex"],
        "pin": initial["pin_hex"], "at": initialized}]
    seen, events, kinds, row_inputs = {INITIAL_ID}, set(), Counter(), []
    for row in document["rows"]:
        require(isinstance(row, dict), "Input-only row is not an object")
        name = row.get("id")
        require(isinstance(name, str) and name and name not in seen, "Unique input-only row ID")
        seen.add(name)
        kind = row.get("kind")
        record = {"id": name, "kind": kind}
        if kind == "release":
            mode = row.get("mode")
            require(mode in ("ordinary", "bundle"), "Release transport mode")
            expected = {"id", "kind", "mode", "now", "metadata_wire_hex", "signatures"}
            if mode == "bundle":
                expected.add("bundle_wire_hex")
            keys(row, expected, "release")
            raw_metadata = hexadecimal(row["metadata_wire_hex"], "metadata wire", 184)
            request = {"id": name, "kind": "accept" if mode == "ordinary" else "bundle_accept",
                "at": uint(row["now"], "now"), "metadata": metadata(raw_metadata),
                "signatures": signature_rows(row["signatures"])}
            record.update(metadata_wire=identity(raw_metadata), signature_count=len(row["signatures"]))
            if mode == "bundle":
                raw_bundle = hexadecimal(row["bundle_wire_hex"], "bundle wire")
                request["bundle_wire"] = row["bundle_wire_hex"]
                record["bundle_wire"] = identity(raw_bundle)
            events.add(name)
        elif kind == "rotate":
            keys(row, ("id", "kind", "now", "root_wire_hex", "old_signatures", "new_signatures"),
                 "rotation")
            root_wire = hexadecimal(row["root_wire_hex"], "rotation root")
            request = {"id": name, "kind": "rotate", "at": uint(row["now"], "now"),
                "root": row["root_wire_hex"], "old_signatures": signature_rows(row["old_signatures"]),
                "new_signatures": signature_rows(row["new_signatures"])}
            record["root_wire"] = identity(root_wire)
            events.add(name)
        elif kind == "recover":
            keys(row, ("id", "kind", "event_ids", "expected_checkpoint_hex"), "recovery")
            hexadecimal(row["expected_checkpoint_hex"], "recovery checkpoint input", 32)
            require(isinstance(row["event_ids"], list)
                    and all(isinstance(name, str) and name in events for name in row["event_ids"]),
                    "Recovery references must name earlier raw input events")
            request = {"id": name, "kind": "recover", "root": initial["root_wire_hex"],
                "pin": initial["pin_hex"], "at": initialized, "events": list(row["event_ids"]),
                "checkpoint": row["expected_checkpoint_hex"], "install": False}
            record["event_count"] = len(row["event_ids"])
        else:
            raise ValueError("Unknown input-only event kind")
        kinds[request["kind"]] += 1
        requests.append(request)
        row_inputs.append(record)
    require(identity(path.read_bytes()) == before, "Input-only corpus changed during admission")
    encoded = b"".join((json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
                       for row in requests)
    binding = {"schema": "trnm.pq-release-bundle-original-input-transport.v1",
        "corpus": before, "source_schema": SCHEMA, "requests": identity(encoded),
        "input_rows": len(row_inputs), "request_rows": len(requests), "operations": dict(kinds),
        "input_rows_binding": row_inputs, "candidate_results_read": False,
        "business_result_computed": False, "signatures_changed": False,
        "recovery_checkpoint_is_explicit_corpus_input": True,
        "original_public_api_executed": False}
    return encoded, requests, binding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    encoded, _, binding = adapt(args.corpus, args.sha256)
    output = args.output.resolve()
    require(not output.exists() and not output.is_relative_to(Path(__file__).resolve().parents[3]),
            "Use fresh external transport output")
    output.mkdir(parents=True)
    (output / "requests.jsonl").write_bytes(encoded)
    (output / "input-binding.json").write_text(json.dumps(binding, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: binding[key] for key in ("corpus", "input_rows", "request_rows", "operations")},
                     sort_keys=True))


if __name__ == "__main__":
    main()
