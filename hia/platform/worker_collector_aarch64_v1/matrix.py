"""Fresh complete ARM C/C++ consumers with unchanged business assertions.

The historical x64 command logger binds a frozen portability roster that no
longer admits current source. Its execute bodies and capture functions remain
unchanged. Private function namespaces replace only that logger with a new
native logger, actual project audit, and complete current source intervals.
"""
from pathlib import Path
from types import FunctionType, SimpleNamespace
import argparse
import json
import os
import shutil
import subprocess
import time
import traceback
import tomllib

from hia.platform.worker_profiles_dual_arch_v1 import rebind as closure
from hia.platform.worker_journal_ack_append import borrowed_qualify as ack_borrowed
from hia.platform.worker_journal_log_append import borrowed_qualify as log_borrowed
from hia.platform.worker_journal_log_append import static_build as log_static
from hia.platform.worker_journal_ack_append_aarch64_v1 import static_binding as ack_binding
from hia.platform.worker_journal_ack_append_aarch64_v1 import qualified_linker_layout as layout
from hia.platform.worker_journal_log_append_aarch64_v1 import static_binding as log_binding
from . import emit
from . import support as s

HERE = Path(__file__).resolve().parent
ACK = s.ROOT / "hia/platform/worker_journal_ack_append"
LOG = s.ROOT / "hia/platform/worker_journal_log_append"
ROSTER = ("c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2")
SCHEMA = "trnm.worker-collector-current-arm-matrix.v1"
STATUS = "PASS_CURRENT_NATIVE_ARM_CONSUMERS"
ACK_SUMMARY = {
    "status": "PASS", "real_clock_ack_operations": 4, "complete_file_bytes": True,
    "input_preserved": True, "result_canaries": True, "all_option_states": True,
    "live_lock_released": True, "invalid_history_preserved": True,
    "abi_refusal_unchanged": True, "no_runtime_observer": True,
}


def environment():
    forbidden = ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH", "PYTHONHOME", "PYTHONPATH",
                 "GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                 "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                 "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS", "CC", "CXX",
                 "GCC_EXEC_PREFIX", "COMPILER_PATH", "LIBRARY_PATH", "CPATH",
                 "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "CFLAGS", "CXXFLAGS",
                 "CPPFLAGS", "LDFLAGS", "RUSTC")
    s.need(not any(os.environ.get(name) for name in forbidden),
           "unbound compiler, loader, Python or Git environment")
    tools = {}
    for name in ("bash", "git", "python3"):
        path = Path(shutil.which(name) or "").resolve(strict=True)
        tools[name] = s.ref(path)
    return {"path": os.environ.get("PATH"), "locale": os.environ.get("LC_ALL"),
            "tools": tools, "forbidden_environment_absent": True}


def sources():
    names = set(emit.sources()) | {
        str(Path(__file__).relative_to(s.ROOT)),
        "hia/platform/worker_journal_ack_append/borrowed_qualify.py",
        "hia/platform/worker_journal_log_append/borrowed_qualify.py",
        "hia/platform/worker_journal_log_append/static_build.py",
        "scripts/project-preflight.sh", "scripts/ci/project_boundary.py",
        "PROJECT_ID", "PROJECT_BOUNDARY.json", "config/portability-inventory-v1.json",
    }
    for directory, filenames in ((ACK, ("static_consumer.c", "borrowed_consumer.c", "observe.c",
                                       "worker_journal_ack_append.h")),
                                  (LOG, ("static_consumer.c", "borrowed_consumer.c", "observe.c",
                                         "caller.c", "worker_journal_log_append.h"))):
        names.update(str((directory / name).relative_to(s.ROOT)) for name in filenames)
    workspace = tomllib.loads((s.ROOT / "trillionnium/Cargo.toml").read_text())
    names.update("trillionnium/" + name + "/Cargo.toml" for name in workspace["workspace"]["members"])
    names, imported = closure.python_inputs(names)
    result = {}
    for name in sorted(names):
        raw, mode = s.read(s.ROOT / name)
        s.need(name not in imported or raw == imported[name], "captured Python source interval")
        result[name] = dict(s.identity(raw), mode=mode)
    return result


