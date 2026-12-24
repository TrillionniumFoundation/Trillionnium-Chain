"""Compare ordinary direct static consumers with the exact dynamic owner.

This gate never invokes ptrace or retries any rejected inode observation. It
qualifies packaging/linking, all public APIs, and diagnostic ownership only.
"""
from pathlib import Path
import argparse
import json
import shutil
import struct
import subprocess
import time

from hia.platform.worker_private_manual_append.observe import capture_files, compare_files
from hia.platform.worker_journal_write.contract import elf
from hia.platform.worker_private_automatic_submission.contract import require
from . import static_owner as package
from . import static_owner_clients as clients

HERE, ROOT = package.HERE, package.ROOT
identity, save = package.identity, package.save
ENVIRONMENT = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}


def compile_client(directory, source, target, clock, native, language, optimization, static,
                   *, plan=True, duplicate=False, allow_failure=False):
    compiler = Path("/usr/bin/cc" if language == "c" else "/usr/bin/g++").resolve(strict=True)
    argv = [compiler, "-std=" + ("c11" if language == "c" else "c++17"),
            "-" + optimization, "-Wall", "-Wextra", "-Werror", "-fPIE", "-pie"]
    inputs = [source, clock]
    for include in (HERE, HERE.parent / "worker_private_automatic_submission",
                    clients.RAW, clients.TYPED):
        argv += ["-I", include]
    if static:
        argv.append("-DTRNM_STATIC_OWNER=1")
    else:
        argv.append("-rdynamic")
    argv += ["-x", language, source, "-x", "none", clock]
    if static:
        archive = native / "owner.a"
        argv += ["-Wl,--whole-archive", archive]
        if duplicate:
            argv.append(archive)
        argv.append("-Wl,--no-whole-archive")
        inputs.append(archive)
        if plan:
            argv.append("-Wl,-T," + str(native / "owner_sections.ld"))
            inputs.append(native / "owner_sections.ld")
    else:
        argv.append("-ldl")
    argv += ["-Wl,-z,noexecstack,-z,relro,-z,now", "-o", target]
    before = {str(path): identity(path) for path in inputs}
    result = package.command(directory, argv, allow_failure=allow_failure)
    require(before == {str(path): identity(path) for path in inputs}, "Static client build input changed")
    save(directory / "inputs.json", before)
    return result


def execute(client, dynamic, directory, kind):
    directory.mkdir(parents=True, exist_ok=False)
    fs = directory / "fs"; fs.mkdir()
    capture_files(directory, "before")
    argv = [client, dynamic, "native", fs] if kind == "reuse" else [client, dynamic, fs]
    argv = list(map(str, argv))
    inputs = {str(path): identity(path) for path in (client, dynamic)}
    started = time.monotonic()
    try:
        process = subprocess.run(argv, capture_output=True, timeout=60, env=ENVIRONMENT)
        code, stdout, stderr, timed_out = process.returncode, process.stdout, process.stderr, False
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    (directory / "stdout.raw").write_bytes(stdout); (directory / "stderr.raw").write_bytes(stderr)
    capture_files(directory, "after")
    receipt = {"argv": argv, "environment": ENVIRONMENT, "inputs": inputs,
               "exit_code": code, "timed_out": timed_out, "timeout_seconds": 60,
               "seconds": time.monotonic() - started, "stdout": identity(directory / "stdout.raw"),
               "stderr": identity(directory / "stderr.raw")}
    save(directory / "observation.json", receipt)
    require(code == 0 and not timed_out and not stderr, "Ordinary static/dynamic client failed: " + str(directory))
    require(inputs == {str(path): identity(path) for path in (client, dynamic)}, "Executed client input changed")
    if kind == "reuse":
        require(len(stdout.splitlines()) == 24, "Frozen ordinary three-API call roster differs")
    else:
        value = json.loads(stdout)
        require(value["status"] == "PASS" and all(v is True for k, v in value.items() if k != "status"),
                "Owned lifetime operation failed")
    return stdout


