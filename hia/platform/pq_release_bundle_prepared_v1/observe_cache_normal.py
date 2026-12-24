"""Compare actual prepared HIA with the old native verifier on normal signatures.

Only primitive behavior is observed. No sidecar is attached, authority recovered,
release installed, or complete owner qualified. The plan command loads no image.
"""
from __future__ import annotations
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import platform
import re
import struct
import subprocess
import sys
import time
import traceback

CORPUS_SHA = "f263391e60acb90719218f478fb072927274bf1d7a3a80e2e80ac83ce61a71b3"
HEPTA = "f33d8da316de8fdf27b504371f1a5310997ff548"
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
BINDING_SHA = "4d0f6898ffb9eb383670ab2547d1a4028ae5e5e58c466c162dc955b657214808"
OLD_IMAGE = {"bytes": 1776752, "sha256":
             "f66b3e49067a410b786703747b5919511ac9716f91aa370f24674a0f58a2bde4"}
OLD_BUILD_SHA = "bd2b0bf061a87578ffb00fde64ebba7ff441c6c629369a7d6c2c88f17def1a38"
PROGRAMS = {
    "cache_prepare": {"source": {"bytes": 193335, "sha256":
        "163577cacf7ad13bb21092b051fd09fef2e0faad6b524f49577191fc5fd51a48"},
        "symbol": "trnm_bundle_v1_cache_prepare", "function_count": 48},
    "cached_verify": {"source": {"bytes": 99624, "sha256":
        "b874f5862f8e71f64c57fdf46d5c97b4dd172f85759437e9d0d66cc2d667a6a5"},
        "symbol": "trnm_bundle_v1_cached_verify", "function_count": 41},
}
CACHE, WORK, GUARD, CACHE_TAIL, WORK_TAIL, PASSES = 36992, 32768, 64, 31, 29, 2
P, U = C.c_void_p, C.c_uint64