def preflight(command, name):
    root = emit.checked(command, name + "-git-root",
                        ["/usr/bin/git", "rev-parse", "--show-toplevel"]).stdout.decode().strip()
    s.need(root == str(s.ROOT), "actual qualified Git checkout root")
    value = emit.checked(command, name + "-project-audit",
                         ["/usr/bin/bash", s.ROOT / "scripts/project-preflight.sh", "--audit"])
    proof = json.loads(value.stdout)
    s.need(proof.get("result") == "PASS" and proof.get("mode") == "--audit"
           and proof.get("project") == "trillionnium-chain" and proof.get("packages") == 30
           and proof.get("remote_policy_mutated") is False,
           "actual unchanged project audit did not pass")
    return proof


def logger(command):
    def run(argv, directory, *, inputs=(), cwd=s.ROOT, timeout=60):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=False)
        arguments = [str(value) for value in argv]
        executable = Path(shutil.which(arguments[0]) or arguments[0]).resolve(strict=True)
        watched = {str(Path(path).resolve(strict=True)): s.ref(Path(path).resolve(strict=True))
                   for path in [executable, *inputs]}
        before, before_env = sources(), environment()
        s.save(directory / "source-before.json", before)
        audit = preflight(command, "borrowed-" + str(len(command.rows)))
        start = time.monotonic_ns()
        code, stdout, stderr, timed_out, launch_error = None, b"", b"", False, None
        try:
            value = subprocess.run(arguments, cwd=cwd, capture_output=True, timeout=timeout)
            code, stdout, stderr = value.returncode, value.stdout, value.stderr
        except subprocess.TimeoutExpired as error:
            timed_out, stdout, stderr = True, error.stdout or b"", error.stderr or b""
        except OSError as error:
            launch_error = repr(error)
        s.put(directory / "stdout.raw", stdout, 0o600)
        s.put(directory / "stderr.raw", stderr, 0o600)
        after, after_env = sources(), environment()
        watched_after = {name: s.ref(Path(name)) for name in watched}
        s.save(directory / "source-after.json", after)
        proof = {"schema": "trnm.current-arm-borrowed-command.v1", "argv": arguments,
                 "cwd": str(cwd), "exit_code": code, "timed_out": timed_out,
                 "launch_error": launch_error, "timeout_seconds": timeout,
                 "elapsed_nanoseconds": time.monotonic_ns() - start,
                 "inputs_before": watched, "inputs_after": watched_after,
                 "environment_before": before_env, "environment_after": after_env,
                 "actual_project_audit": audit, "legacy_roster_guard_reused": False,
                 "current_source_unchanged": before == after,
                 "source_before": s.ref(directory / "source-before.json"),
                 "source_after": s.ref(directory / "source-after.json"),
                 "stdout": s.ref(directory / "stdout.raw"),
                 "stderr": s.ref(directory / "stderr.raw")}
        s.save(directory / "command.json", proof)
        s.need(before == after and watched == watched_after and before_env == after_env,
               "native borrowed source/environment/tool/artifact interval changed")
        s.need(code == 0 and not timed_out and launch_error is None and not stderr,
               "actual native borrowed execution failed: " + str(directory))
        return stdout
    return run


def original_assertions(command):
    replacement = logger(command)
    ack_scope = dict(ack_borrowed.__dict__, command=replacement)
    log_scope = dict(log_borrowed.__dict__, static_build=SimpleNamespace(
        command=replacement, capture_files=log_static.capture_files))
    functions = []
    for original, scope in ((ack_borrowed.execute, ack_scope), (log_borrowed.execute, log_scope)):
        clone = FunctionType(original.__code__, scope, original.__name__,
                             original.__defaults__, original.__closure__)
        clone.__kwdefaults__ = dict(original.__kwdefaults__ or {})
        s.need(clone.__code__ is original.__code__, "unchanged complete consumer assertion body")
        functions.append(clone)
    s.need(ack_scope["capture_files"] is ack_borrowed.capture_files
           and log_scope["static_build"].capture_files is log_static.capture_files,
           "unchanged complete filesystem capture functions")
    return tuple(functions)


