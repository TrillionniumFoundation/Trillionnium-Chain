"""Run the unchanged v3 owner suites against a freshly built static archive."""
from __future__ import annotations

from pathlib import Path
import argparse
import json
import os
import sys
import time

from hia.platform.worker_journal_ingress_snapshot_static_v1 import build
from hia.platform.worker_journal_ingress_snapshot_v3 import contract, qualify as original
from hia.platform.worker_journal_ingress_snapshot import original as reference

ROOT = build.ROOT
save = build.save
RUST_NEEDED = ("libgcc_s.so.1", "libc.so.6", "ld-linux-x86-64.so.2")


class Commands(original.Commands):
    def run(self, label, argv, *, env=None, success=True, timeout=60):
        selected = dict(os.environ if env is None else env)
        selected.update(LC_ALL="C", LANG="C", LANGUAGE="C")
        return super().run(label, argv, env=selected, success=success, timeout=timeout)


def linker_input(native, path):
    """An ordinary GNU/LLD input script; it is not a compiler wrapper."""
    native, path = Path(native).resolve(), Path(path).resolve()
    archive = native / "owner.a"
    contract.require(archive.is_file()
                     and not any(char in str(archive) + str(path) for char in ('"', "\n", "\r", "\\", ",")),
                     "Ingress archive path cannot be represented in a linker input")
    raw = ('INPUT("' + str(archive) + '")\n').encode() + (native / "owner_sections.ld").read_bytes()
    path.write_bytes(raw)
    return path


def c_consumers(commands, output, script):
    """Use the unchanged v3 caller with an explicit GNU linker script option."""
    folder = output / "c-consumers"
    folder.mkdir()
    result = []
    for language, compiler, standard in (("c", "/usr/bin/cc", "c11"), ("cxx", "/usr/bin/c++", "c++17")):
        for optimization in ("O0", "O2"):
            name = language + "-" + optimization
            executable = folder / name
            commands.run(name + "-compile", [compiler, "-x", "c++" if language == "cxx" else "c",
                         "-std=" + standard, "-" + optimization, "-Wall", "-Wextra", "-Werror", "-pedantic",
                         original.HERE / "caller.c", "-x", "none", "-Wl,-T," + str(script),
                         "-Wl,-z,relro,-z,now,-z,noexecstack", "-o", executable])
            path = folder / (name + ".jsonl")
            raw = b"{}\n\xe2\x82\n"
            path.write_bytes(raw)
            path.chmod(0o600)
            (folder / (name + ".input.raw")).write_bytes(raw)
            stdout, stderr = commands.run(name + "-execute", [executable, path])
            contract.require(stdout == b"snapshot-v3 same-read UTF-8 consumer PASS\n"
                             and not stderr and not path.exists(),
                             "Ordinary static C/C++ UTF-8 consumer differed")
            result.append({"language": standard, "optimization": optimization,
                           "compiler": build.identity(compiler), "executable": build.identity(executable),
                           "caller": build.identity(original.HERE / "caller.c")})
    return result