def require(okay, message):
    if not okay:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_identity(path):
    digest, count = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        for piece in iter(lambda: stream.read(1 << 20), b""):
            digest.update(piece)
            count += len(piece)
    return {"bytes": count, "sha256": digest.hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def fields(value, expected, label):
    require(isinstance(value, dict) and set(value) == set(expected),
            "Input-only field set differs: " + label)


def hexadecimal(value, size=None):
    require(isinstance(value, str), "Fixture hexadecimal field is not text")
    raw = bytes.fromhex(value)
    require(raw.hex() == value and (size is None or len(raw) == size),
            "Fixture hexadecimal encoding or extent differs")
    return raw


class Cursor:
    def __init__(self, raw):
        self.raw, self.at = raw, 0

    def take(self, count):
        end = self.at + count
        require(0 <= count and end <= len(self.raw), "Normal root transport extent differs")
        value, self.at = self.raw[self.at:end], end
        return value

    def number(self, width=8):
        return int.from_bytes(self.take(width), "little")


def root_transport(raw, index):
    cursor = Cursor(raw)
    require(cursor.take(8) == b"RLPROOT1", "Normal root transport tag differs")
    network = cursor.take(32)
    generation, expiry = cursor.number(), cursor.number()
    previous = cursor.take(32)
    groups, all_ids = {}, set()

    def group(role):
        threshold, count = cursor.number(2), cursor.number()
        require(1 <= threshold <= count <= 16, "Normal root role extent differs")
        values, previous_id = {}, None
        for _ in range(count):
            key_id, size = cursor.take(32), cursor.number()
            require(size == 1974 and key_id not in all_ids
                    and (previous_id is None or previous_id < key_id),
                    "Normal root key transport differs")
            values[key_id] = cursor.take(size)
            previous_id = key_id
            all_ids.add(key_id)
        groups[role] = {"threshold": threshold, "keys": values}

    group(0)
    require(cursor.number() == 4, "Normal corpus does not contain its four content roles")
    for role in range(1, 5):
        require(cursor.number(1) == role, "Normal corpus role ordering differs")
        group(role)
    require(cursor.at == len(raw), "Normal root has trailing transport bytes")
    return {"index": index, "wire": raw, "network": network, "generation": generation,
            "expiry": expiry, "previous": previous, "groups": groups}


def admit_normal(path):
    """Decode exact inputs only: no candidate answers, crypto results or calls."""
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    require(identity(raw)["sha256"] == CORPUS_SHA, "Retained normal corpus identity differs")
    document = json.loads(raw)
    fields(document, ("schema", "initial", "rows"), "corpus")
    require(document["schema"] == "trnm.pq-release-bundle-normal-inputs.v1",
            "Normal corpus schema differs")
    initial = document["initial"]
    fields(initial, ("root_wire_hex", "pin_hex", "initialized_at"), "initial")
    hexadecimal(initial["pin_hex"], 32)
    roots, key_slots, keys = [], {}, []

    def add_root(wire):
        root = root_transport(wire, len(roots))
        roots.append(root)
        for role, group in root["groups"].items():
            for key_id, spki in group["keys"].items():
                slot = "root-" + str(root["index"]).zfill(2) + "-key-" + str(len(keys)).zfill(2)
                record = {"slot": slot, "root_index": root["index"], "role": role,
                          "key_id": key_id, "spki": spki}
                key_slots[(root["index"], key_id)] = record
                keys.append(record)
        return root

    current = add_root(hexadecimal(initial["root_wire_hex"]))
    events, names, signature_count, recovery = [], set(), 0, None

    def signatures(rows, root, role):
        require(isinstance(rows, list), "Normal signature rows are not an array")
        result, seen = [], set()
        for row in rows:
            fields(row, ("key_id", "signature"), "signature")
            key_id = hexadecimal(row["key_id"], 32)
            signature = hexadecimal(row["signature"], 3309)
            require(key_id in root["groups"][role]["keys"] and key_id not in seen,
                    "Normal signature does not name its recorded root-role key")
            seen.add(key_id)
            result.append({"slot": key_slots[(root["index"], key_id)]["slot"],
                           "key_id": key_id, "signature": signature})
        return result

    for row in document["rows"]:
        require(isinstance(row, dict), "Normal event is not an object")
        name = row.get("id")
        require(isinstance(name, str) and re.fullmatch(r"[a-z0-9-]+", name)
                and name not in names, "Normal event ID differs")
        names.add(name)
        if row["kind"] == "release":
            expected = {"id", "kind", "mode", "now", "metadata_wire_hex", "signatures"}
            require(row["mode"] in ("ordinary", "bundle"), "Normal release mode differs")
            if row["mode"] == "bundle":
                expected.add("bundle_wire_hex")
            fields(row, expected, "release")
            metadata = hexadecimal(row["metadata_wire_hex"], 184)
            require(metadata[:8] == b"RLPMETA1", "Normal metadata namespace differs")
            role = int.from_bytes(metadata[40:48], "little")
            require(role in (1, 2, 3, 4)
                    and int.from_bytes(metadata[48:56], "little") == current["generation"],
                    "Normal metadata transport root/role differs")
            event = {"id": name, "kind": "release", "mode": row["mode"],
                     "metadata": metadata, "root_index": current["index"],
                     "signed": signatures(row["signatures"], current, role)}
        elif row["kind"] == "rotate":
            fields(row, ("id", "kind", "now", "root_wire_hex", "old_signatures", "new_signatures"),
                   "rotation")
            next_root = add_root(hexadecimal(row["root_wire_hex"]))
            old_signed = signatures(row["old_signatures"], current, 0)
            new_signed = signatures(row["new_signatures"], next_root, 0)
            event = {"id": name, "kind": "rotate", "root_index": next_root["index"],
                     "signed": [*old_signed, *new_signed],
                     "old_signature_count": len(old_signed), "new_signature_count": len(new_signed)}
            current = next_root
        elif row["kind"] == "recover":
            fields(row, ("id", "kind", "event_ids", "expected_checkpoint_hex"), "recovery")
            hexadecimal(row["expected_checkpoint_hex"], 32)
            require(row["event_ids"] == [event["id"] for event in events] and recovery is None,
                    "Normal recovery input order differs")
            recovery = {"id": name, "events": list(row["event_ids"]),
                        "owner_recovery_executed_by_this_primitive_observer": False}
            continue
        else:
            raise ValueError("Unknown normal input event")
        signature_count += len(event["signed"])
        events.append(event)
    require(len(roots) == 2 and len(keys) == 12 and len(events) == 8
            and signature_count == 14 and recovery is not None,
            "Exact normal corpus inventory differs")
    require(path.read_bytes() == raw, "Normal corpus changed during admission")
    summary = {
        "schema": "trnm.ml-dsa65-prepared-normal-plan.v1",
        "status": "INPUT_ADMITTED_RUNTIME_NOT_RUN", "corpus": identity(raw),
        "root_versions": len(roots), "cache_slots": len(keys),
        "unique_public_keys": len({row["key_id"] for row in keys}),
        "ordinary_event_inputs": len(events), "actual_signature_inputs": signature_count,
        "reuse_passes": PASSES, "planned_prepare_calls_per_backend": len(keys),
        "planned_cached_verify_calls_per_backend": signature_count * PASSES,
        "planned_old_native_verify_calls_per_backend": signature_count * PASSES,
        "root_cache_maps_kept_separate": True,
        "case_sources": [{"id": e["id"], "kind": e["kind"],
                         "signature_inputs": len(e["signed"])} for e in events],
        "recovery_input": recovery, "candidate_outputs_read": False,
        "new_signatures_generated": False, "native_image_loaded": False,
        "native_calls_executed": 0, "original_rust_differential": False,
        "owner_sidecar_integrated": False, "whole_owner_gate": False,
    }
    return {"summary": summary, "roots": roots, "keys": keys, "events": events}


class Watch:
    def __init__(self):
        self.files = {}

    def add(self, path, expected=None):
        path = Path(path).resolve(strict=True)
        require(path.is_file(), "Observation input is not a regular file")
        observed = file_identity(path)
        require(expected is None or observed == expected, "Bound file differs: " + str(path))
        require(path not in self.files or self.files[path] == observed,
                "Observation input changed during capture")
        self.files[path] = observed
        return observed

    def unchanged(self):
        require(all(file_identity(p) == v for p, v in self.files.items()),
                "Observation source or native input changed")
        return True


def bind_candidate(path, backend, watch):
    path = Path(path).resolve(strict=True)
    report_path = path.with_name("build.json")
    watch.add(report_path)
    report = json.loads(report_path.read_text())
    require(report["schema"] == "trnm.ml-dsa65-prepared-build.v1"
            and report["status"] == "PRIMITIVES_BUILT_NOT_EXECUTED"
            and report["backend"] == backend and report["native_compiled"] is True
            and report["source_unchanged"] is True and report["fallback_used"] is False
            and report["toolchain"]["revision"] == HEPTA
            and set(report["phases"]) == set(PROGRAMS),
            "Actual prepared native build identity differs")
    watch.add(path, report["image"])
    require(watch.add(path.with_name("cache-source-binding.json"),
                      report["source_binding"])["sha256"] == BINDING_SHA,
            "Prepared cache source binding differs")
    for phase, expected in PROGRAMS.items():
        row = report["phases"][phase]
        require(row["source"] == expected["source"] and row["symbol"] == expected["symbol"]
                and row["function_count"] == expected["function_count"]
                and row["backend"] == backend and row["fallback_used"] is False,
                "Actual cache phase differs")
        directory = path.parent / phase
        watch.add(directory / "source.hepta", expected["source"])
        for name, identity_name in (("original.o", "original_object"), ("private.o", "private_object"),
                                    ("original.text", "text"), ("private.text", "text")):
            watch.add(directory / name, row[identity_name])
        if backend == "selfhost":
            require(row["compiler"] == {"bytes": 673903, "sha256": COMPILER}
                    and row["borrowed_buffer_extent_limit"] is None,
                    "Actual Selfhost compiler binding differs")
        else:
            require(row["borrowed_buffer_extent_limit"] == 1048576,
                    "Original Direct borrowed domain differs")
    bind_report_files(path.parent, report, watch)
    return {"path": str(path), "image": report["image"],
            "build": {"path": str(report_path), **file_identity(report_path)},
            "source_binding": report["source_binding"], "backend": backend,
            "phase_sources": {p: r["source"] for p, r in report["phases"].items()}}


def bind_report_files(directory, report, watch):
    for name, expected in report["inputs"].items():
        watch.add(name, expected)
    for name, expected in report["artifacts"].items():
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts,
                "Build artifact path leaves its directory")
        watch.add(directory / relative, expected)