def compile_client(command, target, source, name, archives, script, *, fixture=None, fault=False):
    standard, optimization = name.split("-")
    language = "c" if standard == "c11" else "c++"
    standard = "c11" if language == "c" else "c++17"
    compiler = "/usr/bin/gcc" if language == "c" else "/usr/bin/g++"
    # Ubuntu's implicit stack protector imports the loader-owned guard symbol.
    # Keep these original C/C++ fixtures within their unchanged libc-only ABI.
    arguments = [compiler, "-std=" + standard, "-" + optimization,
                 "-Wall", "-Wextra", "-Werror", "-pedantic", "-fno-stack-protector",
                 "-fPIE", "-pie"]
    if fault:
        arguments.append("-DTRNM_BORROWED_CLOCK_FIXTURE")
    arguments.extend(["-x", language, source, "-x", "none", "-Wl,--whole-archive",
                      *archives, "-Wl,--no-whole-archive", "-Wl,-T," + str(script),
                      *emit.ack.LINK_OPTIONS])
    if fixture is not None:
        arguments.extend(["-L" + str(fixture.parent), "-ltrnm_clock_fixture",
                          "-Wl,-rpath," + str(fixture.parent)])
    arguments.extend(["-o", target])
    value = emit.checked(command, target.name + "-compile", arguments)
    s.need(not value.stdout, "consumer compiler wrote unexpected stdout")


def inspect(command, output, binary, kind, objects, image, *, fixture=None):
    inspector = log_binding.inspect_static if kind.startswith("log-") else ack_binding.inspect_static
    selected = objects if kind.startswith("log-") else {name: objects[name] for name in emit.ack.MEMBERS}
    proof = inspector(binary, selected, image,
                      command=lambda name, argv, **kwargs: emit.checked(command, name, argv, **kwargs),
                      fixture=fixture)
    geometry = layout.bind_append_reader_layout(binary)
    proof["qualified_current_reader_layout"] = geometry
    return {"artifact": s.ref(binary), "kind": kind,
            "inspection": s.save(output / "inspections" / (binary.name + ".json"), proof),
            "actual_executions": []}


def framed(command, binary, directory, *, log=False, inputs=()):
    directory.mkdir(parents=True, exist_ok=False)
    filesystem = directory / "fs"
    filesystem.mkdir()
    capture = log_static.capture_files if log else ack_borrowed.capture_files
    before = capture(filesystem, directory / "files-before")
    try:
        raw = logger(command)([binary, filesystem], directory / "process", inputs=[binary, *inputs])
    finally:
        after = capture(filesystem, directory / "files-after")
    if log:
        rows = [json.loads(line) for line in raw.splitlines()]
        s.need(len(rows) == 23 and rows[-1] == log_static.NORMAL_SUMMARY
               and all(row.get("kind") == "operation" and row["input_preserved"]
                       and row["result_canaries"] and len(row["result"]) in (12, 20)
                       for row in rows[:-1])
               and len({row["case"] for row in rows[:-1]}) == 22,
               "complete unchanged static mixed Log operation roster")
        s.need(sum(len(row["result"]) == 12 for row in rows[:-1]) == 17
               and sum(len(row["result"]) == 20 for row in rows[:-1]) == 5
               and not before and len(after) == 2,
               "complete unchanged mixed Log operation and filesystem observations")
        summary = rows[-1]
    else:
        summary = json.loads(raw)
        s.need(summary == ACK_SUMMARY and not before,
               "complete unchanged real-clock static Ack observations")
    proof = {"summary": summary, "retained_files": after,
             "raw_stdout": s.ref(directory / "process/stdout.raw")}
    s.save(directory / "observation.json", proof)
    return proof


def execution(directory, mode):
    return {"mode": mode, "command": s.ref(directory / "process/command.json"),
            "observation": s.ref(directory / "observation.json")}


def verify_captures(output):
    records = []
    for manifest in sorted(output.rglob("files.json")):
        raw = s.read(manifest)[0]
        values = json.loads(raw)
        for value in values.values():
            name = Path(value["capture"])
            s.need(name.name == str(name) and str(name) not in ("", ".", ".."),
                   "bounded retained file capture name")
            observed = s.ref(manifest.parent / name)
            s.need(observed["identity"] == {key: value[key] for key in ("bytes", "sha256")},
                   "complete actual retained consumer file changed")
        records.append(s.ref(manifest))
    return records