def compare_pair(directory, kind, *, retain=True):
    left, right = directory / "dynamic", directory / "static"
    require((left / "stdout.raw").read_bytes() == (right / "stdout.raw").read_bytes(),
            "Static/dynamic complete client outputs differ")
    for stage in ("before", "after"):
        compare_files(left, right, stage)
    diagnostic = None
    if kind == "reuse":
        a = (left / "owned-diagnostic.raw").read_bytes()
        b = (right / "owned-diagnostic.raw").read_bytes()
        require(len(a) >= 640 and len(b) >= 640 and a[320:] == b[320:],
                "Static owned diagnostic payload differs")
        aw, bw = struct.unpack_from("<40Q", a), struct.unpack_from("<40Q", b)
        omitted = (8, 9, 35)  # Device/inode and address belong to separate child images.
        require(all(aw[index] == bw[index] for index in range(40) if index not in omitted),
                "Static owned diagnostic stable result fields differ")
        diagnostic = {"dynamic": identity(left / "owned-diagnostic.raw"),
                      "static": identity(right / "owned-diagnostic.raw"),
                      "all_payload_bytes_and_stable_result_words_compared": True, "noncomparable_identity_words": list(omitted)}
    result = {"status": "PASS", "kind": kind, "calls_per_role": 24 if kind == "reuse" else None,
              "complete_stdout_and_files_compared": True, "owned_diagnostic": diagnostic}
    if retain:
        save(directory / "comparison.json", result)
    return result


def controls(out, native, source, clock, reference):
    rows = []
    raw = bytearray(reference.read_bytes())
    _, sections, symbols, _ = elf(raw)
    entry = package.unique(symbols(".symtab"), "wpav2_replay_hia")
    section = next(value for value in sections.values() if value["index"] == entry["section"])
    offset = section["offset"] + entry["value"] - section["address"]
    raw[offset] ^= 1
    changed = out / "changed-hia-byte"
    changed.write_bytes(raw)
    try:
        package.inspect_consumer(changed, native)
    except ValueError as error:
        require("changed genuine HIA bytes" in str(error), "Changed HIA rejected at wrong boundary")
        rows.append({"case": "changed-genuine-hia-byte", "status": "REJECTED", "reason": str(error),
                     "artifact": identity(changed), "mutated_from": identity(reference),
                     "mutation_file_offset": offset, "mutation": "xor-1-one-byte", "executed": False})
    else:
        raise ValueError("Changed genuine static HIA byte accepted")
    for label, plan, duplicate in (("missing-section-plan", False, False), ("duplicate-owner", True, True)):
        target = out / label
        code, _, stderr = compile_client(out / (label + "-build"), source, target, clock, native,
                                        "c", "O2", True, plan=plan, duplicate=duplicate, allow_failure=True)
        if code != 0:
            require(code is not None and stderr, "Static negative link timed out or failed without evidence")
            rows.append({"case": label, "status": "REJECTED", "by": "actual-linker", "executed": False})
            continue
        try:
            package.inspect_consumer(target, native)
        except ValueError as error:
            rows.append({"case": label, "status": "REJECTED", "by": "linked-image-inspection",
                         "reason": str(error), "artifact": identity(target), "executed": False})
        else:
            raise ValueError("Invalid static owner layout/duplication accepted: " + label)
    save(out / "controls.json", rows)
    return rows