def bind_old(path, watch):
    path = Path(path).resolve(strict=True)
    watch.add(path, OLD_IMAGE)
    report_path = path.with_name("build.json")
    require(watch.add(report_path)["sha256"] == OLD_BUILD_SHA,
            "Retained actual old-native build receipt differs")
    report = json.loads(report_path.read_text())
    require(report["schema"] == "trnm.pq-release-bundle-v1-build.v1"
            and report["status"] == "LINKED_NOT_EXECUTED"
            and report["source_unchanged"] is True and report["image"] == OLD_IMAGE
            and report["backend"] == "selfhost" and report["toolchain"]["revision"] == HEPTA,
            "Retained original native source binding differs")
    bind_report_files(path.parent, report, watch)
    return {"path": str(path), "image": OLD_IMAGE,
            "build": {"path": str(report_path), **file_identity(report_path)},
            "comparison_scope": "Unchanged actual old native verifier, not original Rust execution"}


class Buffer:
    """A normal live allocation retaining its own guard bytes."""
    def __init__(self, size, data=None, fill=0):
        self.size = size
        self.storage = C.create_string_buffer(size + 2 * GUARD)
        self.base = C.addressof(self.storage)
        self.pointer = self.base + GUARD
        C.memset(self.base, 0xA7, GUARD)
        C.memset(self.pointer + size, 0xD3, GUARD)
        C.memset(self.pointer, fill, size)
        if data is not None:
            require(len(data) == size, "Normal buffer extent differs")
            self.put(data)

    def put(self, raw, at=0):
        require(0 <= at and at + len(raw) <= self.size, "Normal buffer copy extent differs")
        C.memmove(self.pointer + at, raw, len(raw))

    def read(self, at=0, size=None):
        size = self.size - at if size is None else size
        require(0 <= at and 0 <= size and at + size <= self.size, "Normal buffer read extent differs")
        return C.string_at(self.pointer + at, size)

    def fill(self, value, at=0, size=None):
        size = self.size - at if size is None else size
        require(0 <= at and 0 <= size and at + size <= self.size, "Normal buffer fill extent differs")
        C.memset(self.pointer + at, value, size)

    def guards(self):
        return (C.string_at(self.base, GUARD) == bytes([0xA7]) * GUARD
                and C.string_at(self.pointer + self.size, GUARD) == bytes([0xD3]) * GUARD)

    def same(self, before):
        return self.guards() and identity(self.read()) == before


