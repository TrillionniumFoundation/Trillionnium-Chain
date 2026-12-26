"""Package the actual qualified six-object ARM Ack owner for Cargo.

This step preserves every already emitted instruction. The complete original
native consumers and ordinary Worker Cargo qualification remain separate gates.
"""
from pathlib import Path
import hashlib
import json
import os
import platform
import stat
import subprocess
import time
import traceback

from . import static_binding, qualified_source_history, qualified_linker_layout
from hia.platform.worker_journal_read_aarch64_v1 import contract as reader

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary"
NATIVE = BOUNDARY + "/native/ack_append_aarch64_v1"
SCHEMA = "trnm.worker-ack-append-aarch64-static-binding.v1"
PROFILE = "aarch64-direct"
TARGET = "aarch64-unknown-linux-gnu"
TOOLCHAIN_COMMIT = "62649f3b05e84ef1309837de52958ca6df8fb923"
MEMBERS = ("ack-adapter", "append-shared", "append-policy", "ack-encoder",
           "clock-adapter", "clock-millis")
EXPECTED_OBJECTS = {
    "ack-adapter": {
        "bytes": 4040,
        "sha256": "c6f52cc4a0913a5ef5337a4df32380d403c2d2970f946b689410ba583b59e2f5"
    },
    "ack-encoder": {
        "bytes": 81768,
        "sha256": "29d121c16924e6d9a9ed1bb7108bb0008c8c47a5ba10fee5b6568ec5db71795b"
    },
    "append-policy": {
        "bytes": 201720,
        "sha256": "8f59661424dd0832f19204d18830f9807e9c87b078f4e98dc9a9eae06a52121d"
    },
    "append-shared": {
        "bytes": 70304,
        "sha256": "12c21f3fdfc5a0f85f77a5c315a3cce8eee397a0ca995c59215abd00374f93d9"
    },
    "clock-adapter": {
        "bytes": 1336,
        "sha256": "d78da712d9c820c7a36514d47f9d6e7265591ada018bfd64a789d93bfe1bd439"
    },
    "clock-millis": {
        "bytes": 9104,
        "sha256": "d6a726a890d7d1dcbc30eca1238d7f6f44e1bd3bb24347f7f1186c201a0c4866"
    }
}
EXPECTED_ARCHIVE = {"bytes": 368938,
                    "sha256": "7717be7c478820b0e0f443a353f88ad4dd263df85998d410597ea4163e3f8f43"}
NATIVE_QUALIFICATION = {"bytes": 238874,
                       "sha256": "d6e0fbd192fe6008d430c2d2ed25bd746a919ed59b8e24356483f91f677ff57c"}
LINK_OPTIONS = ("-Wl,-z,max-page-size=4096,-z,separate-code,-z,noexecstack,-z,relro,-z,now",
                "-Wl,--build-id=none")
need, identity, read, fixed, ref = (static_binding.need, static_binding.ident,
                                 static_binding.read, static_binding.fixed,
                                 static_binding.ref)

