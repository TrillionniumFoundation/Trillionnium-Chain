"""Package the qualified ARM CAS owner as one private deterministic archive."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import struct
import subprocess
import time
import traceback
from . import contract as c
from . import original_binding as base
from . import namespace
from . import elf_binding

require = c.require

def save(path, value):
    return c.write_new(path, (json.dumps(value, sort_keys=True, indent=2) + "\n").encode())

def record_platform(path, destination):
    given = Path(path)
    actual = given.resolve(strict=True)
    before = actual.stat()
    require(stat.S_ISREG(before.st_mode), "actual regular platform input")
    raw = actual.read_bytes()
    after = actual.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mode, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mode, after.st_mtime_ns, after.st_ctime_ns),
            "whole actual platform input interval")
    copy = c.write_new(destination, raw)
    return {"path": str(given), "resolved": str(actual), "identity": c.identity(raw),
            "mode": stat.S_IMODE(before.st_mode), "link_count": before.st_nlink, "copy": copy}

def admitted_native(inputs):
    constructor = json.loads(inputs["constructor-result.json"])
    emission = json.loads(inputs["emission-result.json"])
    composition = json.loads(inputs["composition-result.json"])
    dependencies = json.loads(inputs["dependency-result.json"])
    require(constructor["status"] == composition["status"] == "PASS" and
            constructor["hia_constructor_executed"] and len(constructor["constructor_calls"]) == 11 and
            len(constructor["commands"]) == 9 and constructor["actual_hia_owner_equals_reviewed_as_reference"],
            "actual original HIA constructor qualification")
    require(constructor["object"]["identity"] == c.identity(inputs["owner.o"]) ==
            c.identity(inputs["cas-owner.o"]), "complete actual constructed CAS object")
    require(emission["status"] == "CAS_FINAL_SOURCE_CONSTRUCTOR_AND_TWO_ORIGINAL_BUSINESS_OBJECTS_EMITTED" and
            emission["source_interval_unchanged"] and emission["original_git_interval_unchanged"] and
            emission["standalone_core_and_entire_nonentry_function_verification"],
            "actual original HIA business emission and original Core preservation")
    require(composition["source_interval_unchanged"] and composition["actual_native_commands"] == 24 and
            len(composition["commands"]) == 24 and
            all((row["exit_code"] == 0 or
                 (row["name"] == "ordinary-unknown" and row["exit_code"] == 64)) and
                not row["timed_out"] and row["launch_error"] is None
                for row in composition["commands"]) and
            composition["original_c11_owned_calls"] == 5 and composition["ordinary_cas_transactions"] == 3,
            "complete original four-object native composition")
    require(dependencies["status"] == "EXACT_QUALIFIED_READER_LOCK_WRITER_IMAGES_ADMITTED" and
            dependencies["all_originals_unchanged"], "whole qualified native dependencies")
    business = {}
    for role, entry in (("encode", "wjr_encode"), ("digest", "wjr_digest")):
        original = next(row for row in emission["programs"] if row["role"] == role)
        for key, tail in (("object", "program.o"), ("receipt", "receipt.json"), ("core", "core.json"),
                          ("bounded_reference", "bounded-reference.o"), ("bounded_receipt", "bounded-receipt.json")):
            require(c.identity(inputs[role + "-" + tail]) == original[key]["identity"],
                    "entire original business object/receipt/Core/reference")
        business[role] = base.business_receipt(
            inputs[role + "-program.o"], json.loads(inputs[role + "-receipt.json"]),
            json.loads(inputs[role + "-core.json"]), inputs[role + "-bounded-reference.o"],
            json.loads(inputs[role + "-bounded-receipt.json"]))
        base.rename_proof(inputs[role + "-program.o"], inputs[role + "-owned.o"], "f0", entry)
    base.rename_proof(inputs["writer-owner.o"], inputs["writer-owned.o"], "_start", "wjr_writer_unused_start")
    _, writer_sections, _ = base.elf(inputs["writer-owner.o"])
    images = {"reader": inputs["reader-image.bin"], "lock": inputs["lock-image.bin"],
              "file": writer_sections[".wjf_rx"]["data"] + writer_sections[".wjf_rw"]["data"],
              "stdio": writer_sections[".wjs_rx"]["data"] + writer_sections[".wjs_rw"]["data"]}
    require(c.identity(images["reader"]) == dependencies["reader_copy"]["identity"] and
            c.identity(images["lock"]) == dependencies["lock_copy"]["identity"] and
            c.identity(inputs["writer-owner.o"]) == dependencies["writer_copy"]["identity"] and
            images["reader"][49152:] == images["lock"][8192:] == images["file"] and
            c.identity(images["file"]) == dependencies["file_identity"] and
            c.identity(images["stdio"]) == dependencies["stdio_identity"], "complete original shared image bytes")
    objects = [{"label": role, "bytes": inputs[name], "entry": entry} for role, name, entry in (
        ("cas", "owner.o", c.PUBLIC),
        ("writer", "writer-owned.o", "trnm_worker_journal_atomic_write_v1"),
        ("encode", "encode-owned.o", "wjr_encode"),
        ("digest", "digest-owned.o", "wjr_digest"))]
    proofs = {}
    for kind, name in (("shared", "owner.so"), ("normal", "owner.elf")):
        require(c.identity(inputs[name]) == composition["linked"][kind]["identity"],
                "complete actual original final native image")
        proofs[kind] = base.inspect(inputs[name], kind, objects, images)
    return objects, images, {"business": business, "original_native_images": proofs,
                             "full_original_qualified_inputs": {name: c.identity(raw) for name, raw in inputs.items()}}

def package(references, output):
    output = Path(output).absolute()
    require(output.resolve() == output and not output.exists() and
            not output.is_relative_to(c.ROOT), "fresh external static packaging output")
    output.mkdir(parents=True, mode=0o700)
    before = None
    original_inputs = {}
    commands, platform_inputs, tools = [], [], {}
    report = {"schema": "trnm.worker-journal-replace-aarch64-static.package.v1",
              "status": "RUNNING", "commands": commands, "source_before": before,
              "rust_cargo_qualified": False, "whole_worker_qualified": False,
              "original_native_inspector_changed": False, "product_instruction_changes": False}
    save(output / "inputs-original.json", references)
    def run(name, argv, *, cwd=output, stdin=b"", timeout=90, environment=None, expected=0):
        folder = output / "commands" / ("%03d-" % len(commands) + name)
        folder.mkdir(parents=True)
        row = {"name": name, "argv": list(map(str, argv)), "cwd": str(cwd),
               "timeout_seconds": timeout, "expected_returncode": expected,
               "returncode": None, "timed_out": False,
               "launch_error": None, "started_monotonic_ns": time.monotonic_ns()}
        env = {**os.environ, "PATH": "/usr/bin:/bin", "LC_ALL": "C", "PYTHONDONTWRITEBYTECODE": "1"}
        for key in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH"):
            env.pop(key, None)
        if environment:
            env.update(environment)
        row["explicit_environment"] = environment or {}
        row["stdin"] = c.write_new(folder / "stdin.raw", stdin)
        stdout, stderr = b"", b""
        commands.append(row)
        print(json.dumps({"command_started": name}), flush=True)
        try:
            process = subprocess.run(row["argv"], cwd=cwd, input=stdin, env=env,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
            row["returncode"], stdout, stderr = process.returncode, process.stdout, process.stderr
        except subprocess.TimeoutExpired as error:
            row["timed_out"] = True
            stdout, stderr = error.stdout or b"", error.stderr or b""
        except OSError as error:
            row["launch_error"] = repr(error)
        row["finished_monotonic_ns"] = time.monotonic_ns()
        row["stdout"] = c.write_new(folder / "stdout.raw", stdout)
        row["stderr"] = c.write_new(folder / "stderr.raw", stderr)
        save(folder / "command.json", row)
        print(json.dumps({"command": name, "returncode": row["returncode"]}), flush=True)
        require(row["returncode"] == expected and not row["timed_out"] and row["launch_error"] is None,
                "actual static package command: " + name)
        return stdout, stderr
    def trace_inputs(name, raw):
        rows = raw.decode("utf-8").splitlines()
        require(rows and all(Path(value).is_absolute() and Path(value).is_file() for value in rows),
                "entire actual native link input trace")
        observations = [record_platform(value, output / "link-inputs" / name / str(i))
                        for i, value in enumerate(rows)]
        platform_inputs.extend(observations)
        return observations
    try:
        before = c.source_map()
        report["source_before"] = before
        original_inputs = c.qualified_inputs(references)
        require(platform.system() == "Linux" and platform.machine() == "aarch64",
                "actual Linux AArch64 static tool execution")
        objects, images, original = admitted_native(original_inputs)
        report["original_qualification"] = original
        for name, raw in original_inputs.items():
            c.write_new(output / "inputs" / name, raw, 0o500 if name in ("owner.so", "owner.elf") else 0o600)
        for role, program in (("as", "as"), ("ld", "ld"), ("objcopy", "objcopy"),
                              ("ar", "ar"), ("readelf", "readelf"), ("nm", "nm"),
                              ("cc", "cc"), ("cxx", "g++")):
            executable = Path("/usr/bin", program).resolve(strict=True)
            tools[role] = record_platform(executable, output / "tools" / role)
            stdout, stderr = run(role + "-version", [executable, "--version"], timeout=15)
            require(stdout and not stderr, "complete actual tool version")
        plan = namespace.plan(objects)
        plan_ref = save(output / "namespace-plan.json", plan)
        renamed, rename_proofs = [], {}
        for item in objects:
            role = item["label"]
            source = output / "inputs" / ("owner.o" if role == "cas" else role + "-owned.o")
            target = output / (role + "-private.o")
            specification = plan["objects"][role]
            argv = [tools["objcopy"]["resolved"]]
            for old, new in sorted(specification["symbol_names"].items()):
                if old != new:
                    argv += ["--redefine-sym", old + "=" + new]
            for old, new in sorted(specification["section_names"].items()):
                if old != new and not old.startswith(".rela"):
                    argv += ["--rename-section", old + "=" + new]
            stdout, stderr = run(role + "-complete-private-metadata", [*argv, source, target])
            require(not stdout and not stderr, "metadata-only namespace diagnostics")
            raw, mode = c.read(target)
            rename_proofs[role] = namespace.rename_proof(item["bytes"], raw, role, plan)
            renamed.append({"label": role, "bytes": raw, "path": target})
        visibility = namespace.visibility_source(plan)
        c.write_new(output / "visibility.S", visibility)
        stdout, stderr = run("assemble-hidden-owned-metadata",
                             [tools["as"]["resolved"], "--noexecstack", "-o", output / "visibility.o", output / "visibility.S"])
        require(not stdout and not stderr, "pure visibility metadata diagnostics")
        visibility_object, _ = c.read(output / "visibility.o")
        member = output / c.MEMBER
        stdout, stderr = run("merge-complete-private-owner",
                             [tools["ld"]["resolved"], "-m", "aarch64linux", "-r", "--build-id=none",
                              "-o", member, *(item["path"] for item in renamed), output / "visibility.o"])
        require(not stdout and not stderr, "complete private owner merge diagnostics")
        merged, _ = c.read(member)
        merge_proof = namespace.merged_proof(renamed, merged, visibility_object, plan)
        archive = output / c.ARCHIVE
        stdout, stderr = run("deterministic-static-archive",
                             [tools["ar"]["resolved"], "crsD", archive, member])
        require(not stdout and not stderr, "deterministic archive diagnostics")
        names, stderr = run("complete-archive-member-list", [tools["ar"]["resolved"], "t", archive])
        require(names == (c.MEMBER + "\n").encode() and not stderr, "sole complete static archive member")
        extracted, stderr = run("complete-archive-member-extraction",
                                [tools["ar"]["resolved"], "p", archive, c.MEMBER])
        require(extracted == merged and not stderr, "entire static archive member bytes")
        second = output / "repeat.a"
        stdout, stderr = run("repeat-deterministic-static-archive",
                             [tools["ar"]["resolved"], "crsD", second, member])
        require(not stdout and not stderr and c.read(second)[0] == c.read(archive)[0],
                "independent deterministic full archive equality")
        report.update(namespace_plan=plan_ref, rename_proofs=rename_proofs,
                      merged_proof=merge_proof, archive={"path": str(archive), "identity": c.identity(c.read(archive)[0])},
                      merged_object={"path": str(member), "identity": c.identity(merged)})
        script = c.HERE / "owner_sections.ld"
        normal = output / "worker-journal-replace-static.elf"
        argv = [tools["ld"]["resolved"], "-m", "aarch64linux", "--no-relax", "-z", "defs",
                "-z", "max-page-size=4096", "-z", "separate-code", "-z", "noexecstack",
                "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
                "-Bsymbolic-functions", "-T", script, "-e", "trnm_cas_owned_wjr_normal_start",
                "--dynamic-linker=/lib/ld-linux-aarch64.so.1", "-t", member, "-lc", "-o", normal]
        stdout, stderr = run("link-static-original-ordinary-entry", argv)
        require(not stderr, "static ordinary link diagnostics")
        normal_trace = trace_inputs("normal", stdout)
        normal_bytes, _ = c.read(normal)
        normal_binding = elf_binding.inspect_normal_consumer(
            normal_bytes, merged, images, original_normal=original_inputs["owner.elf"])
        for label, flag in (("headers", "-lW"), ("symbols", "-sW"), ("relocations", "-rW"), ("dynamic", "-dW")):
            run("ordinary-" + label, [tools["readelf"]["resolved"], flag, normal], timeout=15)
        case = output / "ordinary-cases"
        case.mkdir()
        stdout, stderr = run("ordinary-empty", [normal], cwd=case, timeout=65)
        require(not stdout and not stderr, "original ordinary empty response")
        stdout, stderr = run("ordinary-unknown", [normal], cwd=case, timeout=65,
                             stdin=struct.pack("<4Q", 2, 0, 0, 0), expected=64)
        require(not stdout and not stderr, "original ordinary unknown response")
        name, typed = b"ordinary-journal", b"WJINGE01" + bytes(8)
        empty = bytes.fromhex(c.identity(b"")["sha256"])
        request = b"".join(struct.pack("<4Q", 1, len(name), len(typed), 0) + name + typed + digest
                           for digest in (empty, bytes(32), empty))
        stdout, stderr = run("ordinary-three-real-cas-transactions", [normal], cwd=case, timeout=65, stdin=request)
        require(not stderr and len(stdout) == 288, "complete original ordinary response")
        rows = [struct.unpack_from("<12Q", stdout, 96 * i) for i in range(3)]
        require([r[0] for r in rows] == [0x00314e504c524a57] * 3 and
                [r[1] for r in rows] == [0, (3 << 32) | 15, 0] and
                [r[2] for r in rows] == [0x00314c50524a5754] * 3 and
                [r[7] for r in rows] == [6, 4, 6] and
                all(stdout[96 * i + 64:96 * i + 96] == empty for i in range(3)),
                "original ordinary success/stale/success diagnostic")
        require(c.read(case / os.fsdecode(name)) == (b"", 0o600), "actual ordinary replacement bytes/mode")
        consumers = []
        for language, standard, compiler in (("c", "c11", "cc"), ("c++", "c++17", "cxx")):
            for optimization in ("-O0", "-O2"):
                label = standard.replace("+", "x") + optimization.lower()
                folder = output / "consumers" / label
                folder.mkdir(parents=True)
                reference, selected = folder / "reference.elf", folder / "selected.elf"
                prefix = [tools[compiler]["resolved"], "-save-temps=obj", "-x", language, "-std=" + standard, optimization,
                          "-Wall", "-Wextra", "-Werror", "-pedantic", "-I", c.HERE, c.HERE / "caller.c",
                          "-x", "none"]
                stdout, stderr = run(label + "-original-dso-reference-build",
                                     [*prefix, "-L", output / "inputs", "-l:owner.so", *c.LINK_OPTIONS,
                                      "-Wl,-t", "-o", reference])
                require(not stderr, "original same-source C/C++ reference diagnostics")
                reference_trace = trace_inputs(label + "-reference", stdout)
                reference_dir = folder / "reference-run"
                reference_dir.mkdir()
                stdout, stderr = run(label + "-original-dso-reference-five-calls", [reference],
                                     cwd=reference_dir, timeout=15,
                                     environment={"LD_LIBRARY_PATH": str(output / "inputs")})
                require(stdout == b"5 ordinary owned calls PASS\n" and not stderr and
                        c.read(reference_dir / "journal") == (b"", 0o600),
                        "original same-caller reference real five CAS transactions")
                stdout, stderr = run(label + "-static-archive-build",
                                     [*prefix, archive, *c.LINK_OPTIONS, "-Wl,-T," + str(script),
                                      "-Wl,-t", "-o", selected])
                require(not stderr, "actual strict static C/C++ link diagnostics")
                selected_trace = trace_inputs(label + "-selected", stdout)
                reference_bytes, _ = c.read(reference)
                selected_bytes, _ = c.read(selected)
                binding = elf_binding.inspect_c_consumer(
                    selected_bytes, merged, images, original_runtime=reference_bytes,
                    shared_dependency="owner.so")
                for part, flag in (("headers", "-lW"), ("symbols", "-sW"),
                                   ("relocations", "-rW"), ("dynamic", "-dW")):
                    run(label + "-selected-" + part, [tools["readelf"]["resolved"], flag, selected], timeout=15)
                selected_dir = folder / "selected-run"
                selected_dir.mkdir()
                stdout, stderr = run(label + "-static-five-real-calls", [selected], cwd=selected_dir, timeout=15)
                require(stdout == b"5 ordinary owned calls PASS\n" and not stderr and
                        c.read(selected_dir / "journal") == (b"", 0o600),
                        "original five real calls through private static owner")
                consumers.append({"language": language, "standard": standard, "optimization": optimization,
                                  "compiler": tools[compiler], "caller": c.identity(c.read(c.HERE / "caller.c")[0]),
                                  "reference": {"path": str(reference), "identity": c.identity(reference_bytes)},
                                  "selected": {"path": str(selected), "identity": c.identity(selected_bytes)},
                                  "reference_link_inputs": reference_trace, "selected_link_inputs": selected_trace,
                                  "binding": binding, "reference_calls": 5, "selected_calls": 5})
        for observation in [*platform_inputs, *tools.values()]:
            current = Path(observation["resolved"])
            require(c.identity(current.read_bytes()) == observation["identity"] and
                    stat.S_IMODE(current.stat().st_mode) == observation["mode"],
                    "complete actual tool/link input interval")
        for value in consumers:
            require(c.identity(c.read(value["selected"]["path"])[0]) == value["selected"]["identity"] and
                    c.identity(c.read(value["reference"]["path"])[0]) == value["reference"]["identity"],
                    "complete paired final C/C++ image interval")
        require(c.read(member)[0] == merged and c.read(normal)[0] == normal_bytes and
                c.read(archive)[0] == c.read(second)[0], "complete new native artifact interval")
        require(c.qualified_inputs(references) == original_inputs, "every qualified input unchanged")
        after = c.source_map()
        require(after == before, "complete current source bytes and modes unchanged")
        manifest = {"schema": "trnm.worker-journal-replace-aarch64-static.manifest.v1",
                    "profile": c.PROFILE, "source_kind": "actual_current_119_native_plus_9_static_sources",
                    "sources": after, "archive": c.identity(c.read(archive)[0]), "member": c.MEMBER,
                    "object": c.identity(merged), "ordinary": c.identity(normal_bytes),
                    "entry": c.PUBLIC, "abi_return": "u64", "abi_argument_count": 6,
                    "owned_global_count": 13, "logical_object_count": 4, "relocation_count": 504,
                    "normal_entry": "trnm_cas_owned_wjr_normal_start", "caller_crt_entry_preserved": True,
                    "code_or_image_bytes_changed": False, "namespace_plan": plan_ref,
                    "caller_layout_script": c.identity(c.read(script)[0]), "consumers": len(consumers),
                    "original_native_input_identity": {key: c.identity(raw) for key, raw in original_inputs.items()},
                    "runtime_contract": "each actual same-source caller against original DSO",
                    "complete_original_semantics_pending": True, "rust_cargo_qualified": False}
        manifest_ref = save(output / "manifest.json", manifest)
        report.update(status="PASS", source_after=after, source_interval_unchanged=True,
                      manifest=manifest_ref, ordinary={"path": str(normal), "identity": c.identity(normal_bytes),
                      "binding": normal_binding, "link_inputs": normal_trace},
                      consumers=consumers, tools=tools, ordinary_transactions=3,
                      original_c_cxx_calls=20, selected_c_cxx_calls=20,
                      actual_commands=len(commands), complete_original_semantics_pending=True)
    except BaseException as error:
        report.update(status="FAIL", error=repr(error), traceback=traceback.format_exc())
        try:
            report["source_after"] = c.source_map()
            report["source_interval_unchanged"] = report["source_after"] == before
        except BaseException as interval_error:
            report["source_interval_error"] = repr(interval_error)
        save(output / "result.json", report)
        raise
    result = save(output / "result.json", report)
    print(json.dumps({"status": "PASS", "result": result, "manifest": report["manifest"],
                      "archive": report["archive"], "commands": len(commands)}), flush=True)
    return report

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    references = json.loads(c.read(args.inputs.absolute())[0])
    package(references, args.output)

if __name__ == "__main__":
    main()