def qualify(output, original_evidence=None):
    output = Path(output).resolve()
    contract.require(not output.is_relative_to(ROOT), "Keep static ingress observations outside source")
    output.mkdir(parents=True, exist_ok=False)
    commands = Commands(output)
    before, frozen_v2 = build.sources(), build.original.frozen_v2()
    save(output / "source-before.json", before)
    started = time.monotonic()
    result = {"schema": "trnm.ingress-snapshot-static-qualification.v1", "status": "FAIL",
              "ordinary_worker_selected": False, "ordinary_worker_runtime_accepted": False,
              "unchanged_v2_combined_deadline_closed": False, "retirement_accepted": False,
              "production_activation": False, "cross_target_qualified": False,
              "allocator_failure_equivalent": False, "cleanup_failure_equivalent": False,
              "backtrace_source_positions_equal": False, "original_error_path_timing_equal": False,
              "dynamic_multiple_rust_owners_qualified": False}
    try:
        commands.run("preflight", ["bash", "scripts/project-preflight.sh"])
        native = output / "native"
        commands.run("fresh-static-ingress-build", [sys.executable, "-B", "-m",
                     "hia.platform.worker_journal_ingress_snapshot_static_v1.build", "--output", native])
        manifest = json.loads((native / "static-owner.json").read_bytes())
        contract.require(manifest["status"] == "PASS" and manifest["source_unchanged"]
                         and manifest["sources"] == before
                         and manifest["archive"] == build.identity(native / "owner.a"),
                         "Static ingress build does not bind the actual current source")
        script = linker_input(native, output / "static-ingress-input.ld")
        if original_evidence is None:
            original_evidence = output / "original-reference"
            reference.compile_original(original_evidence / "original")
            result["original_dependency_build_reused"] = False
        else:
            original_evidence = Path(original_evidence).resolve()
            result["original_dependency_build_reused"] = True
        proof, compiler, libraries, frozen, journal = original.original_inputs(original_evidence)
        for path in (native / "owner.a", native / "owner_sections.ld", native / "static-owner.json",
                     native / "native/reader-image.elf", script,
                     *(native / "objects" / name for name, _ in build.MEMBERS)):
            frozen[str(path)] = build.identity(path)
        save(output / "frozen-inputs-before.json", frozen)
        registry = original.previous.registry_sources(original_evidence)
        save(output / "registry-before.json", registry)
        rust = original.rust_consumers(commands, output, script, compiler, libraries, journal, frozen)
        controls = original.ownership_controls(commands, output, compiler, script)
        clients = c_consumers(commands, output, script)
        inspection = {"rust": build.inspect_consumer(output / "consumer-tests", native,
                                                     expected_needed=RUST_NEEDED)}
        for language in ("c", "cxx"):
            for optimization in ("O0", "O2"):
                name = language + "-" + optimization
                inspection[name] = build.inspect_consumer(output / "c-consumers" / name, native)
        save(output / "final-elf-inspection.json", inspection)
        registry_after = original.previous.registry_sources(original_evidence)
        save(output / "registry-after.json", registry_after)
        contract.require(registry == registry_after, "Original locked registry bytes changed")
        after_inputs = {name: build.identity(name) for name in frozen}
        save(output / "runtime-inputs-after.json", after_inputs)
        contract.require(after_inputs == frozen and build.original.frozen_v2() == frozen_v2,
                         "Static qualification changed a bound original/native input")
        result.update(status="PASS", **rust, archive=build.identity(native / "owner.a"),
                      native_build=build.identity(native / "build.json"),
                      original_evidence=str(original_evidence),
                      full_original_lock_sha256=proof["full_lock_sha256"],
                      original_locked_features=proof["features"],
                      public_entries=list(build.PUBLIC), defined_globals=list(build.GLOBALS),
                      ownership_compile_refusals=controls, c_consumers=clients,
                      final_elf_inspection=inspection,
                      actual_native_archive_rebuilt=True, original_v3_test_bodies_unchanged=True,
                      duplicate_module_and_crate_owners_refused=True,
                      no_compiler_wrapper=True, native_ingress_shared_library_loaded=False,
                      real_utf8_error_uses_actual_retained_bytes=True,
                      error_factory_validates_utf8_again=True, runtime_original_path_reread=False,
                      runtime_original_journal_redecode=False)
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = build.sources()
        save(output / "source-after.json", after)
        result["source_unchanged"] = before == after
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
        result["commands"] = commands.records
        result["seconds"] = time.monotonic() - started
        save(output / "qualification.json", result)
    contract.require(result["status"] == "PASS" and result["source_unchanged"],
                     "Static ingress qualification failed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--original-evidence", type=Path)
    args = parser.parse_args()
    receipt = qualify(args.output, args.original_evidence)
    print(json.dumps({key: receipt[key] for key in ("schema", "status", "actual_original_utf8_pairs",
                      "actual_original_serde_pairs", "original_success_pairs", "source_unchanged", "seconds")},
                     sort_keys=True))