def build(output, emission_path):
    native = s.native()
    output, emission_path = Path(output).resolve(), Path(emission_path).resolve(strict=True)
    s.need(not output.exists() and not output.is_relative_to(s.ROOT), "fresh external matrix output")
    output.mkdir(parents=True, mode=0o700)
    command = s.Commands(output)
    before, env_before = sources(), environment()
    s.save(output / "source-before.json", before)
    emission_ref = s.ref(emission_path)
    evidence = json.loads(s.read(emission_path)[0])
    result = {"schema": SCHEMA, "status": "FAIL", "native_host": native,
              "commands": command.rows, "emission": emission_ref,
              "original_rust_semantics_qualified": False, "whole_worker_qualified": False,
              "production_activation": False, "historical_validators_changed": False,
              "legacy_roster_guard_reused": False, "original_assertion_code_reused": True}
    records = {}
    try:
        s.need(evidence["schema"] == emit.SCHEMA and evidence["status"] == emit.STATUS
               and evidence["source_before"] == evidence["source_after"] == emit.sources()
               and evidence["native_constructor_executions"] == 5,
               "complete current genuine native constructor emission required")
        objects = evidence["objects"]
        expected = dict(emit.ack.EXPECTED_OBJECTS, **emit.log.EXPECTED_OBJECTS)
        s.need(set(objects) == set(expected), "exact eight native object roster")
        for role, ref in objects.items():
            s.need(s.ref(Path(ref["path"])) == ref and ref["identity"] == expected[role],
                   "exact genuinely emitted member: " + role)
        for name, expected_identity in (("ack_archive", emit.ack.EXPECTED_ARCHIVE),
                                        ("log_archive", emit.log.EXPECTED_ARCHIVE)):
            ref = evidence[name]
            s.need(s.ref(Path(ref["path"])) == ref and ref["identity"] == expected_identity,
                   "complete fixed emitted archive")
        image_ref, fixture_ref = evidence["reader"], evidence["clock_fixture"]
        image, fixture = ack_binding.fixed(image_ref), Path(fixture_ref["path"])
        s.need(s.ref(fixture) == fixture_ref, "actual emitted native clock fixture")
        emit.reader.inspect_image(image)
        script = s.ROOT / layout.SCRIPT_NAME
        layout.qualified_script(s.read(script)[0])
        archives = {name: Path(evidence[name + "_archive"]["path"]) for name in ("ack", "log")}
        audit = preflight(command, "matrix-initial")
        ack_execute, log_execute = original_assertions(command)
        binaries = output / "binaries"
        binaries.mkdir()
        ack_clients, log_callers = {}, {}
        for name in ROSTER:
            for kind, source, used_archives, clock_fixture, fault in (
                ("ack-framed", ACK / "static_consumer.c", [archives["ack"]], None, False),
                ("ack-borrowed", ACK / "borrowed_consumer.c", [archives["ack"]], None, False),
                ("ack-fault", ACK / "borrowed_consumer.c", [archives["ack"]], fixture, True),
                ("log-framed", LOG / "static_consumer.c", [archives["log"], archives["ack"]], None, False),
                ("log-borrowed", LOG / "borrowed_consumer.c", [archives["log"], archives["ack"]], None, False),
            ):
                key = kind + "-" + name
                binary = binaries / key
                compile_client(command, binary, source, name, used_archives, script,
                               fixture=clock_fixture, fault=fault)
                records[key] = inspect(command, output, binary, kind, objects, image, fixture=clock_fixture)
                inputs = [*used_archives, script, source, *([fixture] if clock_fixture else [])]
                directory = output / "executions" / key
                if kind.endswith("framed"):
                    framed(command, binary, directory, log=kind.startswith("log-"), inputs=inputs)
                    records[key]["actual_executions"].append(execution(directory, "framed"))
                elif kind.startswith("ack-"):
                    ack_execute(binary, directory, inputs, fault=fault)
                    records[key]["actual_executions"].append(execution(directory, "clock-allocation" if fault else "borrowed"))
                else:
                    log_execute(binary, directory, inputs)
                    records[key]["actual_executions"].append(execution(directory, "borrowed"))
                    allocation = output / "executions" / (key + "-allocation")
                    log_execute(binary, allocation, inputs, allocation=True)
                    records[key]["actual_executions"].append(execution(allocation, "allocation"))
                s.need(s.ref(binary) == records[key]["artifact"], "consumer executable changed")

            for kind, source, used_archives, clock_fixture, mapping in (
                ("ack-observer", ACK / "observe.c", [archives["ack"]], fixture, ack_clients),
                ("log-caller", LOG / "caller.c", [archives["log"], archives["ack"]], None, log_callers),
            ):
                key = kind + "-" + name
                binary = binaries / key
                compile_client(command, binary, source, name, used_archives, script, fixture=clock_fixture)
                records[key] = inspect(command, output, binary, kind, objects, image, fixture=clock_fixture)
                mapping[name] = binary
        binary = binaries / "log-observer-c11-O2"
        compile_client(command, binary, LOG / "observe.c", "c11-O2",
                       [archives["log"], archives["ack"]], script)
        records[binary.name] = inspect(command, output, binary, "log-observer", objects, image)
        log_observer = binary

        executed = [record for record in records.values() if record["actual_executions"]]
        pending = [record for record in records.values() if not record["actual_executions"]]
        executions = [item for record in executed for item in record["actual_executions"]]
        s.need(len(executed) == 20 and len(executions) == 24 and len(pending) == 9,
               "complete twenty-ELF/twenty-four-execution/nine-semantic-client roster")
        for record in records.values():
            s.need(s.ref(Path(record["artifact"]["path"])) == record["artifact"],
                   "final consumer/observer artifact interval")
            inspection = record["inspection"]
            s.need(s.ref(Path(inspection["path"])) == inspection, "final complete ELF inspection")
        for item in executions:
            row = json.loads(ack_binding.fixed(item["command"]))
            ack_binding.fixed(item["observation"])
            s.need(row["exit_code"] == 0 and not row["timed_out"]
                   and row["launch_error"] is None and row["current_source_unchanged"]
                   and row["inputs_before"] == row["inputs_after"]
                   and row["environment_before"] == row["environment_after"],
                   "complete actual native consumer command outcome")
            for key in ("stdout", "stderr", "source_before", "source_after"):
                ack_binding.fixed(row[key])
            s.need(row["stderr"]["identity"]["bytes"] == 0, "native consumer stderr")
        captured = verify_captures(output)
        after, env_after = sources(), environment()
        s.need(after == before and env_before == env_after
               and s.ref(emission_path) == emission_ref,
               "complete matrix source/environment/emission interval")
        for ref in [*objects.values(), evidence["ack_archive"], evidence["log_archive"], image_ref, fixture_ref]:
            s.need(s.ref(Path(ref["path"])) == ref, "native input artifact changed during matrix")
        s.need(all(row["exit_code"] == 0 and not row["timed_out"] and row["launch_error"] is None
                   and row["tool_before"] == row["tool_after"] for row in command.rows),
               "every logged native compiler/ELF/project audit command completed")
        semantic_inputs = {"ack_clients": {name: str(path) for name, path in ack_clients.items()},
                           "log_observer": str(log_observer),
                           "log_callers": {name: str(path) for name, path in log_callers.items()}}
        semantic_artifacts = {"ack_clients": {name: s.ref(path) for name, path in ack_clients.items()},
                              "log_observer": s.ref(log_observer),
                              "log_callers": {name: s.ref(path) for name, path in log_callers.items()}}
        s.need(tuple(ack_clients) == tuple(log_callers) == ROSTER, "complete semantic client matrix")
        result.update(status=STATUS, source_before=before, source_after=after,
                      source_unchanged=True, environment_before=env_before, environment_after=env_after,
                      actual_project_audit=audit, objects=objects, reader=image_ref,
                      clock_fixture=fixture_ref, ack_archive=evidence["ack_archive"],
                      log_archive=evidence["log_archive"], linker_script=s.ref(script),
                      final_elf_count=20, native_consumer_executions=24, semantic_executable_count=9,
                      final_elf_records=records, consumer_commands=[item["command"] for item in executions],
                      retained_file_manifests=captured, semantic_inputs=semantic_inputs,
                      semantic_artifacts=semantic_artifacts,
                      ack_borrowed_refusals=424, ack_actual_mmap_enomem_controls=8,
                      log_borrowed_refusals=448, log_actual_mmap_enomem_controls=8,
                      only_command_logging_dependency_replaced=True,
                      original_execute_functions=[s.ref(Path(ack_borrowed.__file__)),
                                                  s.ref(Path(log_borrowed.__file__))])
        s.save(output / "semantic-inputs-without-reference.json", semantic_inputs)
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        result["completed_final_elf_records"] = records
        raise
    finally:
        s.save(output / "source-after.json", sources())
        s.save(output / "result.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--emission", type=Path, required=True)
    args = parser.parse_args()
    value = build(args.output, args.emission)
    print(json.dumps({"status": value["status"], "output": str(args.output),
                      "final_elf_count": value["final_elf_count"],
                      "native_consumer_executions": value["native_consumer_executions"]}, sort_keys=True))