def disjoint(*buffers):
    spans = sorted((v.base, v.base + v.size + 2 * GUARD) for v in buffers)
    require(all(0 < low < high < 1 << 64 for low, high in spans)
            and all(a[1] <= b[0] for a, b in zip(spans, spans[1:])),
            "Normal caller allocations overlap")


class Result(C.Structure):
    _fields_ = [("status", U), ("value", P)]


class View(C.Structure):
    _fields_ = [("data", P), ("size", U)]


class OldAPI:
    def __init__(self, path):
        self.library = C.CDLL(str(path))
        self.owned, self.created, self.dropped = [], 0, 0
        for prefix in ("trnm_pq", "trnm_pq_release", "trnm_pq_transition"):
            self.bind(prefix + "_kind", [P], U)
            self.bind(prefix + "_drop", [P], U)
        for name, args in {
            "trnm_pq_verifier_from_pinned_spki": [P, U, P],
            "trnm_pq_verify_exact_message": [P, P, U, P, U],
            "trnm_pq_release_root_from_rlr1": [P, U],
            "trnm_pq_release_root_signing_message": [P],
            "trnm_pq_transition_metadata_from_rlm1": [P, U],
            "trnm_pq_transition_metadata_signing_message": [P],
        }.items():
            self.bind(name, args, Result)
        for name in ("trnm_pq_key_public_spki", "trnm_pq_key_public_key_id",
                     "trnm_pq_message_authenticated_message", "trnm_pq_message_signer_key_id",
                     "trnm_pq_release_message_bytes", "trnm_pq_transition_bytes"):
            self.bind(name, [P], View)

    def bind(self, name, args, result):
        function = getattr(self.library, name)
        function.argtypes, function.restype = args, result

    def take(self, result, prefix, kind):
        require(result.status == 0 and result.value,
                "Old native call returned ABI status " + str(result.status))
        pointer = result.value
        self.owned.append((prefix, pointer))
        self.created += 1
        actual = getattr(self.library, prefix + "_kind")(pointer)
        require(actual == kind, "Old native result kind " + str(actual) + " differs from " + str(kind))
        return pointer

    def view(self, name, pointer):
        view = getattr(self.library, name)(pointer)
        require(view.size == 0 or view.data, "Old native returned an absent view")
        return C.string_at(view.data, view.size) if view.size else b""

    def drop(self, prefix, pointer):
        require((prefix, pointer) in self.owned, "Old native handle is not owned by this observer")
        code = getattr(self.library, prefix + "_drop")(pointer)
        require(code == 0, "Old native owner retirement failed")
        self.owned.remove((prefix, pointer))
        self.dropped += 1

    def verifier(self, key):
        spki, pin = Buffer(len(key["spki"]), key["spki"]), Buffer(32, key["key_id"])
        before = identity(spki.read()), identity(pin.read())
        pointer = self.take(self.library.trnm_pq_verifier_from_pinned_spki(
            spki.pointer, spki.size, pin.pointer), "trnm_pq", 3)
        require(self.view("trnm_pq_key_public_spki", pointer) == key["spki"]
                and self.view("trnm_pq_key_public_key_id", pointer) == key["key_id"]
                and spki.same(before[0]) and pin.same(before[1]),
                "Actual old verifier construction/public input differs")
        return pointer

    def message(self, event, roots):
        if event["kind"] == "release":
            prefix, kind = "trnm_pq_transition", 2
            raw = event["metadata"]
            constructor = self.library.trnm_pq_transition_metadata_from_rlm1
            encode = self.library.trnm_pq_transition_metadata_signing_message
            getter = "trnm_pq_transition_bytes"
        else:
            prefix, kind = "trnm_pq_release", 1
            raw = roots[event["root_index"]]["wire"]
            constructor = self.library.trnm_pq_release_root_from_rlr1
            encode = self.library.trnm_pq_release_root_signing_message
            getter = "trnm_pq_release_message_bytes"
        wire = Buffer(len(raw), raw)
        before = identity(raw)
        value = self.take(constructor(wire.pointer, wire.size), prefix, kind)
        encoded = self.take(encode(value), prefix, 4)
        message = self.view(getter, encoded)
        require(message and wire.same(before), "Actual old signing message/input differs")
        self.drop(prefix, encoded)
        self.drop(prefix, value)
        return message

    def verify(self, pointer, key, message, signature):
        incoming, signed = Buffer(len(message), message), Buffer(len(signature), signature)
        before = identity(message), identity(signature)
        started = time.perf_counter()
        value = self.take(self.library.trnm_pq_verify_exact_message(
            pointer, incoming.pointer, incoming.size, signed.pointer, signed.size), "trnm_pq", 102)
        seconds = time.perf_counter() - started
        require(self.view("trnm_pq_message_authenticated_message", value) == message
                and self.view("trnm_pq_message_signer_key_id", value) == key["key_id"]
                and self.view("trnm_pq_key_public_spki", pointer) == key["spki"]
                and self.view("trnm_pq_key_public_key_id", pointer) == key["key_id"]
                and incoming.same(before[0]) and signed.same(before[1]),
                "Old actual signature observation/public inputs differ")
        self.drop("trnm_pq", value)
        return {"status": 0, "kind": 102, "seconds": seconds,
                "actual_authenticated_message": identity(message),
                "actual_signer_key_id": key["key_id"].hex(),
                "inputs_and_guards_unchanged": True}

    def close(self):
        for prefix, pointer in list(reversed(self.owned)):
            self.drop(prefix, pointer)


