#!/usr/bin/env python3
"""Host the real Release PQ shadow qualifiers; retain only bounded evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import struct
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PIN = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
STAGES = ("observation", "quorum", "callback")
MAX_LEAF = 1 << 20
MAX_ARTIFACT = 8 << 20
LIMIT = 300
LIBRARIES = {"trnm_release_bundle", "trnm_crypto_primitives", "trnm_protocol", "zeroize"}
CASES = {
    "observation": (
        ("valid_first", 0), ("valid_second", 0),
        *((f"descriptor_byte_{n}", 4) for n in (0, 1, 32, 33, 40, 41, 48, 49, 56, 57, 88, 122, 153, 154)),
        ("none_is_not_some_zero", 4), ("altered_domain", 4), ("short_signature", 4),
        ("altered_signature", 4), ("replacement_public_key", 4),
        ("wrong_pin_precedes_short_signature", 3), ("malformed_spki_precedes_pin", 1),
        ("same_verifier_positive_after_refusal", 0)),
    "quorum": (
        ("two_signers", 0), ("two_in_reverse_order", 0), ("three_above_threshold", 0), ("maximum_16", 0),
        ("zero_signature", 105), ("below_threshold", 105), ("above_16", 105),
        ("duplicate_then_width", 107), ("first_width_then_duplicate", 106),
        ("unknown_before_duplicate", 108), ("duplicate_before_unknown", 107),
        ("unknown_mathematically_valid_cross_role", 108), ("width_before_later_unknown", 106),
        ("late_unknown_precedes_earlier_math", 108), ("late_duplicate_precedes_earlier_math", 107),
        ("late_invalid_pin_precedes_earlier_math", 109), ("check_all_past_threshold", 106),
        ("der_before_signature_width", 109), ("wrong_pin_before_width", 109),
        ("declared_width_outside_slot", 106), ("all_sixteen_at_max_threshold", 0),
        ("max_threshold_not_met", 105), ("wrong_exact_message_checkpoint", 106)),
    "callback": (
        ("valid", 0, "state", 0), ("valid_signature_wrong_generation", 204, "state", 204),
        ("valid_signature_wrong_network", 204, "state", 204),
        ("bad_signature_before_wrong_generation", 2, "quorum", 106),
        ("bad_locator_before_checkpoint", 2, "locator_mismatch", 0),
        ("invalid_unsigned_before_bad_signature", 2, "unsigned", 101),
        ("invalid_role_before_invalid_unsigned", 1, "outer", 1),
        ("declared_content_mismatch_before_invalid_unsigned", 1, "outer", 1),
        ("valid_signature_stale_candidate_checkpoint", 205, "state", 205),
        ("bad_signature_before_checkpoint", 2, "quorum", 106),
        ("valid_signature_expiry_before_wrong_generation", 203, "state", 203),
        ("identity_before_locator_and_math", 2, "identity_mismatch", 0),
        ("duplicate_locator_before_quorum_and_checkpoint", 2, "locator", 107),
        ("valid_cross_role_signature_refused", 2, "quorum", 108)),
}
PRIVATE = (
    *((name, 100) for name in ("empty_private_frame", "truncated_frame", "appended_byte",
        "duplicate_trusted_pins", "unsorted_trusted_pins", "trusted_zero_threshold", "reserved_byte",
        "invalid_transcript_domain", "invalid_transcript_optional_encoding")),
    ("source_role_mismatch", 110), ("source_network_mismatch", 110),
    ("source_generation_mismatch", 110), ("scratch_too_short", 102),
    ("count_precedes_scratch", 105), ("valid_exact_scratch", 0),
)
BACKENDS = ("direct", "selfhost")
COMMON = ("qualification.json", "rust-build.stdout.jsonl", "rust-build.stderr.raw")
RAW = ("process.json", "stdout.raw", "stderr.raw")
CALLBACK_PHASES = {"unsigned", "identity", "locator", "message", "quorum", "strict", "state"}
HELD_PHASES = {
    **{name: f"hia/src/release_bundle/{name}.hepta" for name in
       ("file_descriptor", "artifact_header", "content_claim_frame",
        "sha512_transcript_bootstrap", "raw_artifact_sha256")},
    "sha512_stream": "hia/src/crypto/sha512_stream.hepta",
}
HELD_JOIN = (
    ("same_held_artifact_and_signed_bundle", "complete", 0, [0, "state", 0]),
    ("same_size_incorrect_raw_bytes", "artifact", 6, None),
    ("valid_v0_scope_but_different_expected_strong_claim", "claim", 112, None),
    ("valid_held_content_then_original_invalid_quorum", "linked", 2, [2, "quorum", 106]),
)
LINKED_EXPORT = "trnm_release_shadow_v1"
LINKED_CONTROLS = (
    ("truncated_private_wire", 100, "wire", 100),
    ("nonzero_reserved", 100, "wire", 100),
    ("output_below_extent", 102, "wire", 102),
    ("unknown_role_pins_before_unsigned", 209, "outer", 209),
    ("anchor_refused_after_genuine_quorum", 111, "state", 111),
    ("wrong_locator_before_old_anchor", 2, "locator_mismatch", 0),
    ("valid_after_refusals", 0, "state", 0),
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def valid_hash(value, width=64):
    return type(value) is str and re.fullmatch(rf"[0-9a-f]{{{width}}}", value) is not None


def exact_json(raw):
    def unique(rows):
        out = {}
        for key, value in rows:
            require(key not in out, "duplicate evidence JSON key")
            out[key] = value
        return out

    def invalid(_):
        raise ValueError("non-finite evidence JSON")

    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def read(path, bound=MAX_LEAF):
    require(not any(p.is_symlink() for p in (path, *path.parents)) and path.is_file(),
            "expected unlinked regular evidence " + path.name)
    with path.open("rb") as file:
        data = file.read(bound + 1)
    require(len(data) <= bound, "evidence extent exceeded: " + path.name)
    return data


def obj(path):
    value = exact_json(read(path))
    require(type(value) is dict, "expected JSON object: " + path.name)
    return value


def save(path, data):
    path.write_text(json.dumps(data, sort_keys=True, allow_nan=False) + "\n")


def lineage():
    sha_env, run, attempt = [os.environ.get(k, "") for k in (
        "TRNM_EXPECTED_SOURCE_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")]
    require(valid_hash(sha_env, 40), "expected exact source SHA")
    for value in (run, attempt):
        require(re.fullmatch(r"[1-9][0-9]*", value) is not None, "expected exact Actions run/attempt")
    return {"head": sha_env, "run_id": run, "attempt": int(attempt)}


def source(path, line):
    value = obj(path)
    require(value.get("schema") == "trnm-ci-source-v1" and value.get("kind") == "head"
            and value.get("candidate") == value.get("tested_commit") == line["head"]
            and valid_hash(value.get("tested_tree"), 40)
            and value.get("tracked_worktree_verified") is True
            and value.get("tests_executed_by_identity_check") is False
            and all(type(value.get(k)) is int and value[k] > 0
                    for k in ("tracked_bytes", "tracked_entries")), "invalid full source identity")
    return value


def bootstrap(path, env_file, out):
    value = obj(path)
    compiler = Path(value.get("compiler") or "")
    require(value.get("status") == "PASS" and value.get("compiler_sha256") == PIN
            and compiler.is_absolute() and "\n" not in str(compiler) and "\r" not in str(compiler)
            and sha(read(compiler, 16 << 20)) == PIN, "unbound HIA bootstrap compiler")
    require(os.access(compiler, os.X_OK), "bootstrap compiler not executable")
    save(out / "bootstrap.json", {"status": "PASS", "compiler_sha256": PIN,
                                 "raw_bootstrap_sha256": sha(read(path))})
    with env_file.open("a") as f:
        f.write(f"HIA_NATIVE_COMPILER={compiler}\nHIA_NATIVE_COMPILER_SHA256={PIN}\n")


def stage_files(stage):
    if stage == "observation":
        return (*COMMON, "owned-verifier.json")
    if stage == "callback":
        return (*COMMON, *(f"{b}-{kind}-native-build.json" for b in BACKENDS
                           for kind in sorted(CALLBACK_PHASES)),
                *(f"{b}-linked-shadow.json" for b in BACKENDS),
                *(f"{b}-held-stream.json" for b in BACKENDS),
                "release-held-owner.elf", "release-held-owner-build.json",
                "release-held-owner-consumption.json", "initial-owner-fixture.raw")
    return (*COMMON, *(f"{b}-{kind}-native-build.json" for b in BACKENDS
                       for kind in ("quorum", "transcript")))


def script(stage):
    return f"hia/tests/qualify_release_pq_{stage}.py"


def run(work, out):
    line = lineage()
    before = source(out / "source-before.json", line)
    require(os.environ.get("HIA_NATIVE_COMPILER_SHA256") == PIN, "unbound native compiler")
    actual_source = subprocess.check_output(["git", "show", "-s", "--format=%H %T"], cwd=ROOT, timeout=15)
    require(actual_source.decode().split() == [line["head"], before["tested_tree"]],
            "wrong real process checkout")
    run_stages(work, out, line, before["tested_tree"])


def run_stages(work, out, line, tree):
    work.mkdir(mode=0o700)
    failed = False
    retained = 0

    def retain(path, data):
        nonlocal retained
        if len(data) > MAX_ARTIFACT - MAX_LEAF - retained:
            return False
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
        retained += len(data)
        return True

    for stage in STAGES:
        dest = out / stage
        dest.mkdir(mode=0o700)
        relative = script(stage)
        exe = [sys.executable, "-I", "-S", "-B", relative, "--output"]
        status, timed_out = None, False
        with tempfile.TemporaryDirectory(dir=work, prefix=stage + "-") as temp:
            original = Path(temp) / "original"
            try:
                completed = subprocess.run(exe + [str(original)], cwd=ROOT,
                    check=False, capture_output=True, timeout=LIMIT)
                status = completed.returncode
                stdout, stderr = completed.stdout, completed.stderr
            except subprocess.TimeoutExpired as error:
                timed_out = True
                stdout, stderr = error.stdout or b"", error.stderr or b""
            overflow = len(stdout) > MAX_LEAF or len(stderr) > MAX_LEAF
            for label, data in (("stdout.raw", stdout), ("stderr.raw", stderr)):
                if not retain(dest / label, data[:MAX_LEAF]):
                    overflow = True
            missing = []
            for rel in stage_files(stage):
                filename = "owned/build.json" if rel == "owned-verifier.json" else rel
                if not (original / filename).is_file():
                    missing.append(rel)
                    continue
                try:
                    raw = read(original / filename)
                    if rel == "owned-verifier.json":
                        # Keep the actual image binding, not the build driver's
                        # process environment or unneeded raw compiler requests.
                        build = exact_json(raw)
                        raw = (json.dumps({"status": build.get("status"),
                            "final_image": build.get("final_image"),
                            "full_build_receipt_sha256": sha(raw)}, sort_keys=True,
                            allow_nan=False) + "\n").encode()
                except ValueError:
                    missing.append(rel)
                    continue
                if not retain(dest / rel, raw):
                    missing.append(rel)
            error = status != 0 or timed_out or overflow or bool(missing)
            save(dest / "process.json", {"stage": stage, **line, "source_tree": tree,
                "argv": exe[1:], "returncode": status, "timed_out": timed_out,
                "deadline_seconds": LIMIT, "overflow": overflow, "missing": missing})
            failed |= error
    require(not failed, "at least one actual Release PQ qualifier did not produce complete evidence")


def roster(rows, name_key, status_key, expected, digest_keys):
    require(type(rows) is list and len(rows) == len(expected), "incomplete actual case roster")
    for row, (name, status) in zip(rows, expected, strict=True):
        require(type(row) is dict and row.get(name_key) == name and
                type(row.get(status_key)) is int and row[status_key] == status
                and all(valid_hash(row.get(k)) for k in digest_keys), "case identity or status differs")


def callback_transition(row, code):
    # A success marker alone does not establish the genuine final Rust output.
    require("transition_checkpoint" in row, "missing callback checkpoint comparison")
    transition = row["transition_checkpoint"]
    if code:
        require(transition is None, "callback produced a checkpoint on refusal")
    else:
        require(type(transition) is dict and set(transition) ==
                {"original", "native", "borrowed_snapshot_sha256"}
                and all(valid_hash(x) and x != "0" * 64 for x in transition.values())
                and transition["original"] == transition["native"],
                "callback checkpoint differs from the Rust owner")
    return transition


def linked_callback_receipt(value, backend, declared, native_source_hashes):
    dynamic = value.get("dynamic", {})
    units = value.get("units", {})
    require(value.get("schema") == "trnm.hia.release-shadow-linked.v1"
            and value.get("scope") == "qualification-only"
            and value.get("backend") == backend and value.get("bridge_language") == "C"
            and value.get("production_authority") is False
            and value.get("pure_hia_owner") is False and value.get("externally_reusable_token") is False
            and value.get("exports") == dynamic.get("dynamic_exports") == [LINKED_EXPORT]
            and dynamic.get("machine") == 62 and dynamic.get("kind") == "ET_DYN"
            and value.get("artifact_sha256") == declared and valid_hash(declared)
            and valid_hash(value.get("bridge_object_sha256"))
            and set(value.get("platform_tools", {})) == {"cc", "ld", "objcopy"}
            and set(value.get("bridge_inputs", {})) == {"bridge.c", "exports.map"}
            and all(valid_hash(x) for label in ("platform_tools", "bridge_inputs") for x in value[label].values())
            and set(units) == set(native_source_hashes) == CALLBACK_PHASES - {"strict"},
            "linked callback image, ownership scope or export differs")
    for name, unit in units.items():
        require(unit.get("symbol") == "trnm_release_shadow_" + name
                and unit.get("fallback_used") is False
                and unit.get("source_sha256") == native_source_hashes[name]
                and all(valid_hash(unit.get(k)) for k in ("raw_sha256", "linked_sha256", "text_sha256"))
                and (valid_hash(unit.get("compiler_wire_sha256")) if backend == "selfhost"
                     else unit.get("compiler_wire_sha256") is None)
                and (unit.get("local_scalar_exports") == [] if backend == "selfhost"
                     else type(unit.get("local_scalar_exports")) is list),
                "linked callback phase binding differs")


def held_join_receipt(report, current, checkpoint):
    data, bound, digest = (report.get(k) for k in
        ("held_raw_bytes", "held_encoded_charge", "held_origin_claim_sha256"))
    require(report.get("v0_signs_strong_content_claim") is False
            and type(data) is int and 8192 < data <= 64 * 1024
            and type(bound) is int and data + 128 <= bound <= data + 894
            and valid_hash(digest) and valid_hash(report.get("held_raw_sha256")), "held join origin differs")
    cases = current.get("held_and_signed")
    require(type(cases) is list and len(cases) == len(HELD_JOIN), "incomplete held-signature join")
    for row, (label, stage, code, terminal) in zip(cases, HELD_JOIN, strict=True):
        calls = row.get("actual_requested")
        require(row.get("label") == label and row.get("stage") == stage
                and type(row.get("status")) is int and row["status"] == code and row.get("consumed") == data
                and type(calls) is list and 3 <= len(calls) <= 16 and calls[-1] == 1
                and all(type(n) is int and 0 < n <= 8192 for n in calls)
                and sum(calls[:-1]) == data and row.get("linked_terminal") == terminal
                and row.get("held_claim_sha256") == (None if stage == "artifact" else digest)
                and row.get("linked_checkpoint") == (checkpoint if code == 0 else None)
                and row.get("published") is (code == 0), "held join stages, EOF, or complete output differ")


def held_build_receipt(value, backend, images):
    require(set(value) == set(images) == set(HELD_PHASES), "held native phase roster differs")
    for phase, source in HELD_PHASES.items():
        receipt = value[phase]
        claims = receipt.get("claims", {})
        observed_source = receipt.get("chain_migration", {})
        require(receipt.get("ok") is True and valid_hash(images[phase])
                and receipt.get("artifact_sha256") == images[phase]
                and observed_source.get("source_sha256") == sha(read(ROOT / source))
                and observed_source.get("backend") == backend
                and claims.get("direct_machine_code") is True and claims.get("fallback_used") is False
                and claims.get("self_hosted") is (backend == "selfhost")
                and (backend != "selfhost" or receipt.get("compiler_sha256") == PIN),
                "held native artifact source, emitter or evidence differs")


# This reader is independent of the native owner builder. It checks the retained
# executable, source closure and complete process bytes; it is not an execution
# attestation and does not turn fixture provisioning into production authority.
HELD_OWNER_UNITS = ("controller", "artifact", "descriptor", "unsigned", "identity",
                    "locator", "message", "quorum", "state")
HELD_OWNER_CALLS = {"controller": 392, "artifact": 622, "descriptor": 632,
                    "unsigned": 642, "identity": 652, "locator": 662,
                    "message": 672, "quorum": 682, "state": 612}
HELD_OWNER_PREFIX = "cc0a05dbac3746f723b45c7d7ce61329aca0dc353eed8b63fa74112ef7da5b38"
HELD_OWNER_SOURCES = {
    "controller": "platform/release_held_owner/controller.hepta",
    "artifact": "src/release_bundle/artifact_header.hepta",
    "descriptor": "src/release_bundle/file_descriptor.hepta",
    "unsigned": "src/release_bundle/unsigned_candidate.hepta",
    "identity": "src/release_bundle/pq_role_identity.hepta",
    "locator": "src/release_bundle/pq_signature_set.hepta",
    "message": "src/release_bundle/pq_signing_message.hepta",
    "quorum": "src/release_bundle/pq_bundle_callback_quorum.hepta",
    "state": "src/release_bundle/pq_bundle_checkpoint.hepta",
    "emitter": "platform/release_held_owner/emitter.hepta",
}
HELD_OWNER_DIRECT_INPUTS = (
    "platform/release_held_owner/build.py", "platform/build.py", "tests/native_support.py",
    "tools/toolchain.py", "toolchain.lock.json", "qualification/compiler-binding.json",
    "platform/release_held_owner/client.py", "platform/release_held_owner/transport.py",
    "tests/release_held_callback.py", "tests/rust_release_pq_callback_reference.rs",
    "tests/qualify_release_pq_callback.py", "tests/test_release_pq_signing.py",
)


def held_owner_build_receipt(image, value):
    require(type(value) is dict and value.get("schema") == "trnm.release-held-owner.native-build.v1"
            and value.get("status") == "BUILT" and type(value.get("artifact_bytes")) is int
            and 4096 < len(image) <= MAX_LEAF and value["artifact_bytes"] == len(image)
            and value.get("artifact_sha256") == sha(image)
            and value.get("private_mapping_bytes") == 2363392
            and value.get("raw_input_maximum") == 1048576
            and value.get("emitter_atomic_refusals") == 5
            and value.get("scope") == "one fresh initial-root, actual held File, original V0 callback, private state update"
            and all(value.get(k) is False for k in ("runtime_host_language", "caller_checked_result_accepted",
                "v0_signatures_bind_cch1", "production_authority", "production_activation")),
            "held owner native image or ownership scope differs")
    require(value.get("elf") == {"format": "ELF64LE", "machine": "x86_64", "type": "ET_EXEC",
                "entry": 4194480, "load_flags": "RX", "stack_flags": "RW", "interpreter": None,
                "dynamic_linker": False, "instruction_semantics_verified_by_this_check": False}
            and struct.unpack_from("<QQ", image, 96) == (len(image), len(image))
            and value.get("call_targets") == HELD_OWNER_CALLS,
            "held owner executable profile differs")
    normalized = bytearray(image[:4096])
    normalized[96:112] = bytes(16)
    for offset in HELD_OWNER_CALLS.values():
        require(image[offset] == 0xe8, "held owner direct call opcode differs")
        normalized[offset + 1:offset + 5] = bytes(4)
    require(sha(normalized) == value.get("normalized_adapter_sha256") == HELD_OWNER_PREFIX,
            "held owner syscall carrier differs")
    units, receipts = value.get("native_units"), value.get("receipts")
    require(type(units) is dict and set(units) == set(HELD_OWNER_UNITS)
            and type(receipts) is dict and set(receipts) == set(HELD_OWNER_SOURCES),
            "held owner phase roster differs")
    manifest = obj(ROOT / "hia/components.json")
    require(manifest.get("schema") == "trnm.hia.component-includes.v1"
            and type(manifest.get("includes")) is dict, "held owner component manifest differs")
    inputs = {name: sha(read(ROOT / "hia" / name)) for name in HELD_OWNER_DIRECT_INPUTS}
    cursor = 4096
    for name, entry in HELD_OWNER_SOURCES.items():
        closure = [entry, "components.json"]
        seen = set(closure)

        def visit(source_name, active=()):
            require(source_name not in active, "held owner cyclic source closure")
            rows = manifest["includes"].get(source_name, [])
            require(type(rows) is list, "held owner malformed source closure")
            for row in rows:
                require(type(row) is dict and set(row) == {"source", "functions"}
                        and type(row["functions"]) is list and row["functions"]
                        and all(type(f) is str for f in row["functions"]),
                        "held owner malformed source dependency")
                dependency = row["source"]
                require(type(dependency) is str and dependency.startswith(("src/", "platform/", "storage/"))
                        and dependency.endswith(".hepta") and Path(dependency).as_posix() == dependency
                        and ".." not in Path(dependency).parts and "\\" not in dependency,
                        "held owner noncanonical source dependency")
                require(dependency not in (*active, source_name), "held owner cyclic source closure")
                if dependency not in seen:
                    seen.add(dependency)
                    closure.append(dependency)
                    visit(dependency, (*active, source_name))

        visit(entry)
        expected_inputs = [{"path": path, "sha256": sha(read(ROOT / "hia" / path))}
                           for path in closure]
        inputs.update({row["path"]: row["sha256"] for row in expected_inputs})
        receipt = receipts[name]
        migration, claims = receipt.get("chain_migration", {}), receipt.get("claims", {})
        require(receipt.get("ok") is True and receipt.get("compiler_sha256") == PIN
                and receipt.get("kind") == ("shared" if name == "emitter" else "object")
                and receipt.get("exports") == ["f0"]
                and valid_hash(receipt.get("artifact_sha256")) and valid_hash(receipt.get("object_sha256"))
                and valid_hash(receipt.get("compiler_wire_sha256"))
                and all(claims.get(k) is True for k in ("direct_machine_code", "self_hosted"))
                and all(claims.get(k) is False for k in ("fallback_used", "python_emitter_used",
                                                        "whole_native_delivery_qualified"))
                and claims.get("external_linker_used") is (name == "emitter")
                and migration.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
                and migration.get("toolchain_revision") == "f33d8da316de8fdf27b504371f1a5310997ff548"
                and migration.get("backend") == "selfhost" and migration.get("whole_chain_native") is False
                and migration.get("hosted_build_driver") is True
                and migration.get("source_sha256") == expected_inputs[0]["sha256"]
                and migration.get("inputs") == expected_inputs,
                "held owner compiler or exact source closure differs")
        if name == "emitter":
            continue
        unit = units[name]
        require(type(unit) is dict and set(unit) == {"offset", "bytes", "sha256", "object_sha256"}
                and type(unit["offset"]) is int and unit["offset"] == cursor
                and type(unit["bytes"]) is int and 0 < unit["bytes"] <= len(image) - cursor
                and sha(image[cursor:cursor + unit["bytes"]]) == unit["sha256"]
                and unit["object_sha256"] == receipt["artifact_sha256"] == receipt["object_sha256"]
                and HELD_OWNER_CALLS[name] + 5 + struct.unpack_from("<i", image, HELD_OWNER_CALLS[name] + 1)[0] == cursor,
                "held owner actual phase bytes or call target differ")
        cursor += unit["bytes"]
    require(cursor == len(image) and value.get("source_inputs") == inputs,
            "held owner complete image/source extent differs")
    require(type(value.get("build_tools_sha256")) is dict
            and set(value["build_tools_sha256"]) == {"objcopy", "objdump", "readelf"}
            and all(valid_hash(x) for x in value["build_tools_sha256"].values()),
            "held owner build tool provenance differs")
    return sha(image)


def held_owner_consumption(value, artifact, report):
    def hex_bytes(text, size=None, maximum=MAX_LEAF):
        require(type(text) is str and len(text) % 2 == 0 and len(text) <= 2 * maximum
                and re.fullmatch("[0-9a-f]*", text) is not None
                and (size is None or len(text) == 2 * size), "held owner malformed raw bytes")
        return bytes.fromhex(text)

    require(type(value) is dict and value.get("schema") == "trnm.release-held-owner.consumption.v1"
            and value.get("backend") == "selfhost" and valid_hash(artifact)
            and value.get("native_artifact_sha256") == artifact
            and type(value.get("actual_calls")) is int and value["actual_calls"] == 8
            and all(value.get(k) is False for k in ("production_authority", "production_activation",
                                                   "v0_signatures_bind_cch1")),
            "held owner consumed image or scope differs")
    owner, rows = value.get("initial_owner"), value.get("rows")
    require(type(owner) is dict and owner.get("source") == "complete original PqReleaseAuthorityV1 fixture"
            and type(owner.get("initialized_at")) is int and owner["initialized_at"] == 9
            and type(owner.get("owner_now")) is int and owner["owner_now"] == 9
            and type(rows) is list and len(rows) == 8, "held owner startup or call roster differs")
    root = hex_bytes(owner.get("root_hex"), maximum=352000)
    require(104 <= len(root) <= 352000, "held owner initial root extent differs")
    root_digest = hex_bytes(owner.get("expected_root"), 32)
    initial = hex_bytes(owner.get("initial_checkpoint"), 32)
    context = hex_bytes(owner.get("context_hex"), 141)
    require(context[:4] == b"CCH1", "held owner independent context differs")
    footer = (b"RHCFR001" + struct.pack("<Q", len(root)) + root_digest
              + struct.pack("<Q", owner["initialized_at"]) + context + root)
    require(sha(footer) == report.get("initial_owner_fixture_footer_sha256"),
            "held owner root is not the original initial-root fixture")
    data, bound = report.get("held_raw_bytes"), report.get("held_encoded_charge")
    require(type(data) is int and 8192 < data <= 65536
            and type(bound) is int and data + 128 <= bound <= data + 894
            and report.get("v0_signs_strong_content_claim") is False,
            "held owner original content scope differs")
    origin = None
    for index, row in enumerate(rows):
        backend, case = BACKENDS[index // 4], index % 4
        label = HELD_JOIN[case][0]
        category, detail = ((0, 0), (2, 6), (3, 112), (4, 2))[case]
        require(type(row) is dict and row.get("label") == label
                and row.get("comparison_backend") == backend and type(row.get("process_exit")) is int
                and row["process_exit"] == 0 and row.get("stderr_hex") == "",
                "held owner actual process or ordered call differs")
        wire = hex_bytes(row.get("input_hex"))
        raw = hex_bytes(row.get("output_hex"), 512)
        require(len(wire) >= 450 + len(root) + 155 and wire[:8] == b"RHOFD001"
                and raw[:8] == b"RHORES01"
                and row.get("wire_sha256") == sha(wire) and row.get("result_sha256") == sha(raw),
                "held owner complete raw process bytes differ")
        root_size, bundle_size, count, initialized, now, reads, budget = struct.unpack_from("<7Q", wire, 8)
        require((root_size, count, initialized, now, reads, budget) == (len(root), 2, 9, 9, 1, 1048576)
                and 0 < bundle_size <= MAX_LEAF
                and len(wire) == 450 + root_size + bundle_size + 155 + 2 + count * 4130
                and wire[64:96] == root_digest and wire[96:237] == context
                and wire[450:450 + root_size] == root, "held owner complete private input differs")
        claim = wire[237:450]
        if origin is None:
            origin = claim
            require(claim[:141] == context and sha(claim) == report.get("held_origin_claim_sha256"),
                    "held owner original expected claim differs")
        expected_claim = origin[:-1] + bytes([origin[-1] ^ 1]) if case == 2 else origin
        require(claim == expected_claim, "held owner expected-claim refusal fixture differs")
        start = 450 + root_size
        bundle = wire[start:start + bundle_size]
        metadata = wire[start + bundle_size:start + bundle_size + 155]
        require(initial == metadata[57:89],
                "held owner initial checkpoint differs from the original signed fixture")
        packed = wire[start + bundle_size + 155:]
        require(packed[:2] == b"\x02\x00", "held owner signature roster differs")
        signatures = []
        for slot_index in range(2):
            slot = packed[2 + slot_index * 4130:2 + (slot_index + 1) * 4130]
            width = struct.unpack_from("<H", slot, 32)[0]
            require(width == 3309 and slot[34 + width:] == bytes(4096 - width),
                    "held owner original signature bytes differ")
            signatures.append(slot[:32] + slot[34:34 + width])
        original = report["backends"][backend]["rows"][0 if case < 3 else 3]
        success = report["backends"][backend]["rows"][0]["transition_checkpoint"]
        checkpoint = hex_bytes(success["original"], 32)
        fixture = (bytes([original["actual_original"]]) + (checkpoint if case < 3 else bytes(32))
                   + metadata + b"".join(signatures) + bundle)
        require(sha(fixture) == original["public_fixture_sha256"],
                "held owner private input is not the genuine original signed fixture")
        expected_words = {"category": (8, category), "detail": (16, detail),
            "actual_read_calls": (24, (data + 8191) // 8192 + 1), "actual_read_bytes": (32, data),
            "reads_reserved": (40, 1), "bytes_reserved": (48, bound), "budget_exhausted": (56, 0),
            "duplicated": (72, 1), "duplicate_close_attempted": (80, 1), "initial_offset": (88, 0),
            "current_version": (192, struct.unpack_from("<Q", metadata, 41)[0] if case == 0 else 0),
            "current_present": (200, 1 if case == 0 else 0), "last_actual_request": (488, 1)}
        for key, (offset, expected) in expected_words.items():
            require(type(row.get(key)) is int and row[key] == expected
                    and struct.unpack_from("<Q", raw, offset)[0] == expected,
                    "held owner raw status, state or physical read accounting differs")
        require(type(row.get("shared_fd_offset")) is int and row["shared_fd_offset"] == data
                and row.get("published") is (case == 0)
                and raw[64:72] == bytes(8) and raw[453:456] == bytes(3) and raw[496:] == bytes(16)
                and raw[96:128] == initial and raw[160:192] == root_digest
                and row.get("initial_checkpoint") == initial.hex()
                and row.get("root_digest") == root_digest.hex(),
                "held owner descriptor EOF, startup or reserved output differs")
        current = checkpoint if case == 0 else initial
        content = metadata[122:154] if case == 0 else bytes(32)
        require(raw[128:160] == current and row.get("current_checkpoint") == current.hex()
                and raw[208:240] == content and row.get("current_content") == content.hex()
                and raw[240:453] == (origin if case == 0 else bytes(213))
                and raw[456:488] == (hex_bytes(success["borrowed_snapshot_sha256"], 32) if case == 0 else bytes(32))
                and row.get("claim_sha256") == (sha(origin) if case == 0 else None),
                "held owner published content, checkpoint or refusal atomicity differs")
        if index >= 4:
            previous = rows[case]
            require({k: v for k, v in row.items() if k != "comparison_backend"} ==
                    {k: v for k, v in previous.items() if k != "comparison_backend"},
                    "held owner comparison backends disagree on complete process bytes")


def validate_stage(root, stage, line, tree, lock):
    process = obj(root / "process.json")
    require(process.get("stage") == stage and all(process.get(k) == v and type(process[k]) is type(v)
            for k, v in line.items()) and process.get("source_tree") == tree
            and process.get("argv") == ["-I", "-S", "-B", script(stage), "--output"]
            and type(process.get("returncode")) is int and process["returncode"] == 0
            and process.get("timed_out") is False and process.get("overflow") is False
            and process.get("deadline_seconds") == LIMIT and process.get("missing") == [],
            "actual qualifier execution failed or has wrong lineage")
    actual = obj(root / "stdout.raw")
    require(actual.get("status") == "PASS" and actual.get("source_head") == line["head"]
            and read(root / "stderr.raw") == b"", "unexpected actual qualifier terminal stream")
    report = obj(root / "qualification.json")
    require(report.get("status") == "PASS" and report.get("source_state") == "committed-clean"
            and report.get("source_head") == line["head"] and report.get("source_tree") == tree,
            "wrong qualifier source provenance")
    original = report.get("locked_original" if stage == "callback" else "rust", {})
    require(original.get("rust_pin") == "1.95.0" and original.get("workspace_lock_sha256") == lock
            and valid_hash(original.get("original_binary_sha256"))
            and valid_hash(original.get("public_adapter_sha256"))
            and set(original.get("libraries", {})) == LIBRARIES
            and all(valid_hash(x) for x in original["libraries"].values()), "missing locked original Rust artifacts")
    commands = [exact_json(raw) for raw in read(root / "rust-build.stdout.jsonl").splitlines()]
    libs = {c.get("target", {}).get("name") for c in commands if c.get("reason") == "compiler-artifact"
            and any(p.endswith(".rlib") for p in c.get("filenames", []))}
    require(LIBRARIES <= libs and commands and commands[-1].get("reason") == "build-finished"
            and commands[-1].get("success") is True and bool(read(root / "rust-build.stderr.raw")),
            "missing real Cargo compiler event roster")
    require(set(report.get("backends", {})) == set(BACKENDS), "both actual native emitters required")
    if stage == "callback":
        image = read(root / "release-held-owner.elf")
        digest = held_owner_build_receipt(image, obj(root / "release-held-owner-build.json"))
        require(sha(read(root / "initial-owner-fixture.raw")) == report.get("initial_owner_fixture_footer_sha256"),
                "held owner original fixture footer artifact differs")
        held_owner_consumption(obj(root / "release-held-owner-consumption.json"), digest, report)
    hashes = {}
    for backend in BACKENDS:
        current = report["backends"][backend]
        if stage == "observation":
            require(report.get("release_authorized") is False and report.get("quorum_verified") is False
                    and report.get("secret_material_retained") is False
                    and report.get("qualification_only") is True
                    and current.get("valid_identities") == current.get("role_identity_refusals") == 8,
                    "incorrect single-signature scope")
            roster(current.get("observations"), "name", "status", CASES[stage],
                   ("message_sha256", "public_observation_sha256"))
            build = obj(root / "owned-verifier.json")
            image = report.get("owned_verifier_image", {})
            require(build.get("status") == "PASS" and build.get("final_image") == image
                    and valid_hash(image.get("sha256"))
                    and valid_hash(build.get("full_build_receipt_sha256")),
                    "missing actual owned verifier build")
            hashes[backend] = {"identity": current.get("role_identity_image_sha256"),
                               "transcript": current.get("transcript_image_sha256")}
        elif stage == "quorum":
            require(report.get("release_authorized") is False
                    and report.get("trusted_snapshot_is_current_proved") is False
                    and report.get("ephemeral_secret_input_or_output") is False
                    and current.get("original_owner_synthetic_accept_reached") is True,
                    "incorrect quorum scope")
            roster(current.get("differential"), "case", "status", CASES[stage], ("public_request_sha256",))
            roster(current.get("private_boundary"), "case", "status", PRIVATE, ("public_request_sha256",))
            hashes[backend] = {k: current.get(f"native_{k}_sha256") for k in ("quorum", "transcript")}
        else:
            require(report.get("production_authority") is False and report.get("native_same_call_token") is False
                    and report.get("test_only_composition") is True and report.get("native_shadow_checkpoint") is True
                    and report.get("same_call_linked_shadow") is True and report.get("linked_bridge_language") == "C",
                    "incorrect callback scope")
            rows = current.get("rows")
            roster(rows, "case", "native", tuple(row[:2] for row in CASES[stage]), ("public_fixture_sha256",))
            for row, (_, code, phase, subcode) in zip(rows, CASES[stage], strict=True):
                trace = row.get("native_phases")
                require(type(row.get("actual_original")) is int and row["actual_original"] == code
                        and type(trace) is list and trace and trace[-1] == [phase, subcode]
                        and row.get("linked_terminal") == [code, phase, subcode],
                        "callback stage, linked terminal or original outcome differs")
                transition = callback_transition(row, code)
                if backend == "selfhost":
                    counterpart = next(other for other in report["backends"]["direct"]["rows"]
                                       if other["case"] == row["case"])
                    require(transition == counterpart["transition_checkpoint"]
                            and row["public_fixture_sha256"] == counterpart["public_fixture_sha256"],
                            "callback emitters disagree on the exact public fixture or checkpoint")
            hashes[backend] = current.get("images", {})
            require(set(hashes[backend]) == CALLBACK_PHASES, "missing callback phase image")
            require(current.get("linked_private_controls") ==
                    [{"label": label, "status": code, "stage": phase, "detail": detail}
                     for label, code, phase, detail in LINKED_CONTROLS], "linked callback controls differ")
            linked_callback_receipt(obj(root / f"{backend}-linked-shadow.json"), backend,
                    current.get("linked_elf_sha256"),
                    {name: obj(root / f"{backend}-{name}-native-build.json")["chain_migration"]["source_sha256"]
                     for name in CALLBACK_PHASES - {"strict"}})
            held_join_receipt(report, current, rows[0]["transition_checkpoint"]["original"])
            held_build_receipt(obj(root / f"{backend}-held-stream.json"), backend, current.get("held_images", {}))
            if backend == "selfhost":
                prior = report["backends"]["direct"]
                require(current["linked_elf_sha256"] != prior["linked_elf_sha256"]
                        and all(current["held_images"][name] != prior["held_images"][name] for name in HELD_PHASES)
                        and current["held_and_signed"] == prior["held_and_signed"],
                        "joined callback emitters or observations differ")
        require(all(valid_hash(x) for x in hashes[backend].values()), "missing emitted machine identity")
        if stage != "observation":
            for kind, digest in hashes[backend].items():
                receipt = obj(root / f"{backend}-{kind}-native-build.json")
                claims = receipt.get("claims", {})
                require(receipt.get("artifact_sha256") == digest and receipt.get("ok") is True
                        and claims.get("fallback_used") is False
                        and claims.get("direct_machine_code") is True
                        and claims.get("self_hosted") is (backend == "selfhost")
                        and (backend != "selfhost" or (receipt.get("compiler_sha256") == PIN
                             and claims.get("python_emitter_used") is False)),
                        "unbound or fallback emitted machine")
    require(hashes["direct"].keys() == hashes["selfhost"].keys()
            and all(hashes["direct"][k] != hashes["selfhost"][k] for k in hashes["direct"]),
            "distinct real machine emitters required")


def validate(out):
    line = lineage()
    before = source(out / "source-before.json", line)
    after = source(out / "source-after.json", line)
    require(before == after, "full source changed during Release PQ qualification")
    bound = obj(out / "bootstrap.json")
    require(bound.get("status") == "PASS" and bound.get("compiler_sha256") == PIN
            and valid_hash(bound.get("raw_bootstrap_sha256")), "missing compiler bootstrap")
    lock = sha(read(ROOT / "trillionnium/Cargo.lock"))
    files = {}
    for name in ("source-before.json", "source-after.json", "bootstrap.json"):
        files[name] = sha(read(out / name))
    for stage in STAGES:
        validate_stage(out / stage, stage, line, before["tested_tree"], lock)
        for leaf in (*stage_files(stage), *RAW):
            name = stage + "/" + leaf
            files[name] = sha(read(out / name))
    actual = {p.relative_to(out).as_posix() for p in out.rglob("*")
              if p.is_symlink() or not p.is_dir()}
    report = {"schema": "trnm.hia.release-pq-hosted-evidence.v1", "status": "PASS",
              **line, "source_tree": before["tested_tree"], "case_counts_per_emitter":
              {k: len(v) for k, v in CASES.items()}, "files": files,
              "production_authority": False, "native_same_call_token": False}
    if "readback.json" in actual:
        require(obj(out / "readback.json") == report, "retained readback does not match actual evidence")
        actual.remove("readback.json")
    require(actual == set(files), "unexpected or missing bounded Release PQ evidence members")
    require(sum((out / name).stat().st_size for name in files) <= MAX_ARTIFACT,
            "total Release PQ evidence extent exceeded")
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("bootstrap", "run", "verify"))
    cli.add_argument("--output", required=True, type=Path)
    cli.add_argument("--work", type=Path)
    cli.add_argument("--bootstrap", type=Path)
    cli.add_argument("--github-env", type=Path)
    args = cli.parse_args()
    if args.action == "bootstrap":
        bootstrap(args.bootstrap, args.github_env, args.output)
    elif args.action == "run":
        run(args.work, args.output)
    else:
        try:
            report = validate(args.output)
        except (ValueError, OSError, TypeError, KeyError) as error:
            save(args.output / "readback.json", {"status": "FAIL", "error": str(error),
                                                  "production_authority": False})
            raise
        save(args.output / "readback.json", report)
        print(json.dumps({"status": "PASS", "source_head": report["head"],
                          "case_counts_per_emitter": report["case_counts_per_emitter"]},
                         sort_keys=True))


if __name__ == "__main__":
    main()