def jb(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()

def put(path, raw, mode=0o644):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(mode)
    need(read(path) == (raw, mode), "complete Ack packaging output readback")
    return ref(path)

def save(path, value):
    return put(path, jb(value))

def sources():
    names = set()
    for owner in ("worker_journal_ack_append_aarch64_v1",
                  "worker_journal_read_aarch64_v1",
                  "worker_journal_file_aarch64_v1",
                  "worker_clock_aarch64_v1"):
        directory = ROOT / "hia/platform" / owner
        need(directory.is_dir() and directory.resolve(strict=True) == directory,
             "canonical complete Ack source namespace")
        for path in directory.rglob("*"):
            need(not path.is_symlink(), "source namespace contains an alias")
            if path.is_file() and path.suffix != ".md":
                need("__pycache__" not in path.parts and path.suffix != ".pyc",
                     "interpreter output is not an Ack source")
                names.add(path.relative_to(ROOT).as_posix())
    names.update((
        "hia/platform/worker_process_aarch64_v1/elf_binding.py",
        "hia/platform/worker_journal_ack_append/contract.py",
        "hia/platform/worker_journal_ack_append/worker_journal_ack_append.h",
        "hia/platform/worker_journal_ack_append/observe.c",
        "hia/platform/worker_journal_ack_append/borrowed_consumer.c",
        "hia/platform/worker_journal_ack_append/qualify.py",
        "hia/platform/worker_journal_ack_append/borrowed_qualify.py",
        "hia/platform/worker_journal_ack_append/rust_qualify.py",
        "hia/platform/worker_journal_ack_append/rust_bridge_tests.rs",
        "hia/platform/worker_journal_append/contract.py",
        "hia/platform/worker_journal_append/fixtures.py",
        "hia/platform/worker_journal_log_append/cases.py",
        "hia/src/worker_agent/journal_ack_record_encode.hepta",
        "hia/src/worker_agent/journal_append_policy.hepta",
        "hia/src/worker_agent/journal_stream_validate.hepta",
        "hia/toolchain.lock.json",
        BOUNDARY + "/build.rs", BOUNDARY + "/Cargo.toml", BOUNDARY + "/src/lib.rs",
        BOUNDARY + "/ack_append_aarch64_build.rs", BOUNDARY + "/src/ack_append.rs",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_ack_aarch64.rs",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_ack_append.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_ack_json_error.rs",
        "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs",
        "trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
    ))
    need(50 <= len(names) <= 1024, "complete bounded Ack source closure")
    result = {}
    for name in sorted(names):
        raw, mode = read(ROOT / name)
        result[name] = {**identity(raw), "mode": mode}
    return result

def rust_binding(manifest, raw):
    def quote(value):
        need(isinstance(value, str) and value.isascii(), "ASCII Ack binding field")
        return json.dumps(value)
    strings = {
        "SCHEMA": manifest["schema"], "TARGET": manifest["target"],
        "PROFILE": manifest["profile"], "TOOLCHAIN_COMMIT": manifest["toolchain_commit"],
        "MANIFEST_SHA256": identity(raw)["sha256"],
        "ARCHIVE_SHA256": manifest["archive"]["sha256"],
        "ARCHIVE_HEX_SHA256": manifest["archive_hex"]["sha256"],
        "SCRIPT_SHA256": manifest["linker_script"]["sha256"],
        "SCRIPT_PATH": manifest["linker_script"]["path"],
    }
    lines = ["// Generated from the complete actual ARM Ack manifest; do not edit."]
    for name, value in strings.items():
        lines.extend(["#[rustfmt::skip]", f"pub const {name}: &str = {quote(value)};"])
    for name, value in (
            ("MANIFEST_BYTES", len(raw)), ("ARCHIVE_BYTES", manifest["archive"]["bytes"]),
            ("ARCHIVE_HEX_BYTES", manifest["archive_hex"]["bytes"]),
            ("SCRIPT_BYTES", manifest["linker_script"]["bytes"]),
            ("OBJECT_COUNT", len(manifest["members"]))):
        need(type(value) is int and value >= 0, "exact Ack binding extent")
        lines.append(f"pub const {name}: usize = {value};")
    for name, values in (("EXPORTS", manifest["exports"]),
                         ("RUNTIME_IMPORTS", manifest["runtime_imports"])):
        lines.extend(["#[rustfmt::skip]", f"pub const {name}: &[&str] = &["])
        lines.extend("    " + quote(value) + "," for value in values)
        lines.append("];")
    lines.extend(["#[rustfmt::skip]", "pub const SOURCES: &[(&str, usize, u32, &str)] = &["])
    for name, pin in sorted(manifest["sources"].items()):
        lines.append(f"    ({quote(name)}, {pin['bytes']}, {pin['mode']}, {quote(pin['sha256'])}),")
    lines.append("];")
    return ("\n".join(lines) + "\n").encode()

def package(output, native_qualification, *, layout_qualification, layout_distance):
    need(platform.system() == "Linux" and platform.machine() == "aarch64"
         and os.sysconf("SC_PAGE_SIZE") == 4096, "native ARM Linux with qualified pages")
    output = Path(output)
    need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent
         and not output.exists(), "fresh independent Ack packaging directory")
    output.mkdir(mode=0o700)
    commands = []
    result = {"schema": "trnm.worker-ack.aarch64-static-package.v1", "status": "FAIL",
              "commands": commands, "whole_ack_qualified": False,
              "whole_worker_qualified": False, "cargo_qualified": False}
    before = sources()
    save(output / "source-before.json", before)
    tool = Path("/usr/bin/ar").resolve(strict=True)
    tool_before = ref(tool)
    def command(name, argv, timeout=60):
        directory = output / "commands" / ("%03d-" % len(commands) + name)
        directory.mkdir(parents=True)
        row = {"name": name, "argv": list(map(str, argv)), "cwd": str(output),
               "timeout_seconds": timeout, "exit_code": None, "timed_out": False,
               "started_monotonic_ns": time.monotonic_ns()}
        commands.append(row)
        stdout = stderr = b""
        try:
            actual = subprocess.run(row["argv"], cwd=output, stdin=subprocess.DEVNULL,
                                    env={"PATH": "/usr/bin:/bin", "LC_ALL": "C",
                                         "PYTHONDONTWRITEBYTECODE": "1"},
                                    capture_output=True, timeout=timeout)
            stdout, stderr = actual.stdout, actual.stderr
            row["exit_code"] = actual.returncode
        except subprocess.TimeoutExpired as error:
            row["timed_out"] = True
            stdout, stderr = error.stdout or b"", error.stderr or b""
        finally:
            row["stdout"] = put(directory / "stdout.raw", stdout)
            row["stderr"] = put(directory / "stderr.raw", stderr)
            row["finished_monotonic_ns"] = time.monotonic_ns()
            save(directory / "command.json", row)
        need(row["exit_code"] == 0 and not row["timed_out"] and not stderr,
             "actual deterministic archive command: " + name)
        return stdout
    try:
        raw = read(native_qualification)[0]
        need(identity(raw) == NATIVE_QUALIFICATION, "actual complete original native qualification")
        qualified = json.loads(raw)
        need(qualified["status"] == "ACTUAL_ARM_ACK_STATIC_SIX_OBJECTS_AND_COMPLETE_ORIGINAL_C_CPP_MATRIX_PASSED"
             and len(qualified["commands"]) == 52
             and all(row["exit_code"] == 0 and row["timed_out"] is False
                     for row in qualified["commands"]), "original complete native matrix")
        qualified_script, layout_record = qualified_linker_layout.qualify(
            read(HERE / "owner_sections.ld")[0], raw,
            layout_qualification, layout_distance, before, ROOT)
        original_sources = json.loads(fixed(qualified["source_after"]))
        need(len(original_sources) == 10824, "complete actual qualified source")
        protected = set()
        projected_sources = {}
        for name in before:
            if name.startswith(("hia/platform/worker_journal_ack_append_aarch64_v1/",
                                "hia/platform/worker_journal_read_aarch64_v1/",
                                "hia/platform/worker_journal_file_aarch64_v1/",
                                "hia/platform/worker_clock_aarch64_v1/",
                                "hia/src/worker_agent/")):
                if name in original_sources:
                    need(before[name]["mode"] == original_sources[name]["mode"],
                         "qualified instruction-producing source mode changed: " + name)
                    if name == qualified_linker_layout.SCRIPT_NAME:
                        restored, projection = qualified_script, None
                    else:
                        restored, projection = qualified_source_history.qualified_bytes(
                            name, read(ROOT / name)[0])
                    need(identity(restored) == {
                        key: original_sources[name][key] for key in ("bytes", "sha256")},
                        "qualified instruction-producing source changed: " + name)
                    if projection is not None:
                        projected_sources[name] = projection
                    protected.add(name)
        need(len(protected) >= 38, "all actual native producer sources retained")
        need(not projected_sources or set(projected_sources) == set(qualified_source_history.PROJECTIONS),
             "the complete exact four-source publication inverse")
        objects = qualified["actual_objects"]
        need(set(objects) == set(MEMBERS) == set(EXPECTED_OBJECTS), "six actual qualified objects")
        member_bytes = {}
        for name in MEMBERS:
            body = fixed(objects[name])
            need(identity(body) == EXPECTED_OBJECTS[name], "exact qualified object: " + name)
            parts = static_binding.elf.elf_parts(body)
            need(parts["header"][:3] == (1, 183, 1), "actual complete AArch64 relocatable")
            member_bytes[name + ".o"] = body
            put(output / (name + ".o"), body, objects[name]["mode"])
        image = fixed(qualified["embedded_reader"])
        reader.inspect_image(image)
        image_ref = put(output / "qualified-reader-image.bin", image)
        archive = output / "libtrnm_worker_ack_append_aarch64.a"
        command("actual-six-object-deterministic-archive",
                [tool, "crsD", archive, *member_bytes])
        need(command("complete-six-member-archive-list", [tool, "t", archive])
             == ("\n".join(member_bytes) + "\n").encode(), "exact original archive order")
        for name, body in member_bytes.items():
            need(command("archive-" + name + "-full-readback", [tool, "p", archive, name])
                 == body, "all original archive member bytes")
        command("deterministic-archive-repeat", [tool, "crsD", output / "repeat.a", *member_bytes])
        archive_raw = read(archive)[0]
        need(identity(archive_raw) == EXPECTED_ARCHIVE
             and read(output / "repeat.a")[0] == archive_raw
             and fixed(qualified["actual_archive"]) == archive_raw,
             "same complete actual deterministic native archive")
        script = read(HERE / "owner_sections.ld")[0]
        script_ref = put(output / "ack_append_sections.ld", script)
        compact = archive_raw.hex()
        encoded = ("\n".join(compact[n:n + 96] for n in range(0, len(compact), 96)) + "\n").encode()
        put(output / "ack_append_direct.hex", encoded)
        exports = sorted({value for role in static_binding.ROLES.values() for value in role["exports"]})
        manifest = {
            "schema": SCHEMA, "profile": PROFILE, "target": TARGET,
            "toolchain_commit": TOOLCHAIN_COMMIT, "object_count": 6,
            "archive": identity(archive_raw), "archive_hex": identity(encoded),
            "members": {name: identity(body) for name, body in member_bytes.items()},
            "member_order": list(member_bytes), "sources": before,
            "exports": exports, "runtime_imports": list(static_binding.PLATFORM_IMPORTS),
            "linker_script": {"path": NATIVE + "/ack_append_sections.ld", **identity(script)},
            "reader": identity(image), "reader_rx_bytes": 57344, "reader_rw_bytes": 4096,
            "kernel_page_bytes": 4096, "one_shared_reader_cache": True,
            "original_native_qualification": NATIVE_QUALIFICATION,
            "retained_qualified_producer_paths": sorted(protected),
            "qualified_producer_source_projections": projected_sources,
            "separately_qualified_linker_layout": layout_record["manifest"],
            "source_owned_final_link_options": list(LINK_OPTIONS),
            "cargo_qualified_by_packaging": False, "whole_worker_qualified": False,
        }
        manifest_ref = save(output / "ack_append_source.json", manifest)
        binding_ref = put(output / "ack_append_binding.rs", rust_binding(manifest, read(manifest_ref["path"])[0]))
        need(sources() == before and ref(tool) == tool_before,
             "complete packaging source and real archiver interval")
        result.update(status="ACTUAL_QUALIFIED_ACK_ARCHIVE_PACKAGED_CARGO_QUALIFICATION_PENDING",
                      native_qualification=ref(native_qualification),
                      actual_archive=ref(archive), actual_members={name: ref(output / name) for name in member_bytes},
                      actual_reader=image_ref, linker_script=script_ref,
                      manifest=manifest_ref, binding=binding_ref,
                      sources=before, source_after=save(output / "source-after.json", sources()),
                      archiver=tool_before, no_instruction_generation=True,
                      producer_sources_unchanged=False,
                      separately_qualified_linker_layout=layout_record,
                      only_instruction_source_projections=projected_sources,
                      qualified_producer_source_projections=projected_sources,
                      qualified_producer_source_inverses_verified=True)
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        save(output / "result.json", result)