def expected_matrix(spki):
    """Independent normal ExpandA byte observation using standard hashlib SHAKE."""
    rho, result = spki[22:54], bytearray()
    require(len(spki) == 1974 and len(rho) == 32, "Normal public-key extent differs")
    for row in range(6):
        for column in range(5):
            count = 1024
            while True:
                stream = hashlib.shake_128(rho + bytes((column, row))).digest(count)
                accepted = []
                for at in range(0, len(stream) - 2, 3):
                    value = int.from_bytes(stream[at:at + 3], "little") & 0x7FFFFF
                    if value < 8380417:
                        accepted.append(value)
                        if len(accepted) == 256:
                            break
                if len(accepted) == 256:
                    result.extend(struct.pack("<256I", *accepted))
                    break
                count *= 2
    require(len(result) == 30720, "Independent normal matrix extent differs")
    return bytes(result)


def native_observe(candidate, old_native, corpus, backend, output):
    output = Path(output).absolute()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    report = {
        "schema": "trnm.ml-dsa65-prepared-normal-native.v1", "status": "INCOMPLETE",
        "backend": backend, "normal_inputs_only": True, "new_signatures_generated": False,
        "original_rust_differential": False, "owner_sidecar_integrated": False,
        "whole_owner_gate": False, "service_budget_qualified": False,
        "production_activation": False, "retirement_accepted": False,
        "actual_prepare_calls": 0, "actual_cached_verify_calls": 0,
        "actual_old_verify_calls": 0, "keys": [], "calls": [], "messages": [],
        "internal_native_operation_counts_instrumented": False,
    }
    watch, api = Watch(), None
    try:
        require(platform.system() == "Linux" and platform.machine().lower() in ("x86_64", "amd64")
                and C.sizeof(P) == 8, "Original native ABI host differs")
        watch.add(Path(__file__))
        watch.add(corpus)
        inputs = admit_normal(corpus)
        report["input_plan"] = inputs["summary"]
        report["candidate"] = bind_candidate(candidate, backend, watch)
        report["old_native"] = bind_old(old_native, watch)
        api = OldAPI(report["old_native"]["path"])
        library = C.CDLL(report["candidate"]["path"])
        prepare = getattr(library, PROGRAMS["cache_prepare"]["symbol"])
        verify = getattr(library, PROGRAMS["cached_verify"]["symbol"])
        for function in (prepare, verify):
            function.argtypes = [P, U, P, U, P, U]
            function.restype = C.c_uint32
        work = Buffer(WORK + WORK_TAIL, fill=0xB5)
        values, old_keys, by_slot = {}, {}, {}
        for key in inputs["keys"]:
            by_slot[key["slot"]] = key
            old_keys[key["slot"]] = api.verifier(key)
            packet_raw = b"P65PREP1" + key["key_id"] + key["spki"]
            packet = Buffer(len(packet_raw), packet_raw)
            cached = Buffer(CACHE + CACHE_TAIL, fill=0xCC)
            disjoint(packet, cached, work)
            before = identity(packet_raw)
            work.fill(0x5A, 0, WORK)
            row = {"slot": key["slot"], "root_index": key["root_index"],
                   "role": key["role"], "key_id": key["key_id"].hex(),
                   "spki": identity(key["spki"]), "prepare_calls": 0, "verify_calls": 0,
                   "status": "INCOMPLETE"}
            report["keys"].append(row)
            save(output / "result.json", report)
            call_started = time.perf_counter()
            code = prepare(packet.pointer, packet.size, cached.pointer, cached.size,
                           work.pointer, work.size)
            row["prepare_seconds"] = time.perf_counter() - call_started
            row["prepare_calls"] += 1
            row["prepare_status"] = code
            report["actual_prepare_calls"] += 1
            require(code == 0, "Actual normal HIA key preparation refused")
            expected_header = (b"P65CACHE" + (65).to_bytes(8, "little") + key["key_id"]
                               + CACHE.to_bytes(8, "little") + (1).to_bytes(8, "little"))
            raw = cached.read(0, CACHE)
            require(raw[:64] == expected_header
                    and raw[64:128] == hashlib.shake_256(key["spki"][22:]).digest(64)
                    and raw[128:30848] == expected_matrix(key["spki"]),
                    "Actual derived cache header/tr/A_hat differs")
            require(packet.same(before) and cached.guards() and work.guards()
                    and cached.read(CACHE) == bytes([0xCC]) * CACHE_TAIL
                    and work.read(0, WORK) == bytes(WORK)
                    and work.read(WORK) == bytes([0xB5]) * WORK_TAIL,
                    "Actual normal prepare input/work/guard differs")
            cache_identity = identity(cached.read())
            values[key["slot"]] = {"buffer": cached, "identity": cache_identity, "row": row}
            (output / (key["slot"] + ".cache")).write_bytes(raw)
            row.update(status="PREPARED", cache=identity(raw), immutable_payload=cache_identity,
                       tr=identity(raw[64:128]), a_hat=identity(raw[128:30848]),
                       t1_2d_hat=identity(raw[30848:]),
                       independent_tr_and_a_hat_match=True,
                       t1_original_private_field_comparison_performed=False,
                       input_unchanged=True, guards_unchanged=True,
                       output_tail_unchanged=True, work_cleared=True, work_tail_unchanged=True)
            save(output / "result.json", report)
        messages = {}
        for index, event in enumerate(inputs["events"]):
            message = api.message(event, inputs["roots"])
            messages[event["id"]] = message
            name = "message-" + str(index).zfill(2) + ".bin"
            (output / name).write_bytes(message)
            report["messages"].append({"event": event["id"], "file": name,
                "message": identity(message), "source": "Actual unchanged old native signing-message API"})
        save(output / "result.json", report)
        for repetition in range(PASSES):
            for event in inputs["events"]:
                message = messages[event["id"]]
                for signature_index, signed in enumerate(event["signed"]):
                    key = by_slot[signed["slot"]]
                    state = values[signed["slot"]]
                    cached = state["buffer"]
                    require(cached.same(state["identity"]), "Prepared cache changed before reuse")
                    packet_raw = (b"P65VRFY1" + key["key_id"] + (3309).to_bytes(8, "little")
                                  + len(message).to_bytes(8, "little") + signed["signature"] + message)
                    packet = Buffer(len(packet_raw), packet_raw)
                    disjoint(cached, packet, work)
                    before = identity(packet_raw)
                    work.fill(0x5A, 0, WORK)
                    call = {"pass": repetition + 1, "event": event["id"],
                            "signature_index": signature_index, "slot": key["slot"],
                            "message": identity(message), "signature": identity(signed["signature"]),
                            "packet": before, "status": "INCOMPLETE"}
                    report["calls"].append(call)
                    save(output / "result.json", report)
                    reference = api.verify(old_keys[key["slot"]], key, message, signed["signature"])
                    report["actual_old_verify_calls"] += 1
                    call["old_native"] = reference
                    call_started = time.perf_counter()
                    code = verify(cached.pointer, cached.size, packet.pointer, packet.size,
                                  work.pointer, work.size)
                    call["cached_verify_seconds"] = time.perf_counter() - call_started
                    call["cached_status"] = code
                    report["actual_cached_verify_calls"] += 1
                    state["row"]["verify_calls"] += 1
                    require(code == 0 and reference["status"] == 0,
                            "Actual normal cached/old signature result differs")
                    require(cached.same(state["identity"]) and packet.same(before)
                            and work.guards() and work.read(0, WORK) == bytes(WORK)
                            and work.read(WORK) == bytes([0xB5]) * WORK_TAIL,
                            "Actual signature reuse changed cache/input/work/guard")
                    call.update(status="PASS", cache_unchanged=True, input_unchanged=True,
                                work_cleared=True, work_tail_unchanged=True, guards_unchanged=True)
                    save(output / "result.json", report)
        require(report["actual_prepare_calls"] == 12
                and report["actual_cached_verify_calls"] == report["actual_old_verify_calls"] == 28
                and all(row["prepare_calls"] == 1 for row in report["keys"])
                and all(row["verify_calls"] == 0 or row["verify_calls"] >= 2 for row in report["keys"])
                and all(v["buffer"].same(v["identity"]) for v in values.values()),
                "Actual preparation/reuse call inventory differs")
        api.close()
        require(not api.owned and api.created == api.dropped, "Old native handles remain live")
        report.update(
            status="NORMAL_PRIMITIVE_COMPARISON_PASS",
            source_unchanged=watch.unchanged(), prepare_once_per_cache=True,
            actual_reuse_passes=PASSES, old_handles_created=api.created,
            old_handles_dropped=api.dropped, live_old_handles_after_drop=0,
            cache_payload_bytes=12 * CACHE,
            selected_cache_slots=sum(row["verify_calls"] > 0 for row in report["keys"]),
            zero_signature_differences=True,
            timing={"prepare_seconds": sum(row["prepare_seconds"] for row in report["keys"]),
                    "cached_verify_seconds": sum(row["cached_verify_seconds"] for row in report["calls"]),
                    "old_native_verify_seconds": sum(row["old_native"]["seconds"] for row in report["calls"]),
                    "elapsed_times_are_observations_not_service_budget_qualification": True},
        )
    except BaseException:
        report.update(status="FAIL", traceback=traceback.format_exc())
    finally:
        if api is not None and api.owned:
            try:
                api.close()
                report["live_old_handles_after_cleanup"] = len(api.owned)
            except BaseException:
                report["cleanup_failure"] = traceback.format_exc()
                report["status"] = "FAIL"
        report["seconds"] = time.monotonic() - started
        report["observed_files"] = {str(p): v for p, v in sorted(watch.files.items())}
        report["retained_outputs"] = {p.name: file_identity(p) for p in sorted(output.iterdir())
                                      if p.is_file() and p.suffix in (".cache", ".bin")}
        save(output / "result.json", report)
    return report