def qualify(output):
    out = Path(output).resolve(); out.mkdir(parents=True, exist_ok=False)
    before = package.sources(); save(out / "source-before.json", before)
    archive, manifest = package.build(out / "native")
    native = archive.parent
    dynamic = native / "native/owner.so"
    transport = clients.write(out / "client-source")
    fixture = ROOT / "hia/platform/worker_clock/qualification/clock_fixture.c"
    clock = out / "clock-fixture.o"
    package.command(out / "clock-build",
                    ["/usr/bin/cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                     "-c", fixture, "-o", clock])
    programs = out / "programs"; programs.mkdir()
    inspections, pairs, client_paths = {}, {}, {}
    for language, prefix in (("c", "c11"), ("c++", "cpp17")):
        for optimization in ("O0", "O2"):
            profile = prefix + "-" + optimization
            for kind in ("reuse", "lifetime"):
                source = out / "client-source" / (kind + ".c")
                outputs = {}
                for role in ("dynamic", "static"):
                    name = profile + "-" + kind + "-" + role
                    client = programs / name
                    compile_client(out / "compile" / name, source, client, clock, native,
                                   language, optimization, role == "static")
                    client_paths[name] = identity(client)
                    if role == "static":
                        inspections[name] = package.inspect_consumer(client, native)
                    outputs[role] = execute(client, dynamic, out / "pairs" / (profile + "-" + kind) / role, kind)
                require(outputs["dynamic"] == outputs["static"], "Direct/DLL client outputs differ")
                pairs[profile + "-" + kind] = compare_pair(out / "pairs" / (profile + "-" + kind), kind)
            print(json.dumps({"profile": profile, "status": "PASS", "consumer_pairs": 2}), flush=True)
    # Controls own a fresh directory; no negative artifact is executed.
    control_dir = out / "controls"; control_dir.mkdir()
    negative = controls(control_dir, native, out / "client-source/reuse.c", clock,
                        programs / "c11-O2-reuse-static")
    require(all(identity(out / "client-source" / name) == value for name, value in transport["files"].items()),
            "Authored direct/DLL transport source changed")
    after = package.sources(); save(out / "source-after.json", after)
    require(before == after == manifest["sources"], "Static qualification source interval changed")
    proof = {
        "schema": "trnm.worker-private-automatic-owner-static-qualification.v2", "status": "PASS",
        "source_inputs": before, "source_after": after, "native": manifest, "transport": transport,
        "programs": client_paths, "inspections": inspections, "pairs": pairs, "controls": negative,
        "genuine_hia_functions_per_static_image": 11, "public_apis": list(package.PUBLIC),
        "exactly_one_private_context_and_cache": True, "dynamic_reference": identity(dynamic),
        "original_three_api_fixture_calls_per_role": 24, "owned_lifetime_and_release": True,
        "runtime_host_business_proxy": False, "ptrace_invoked": False, "privilege_changed": False,
        "denied_inode_gate_closed": False, "original_rust_semantics_requalified_here": False,
        "production_dispatch_changed": False, "production_activation": False, "whole_worker_native": False,
    }
    save(out / "qualification.json", proof)
    verify(out)
    return proof



def load_json(path):
    return json.loads(Path(path).read_bytes())


def verify_command(directory):
    row = load_json(directory / "command.json")
    require(row["tool_before"] == row["tool_after"] == identity(row["argv"][0]),
            "Retained static packaging compiler or linker changed")
    require(not row["timed_out"] and row["exit_code"] is not None,
            "Retained static packaging command did not complete")
    for stream in ("stdout", "stderr"):
        require(identity(directory / (stream + ".raw")) == row[stream],
                "Retained static command stream changed")
    return row


def verify(output):
    out = Path(output).resolve()
    proof = load_json(out / "qualification.json")
    require(proof["status"] == "PASS"
            and proof["source_inputs"] == proof["source_after"] == package.sources()
            and load_json(out / "source-before.json") == proof["source_inputs"]
            and load_json(out / "source-after.json") == proof["source_after"],
            "Retained qualification source binding differs")
    native = out / "native"
    manifest = load_json(native / "static-owner.json")
    build = load_json(native / "build.json")
    require(manifest == proof["native"] == build["manifest"]
            and build["source_inputs"] == build["source_after"] == proof["source_inputs"],
            "Retained static manifest differs")
    require(identity(native / "owner.a") == identity(native / "owner-repeated.a") == manifest["archive"],
            "Retained reproducible archive differs")
    require(identity(native / "native/owner.so") == manifest["dynamic_reference"] == proof["dynamic_reference"],
            "Retained dynamic comparison image differs")
    require(identity(native / "private-plus-ack.o") == manifest["frozen_ack_partial_link"],
            "Retained actual frozen Ack coexistence link differs")
    objects = {name: native / "objects" / name for name, _ in package.MEMBERS}
    require(package.object_contract(objects) == manifest["object_profile"],
            "Retained complete member symbol/import contract differs")
    for name, expected in manifest["members"].items():
        require(identity(native / "objects" / name) == identity(native / "recovered" / name) == expected,
                "Retained archive object differs")
    for member, entry, source in package.GENUINE:
        require(package.contract.verify_renamed_hia_object(
                    (native / "native" / source).read_bytes(), objects[member].read_bytes(), "f0", entry)
                == manifest["genuine_hia_objects"][entry],
                "Retained genuine HIA object binding differs")
    transport = load_json(out / "client-source/transports.json")
    require(transport == proof["transport"]
            and all(identity(out / "client-source" / name) == expected
                    for name, expected in transport["files"].items()),
            "Retained ordinary test transports differ")
    require(len(proof["programs"]) == 16 and len(proof["inspections"]) == 8
            and len(proof["pairs"]) == 8, "Retained static consumer roster differs")
    for name, expected in proof["programs"].items():
        program = out / "programs" / name
        require(identity(program) == expected, "Retained executable differs: " + name)
        verify_command(out / "compile" / name)
        if name.endswith("-static"):
            require(package.inspect_consumer(program, native) == proof["inspections"][name],
                    "Retained final static image differs: " + name)
    for name, expected in proof["pairs"].items():
        directory = out / "pairs" / name
        kind = expected["kind"]
        require(load_json(directory / "comparison.json") == expected
                and compare_pair(directory, kind, retain=False) == expected,
                "Retained complete ordinary comparison differs")
        for role in ("dynamic", "static"):
            observation = directory / role
            row = load_json(observation / "observation.json")
            require(row["exit_code"] == 0 and row["timed_out"] is False
                    and not (observation / "stderr.raw").read_bytes(),
                    "Retained ordinary client did not succeed")
            require(row["inputs"] == {path: identity(path) for path in row["inputs"]},
                    "Retained observed input differs")
            for stream in ("stdout", "stderr"):
                require(identity(observation / (stream + ".raw")) == row[stream],
                        "Retained observed stream differs")
            stdout = (observation / "stdout.raw").read_bytes()
            if kind == "reuse":
                require(len(stdout.splitlines()) == 24, "Retained reusable call roster differs")
            else:
                value = json.loads(stdout)
                require(value["status"] == "PASS"
                        and all(v is True for k, v in value.items() if k != "status"),
                        "Retained diagnostic lifetime outcome differs")
    negative = load_json(out / "controls/controls.json")
    require(negative == proof["controls"]
            and [row["case"] for row in negative] ==
            ["changed-genuine-hia-byte", "missing-section-plan", "duplicate-owner"]
            and all(row["status"] == "REJECTED" and row["executed"] is False for row in negative),
            "Retained rejection control roster differs")
    changed = out / "controls/changed-hia-byte"
    original = out / "programs/c11-O2-reuse-static"
    require(identity(changed) == negative[0]["artifact"]
            and identity(original) == negative[0]["mutated_from"],
            "Retained one-byte control identity differs")
    raw = bytearray(original.read_bytes()); raw[negative[0]["mutation_file_offset"]] ^= 1
    require(raw == changed.read_bytes(), "Retained negative changes more than one HIA byte")
    try:
        package.inspect_consumer(changed, native)
    except ValueError as error:
        require(str(error) == negative[0]["reason"], "Retained HIA rejection boundary differs")
    else:
        raise ValueError("Retained changed-HIA control accepted")
    for row in negative[1:]:
        record = verify_command(out / "controls" / (row["case"] + "-build"))
        if row["by"] == "actual-linker":
            require(record["exit_code"] != 0 and (out / "controls" /
                    (row["case"] + "-build/stderr.raw")).read_bytes(),
                    "Retained invalid static link unexpectedly succeeded")
        else:
            candidate = out / "controls" / row["case"]
            require(identity(candidate) == row["artifact"], "Retained rejected image differs")
            try:
                package.inspect_consumer(candidate, native)
            except ValueError as error:
                require(str(error) == row["reason"], "Retained layout rejection boundary differs")
            else:
                raise ValueError("Retained invalid static layout accepted")
    for command_file in (native / "commands").rglob("command.json"):
        row = verify_command(command_file.parent)
        require(row["exit_code"] == 0 and not (command_file.parent / "stderr.raw").read_bytes(),
                "Retained native packaging operation failed")
    verify_command(out / "clock-build")
    result = {"status": "PASS", "qualified_consumer_pairs": 8, "static_images": 8,
              "genuine_hia_functions_per_static_image": 11, "rejection_controls": 3,
              "native_code_executed_by_readback": False, "ptrace_invoked": False,
              "source_and_artifact_bindings_rechecked": True}
    save(out / "verification.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = verify(args.output) if args.verify else qualify(args.output)
    print(json.dumps({"status": result["status"], "output": str(Path(args.output).resolve()),
                      "consumer_pairs": 8, "static_images": 8, "hia_functions_per_image": 11}))