def observe(candidate_paths, old_native, corpus, output):
    """Retain supervision even if a normal native child does not finish."""
    output = Path(output).absolute()
    output.mkdir(parents=True, exist_ok=False)
    script = Path(__file__).resolve()
    before = file_identity(script)
    report = {
        "schema": "trnm.ml-dsa65-prepared-normal-supervised.v1", "status": "INCOMPLETE",
        "runner": {"path": str(script), **before}, "normal_inputs_only": True,
        "original_rust_differential": False, "owner_sidecar_integrated": False,
        "whole_owner_gate": False, "service_budget_qualified": False,
        "production_activation": False, "retirement_accepted": False, "children": [],
    }
    started = time.monotonic()
    try:
        report["input_plan"] = admit_normal(corpus)["summary"]
        for backend, candidate in candidate_paths:
            directory = output / backend
            command = [sys.executable, "-B", str(script), "_native", "--candidate", str(candidate),
                       "--backend", backend, "--old-native", str(old_native), "--corpus", str(corpus),
                       "--output", str(directory)]
            row = {"backend": backend, "argv": command, "status": "RUNNING"}
            report["children"].append(row)
            save(output / "result.json", report)
            child_started = time.monotonic()
            try:
                completed = subprocess.run(command, capture_output=True, timeout=600,
                                           env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
                stdout, stderr, returncode = completed.stdout, completed.stderr, completed.returncode
            except subprocess.TimeoutExpired as error:
                stdout, stderr, returncode = error.stdout or b"", error.stderr or b"", None
                row["timeout_seconds"] = 600
            (output / (backend + ".stdout.raw")).write_bytes(stdout)
            (output / (backend + ".stderr.raw")).write_bytes(stderr)
            row.update(returncode=returncode, seconds=time.monotonic() - child_started,
                       stdout=identity(stdout), stderr=identity(stderr))
            result_path = directory / "result.json"
            require(result_path.is_file(), "Normal native child did not retain a result")
            result = json.loads(result_path.read_text())
            row.update(result={"path": str(result_path), **file_identity(result_path)},
                       native_status=result["status"])
            require(returncode == 0 and result["status"] == "NORMAL_PRIMITIVE_COMPARISON_PASS",
                    "Normal native primitive child did not pass: " + backend)
            row["status"] = "PASS"
            save(output / "result.json", report)
        require(file_identity(script) == before, "Normal observer source changed")
        report.update(status="NORMAL_PRIMITIVE_COMPARISON_PASS",
                      serial_native_execution=True, source_unchanged=True)
    except BaseException:
        report.update(status="FAIL", traceback=traceback.format_exc())
    finally:
        report["seconds"] = time.monotonic() - started
        save(output / "result.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan")
    plan.add_argument("--corpus", type=Path, required=True)
    plan.add_argument("--output", type=Path, required=True)
    native = commands.add_parser("_native")
    native.add_argument("--candidate", type=Path, required=True)
    native.add_argument("--backend", choices=("direct", "selfhost"), required=True)
    native.add_argument("--old-native", type=Path, required=True)
    native.add_argument("--corpus", type=Path, required=True)
    native.add_argument("--output", type=Path, required=True)
    run = commands.add_parser("observe")
    run.add_argument("--selfhost", type=Path, required=True)
    run.add_argument("--direct", type=Path)
    run.add_argument("--old-native", type=Path, required=True)
    run.add_argument("--corpus", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "plan":
        report = admit_normal(args.corpus)["summary"]
        args.output.mkdir(parents=True, exist_ok=False)
        report["runner"] = {"path": str(Path(__file__).resolve()), **file_identity(__file__)}
        save(args.output / "plan.json", report)
    elif args.command == "_native":
        report = native_observe(args.candidate, args.old_native, args.corpus, args.backend, args.output)
    else:
        candidates = [("selfhost", args.selfhost)]
        if args.direct is not None:
            candidates.append(("direct", args.direct))
        report = observe(candidates, args.old_native, args.corpus, args.output)
    print(json.dumps({key: report[key] for key in ("status", "seconds") if key in report},
                     sort_keys=True))
    if report["status"] == "FAIL":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
