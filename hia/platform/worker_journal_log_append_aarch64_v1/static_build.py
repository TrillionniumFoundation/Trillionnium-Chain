"""Bind the actual two-object ARM Log archive to the shared six-object Ack owner.

Packaging preserves the qualified instructions. Ordinary Cargo selection and
the complete Worker matrix are separate qualifications.
"""
from pathlib import Path
import hashlib
import json
import os
import platform
import subprocess
import time
import traceback

from . import static_binding
from hia.platform.worker_journal_ack_append_aarch64_v1 import static_build as ack
from hia.platform.worker_journal_read_aarch64_v1 import contract as reader

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary"
NATIVE = BOUNDARY + "/native/log_append_aarch64_v1"
SCHEMA = "trnm.worker-log-append-aarch64-static-binding.v1"
PROFILE = "aarch64-direct"
TARGET = "aarch64-unknown-linux-gnu"
TOOLCHAIN_COMMIT = "62649f3b05e84ef1309837de52958ca6df8fb923"
MEMBERS = ("log-adapter", "log-encoder")
EXPECTED_OBJECTS = {
    "log-adapter": {
        "bytes": 4016,
        "sha256": "17e3ab5207b4528ccff7f38c4d415e8448f019e2f293e978e3bc2634bb01ed0c"
    },
    "log-encoder": {
        "bytes": 107024,
        "sha256": "ec49acf4babeb317c24839696da7515925ac20b5929c902528fc5f57c6fd9a9b"
    }
}
EXPECTED_ARCHIVE = {
    "bytes": 111390,
    "sha256": "3e6ab9aad0f8598191f8943e2ec53f6fe774d683953a63d01aa89f0e2df840f6"
}
NATIVE_QUALIFICATION = {
    "bytes": 169616,
    "sha256": "04e3b8fca4fcd37bec1a631ac6b1ecfd55509dacf0744d604938c329ff1213c0"
}
QUALIFIED_BINDER = {
    "bytes": 3276,
    "sha256": "4099623e77406df81579d4fbd6a6e8dfddfaea7f87fed4a2adfe8fa6ede8cabb"
}
LOG_SOURCE_PREFIX = "hia/platform/worker_journal_log_append_aarch64_v1/"
SHARED_MANIFEST = ack.NATIVE + "/ack_append_source.json"
SHARED_CARRIERS = tuple(ack.NATIVE + "/" + name for name in (
    "ack_append_source.json", "ack_append_binding.rs",
    "ack_append_direct.hex", "ack_append_sections.ld"))
SHARED_IMPORTS = ("trnm_worker_journal_append_v1",)
RUNTIME_IMPORTS = ("abort", "memcpy")
need, identity, read, fixed, ref = (ack.need, ack.identity, ack.read, ack.fixed, ack.ref)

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
    need(read(path) == (raw, mode), "complete Log packaging output readback")
    return ref(path)

def save(path, value):
    return put(path, jb(value))

def sources():
    names = set(ack.sources())
    for owner in ("worker_journal_log_append_aarch64_v1",
                  "worker_journal_log_append"):
        directory = ROOT / "hia/platform" / owner
        need(directory.is_dir() and directory.resolve(strict=True) == directory,
             "canonical complete Log source namespace")
        for path in directory.rglob("*"):
            need(not path.is_symlink(), "source namespace contains an alias")
            if path.is_file() and path.suffix != ".md":
                need("__pycache__" not in path.parts and path.suffix != ".pyc",
                     "interpreter output is not a Log source")
                names.add(path.relative_to(ROOT).as_posix())
    names.update(SHARED_CARRIERS)
    names.update((
        "hia/src/worker_agent/journal_log_record_encode.hepta",
        BOUNDARY + "/build.rs", BOUNDARY + "/Cargo.toml",
        BOUNDARY + "/src/lib.rs", BOUNDARY + "/src/log_append.rs",
        BOUNDARY + "/log_append_aarch64_build.rs",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_log_aarch64.rs",
        "trillionnium/crates/trnm-worker-agent/src/native_log_append.rs",
        "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
    ))
    need(50 <= len(names) <= 1024 and
         not any(name.startswith(NATIVE + "/") for name in names),
         "complete bounded Log source closure without its own output cycle")
    result = {}
    for name in sorted(names):
        raw, mode = read(ROOT / name)
        result[name] = {**identity(raw), "mode": mode}
    return result

def rust_binding(manifest, raw):
    def quote(value):
        need(isinstance(value, str) and value.isascii(), "ASCII Log binding field")
        return json.dumps(value)
    shared = manifest["shared_ack"]
    strings = {
        "SCHEMA": manifest["schema"], "TARGET": manifest["target"],
        "PROFILE": manifest["profile"], "TOOLCHAIN_COMMIT": manifest["toolchain_commit"],
        "MANIFEST_SHA256": identity(raw)["sha256"],
        "ARCHIVE_SHA256": manifest["archive"]["sha256"],
        "ARCHIVE_HEX_SHA256": manifest["archive_hex"]["sha256"],
        "SHARED_ACK_ARCHIVE_SHA256": shared["archive"]["sha256"],
        "SHARED_ACK_MANIFEST_SHA256": shared["manifest"]["sha256"],
        "SHARED_ACK_MANIFEST_PATH": shared["manifest_path"],
    }
    lines = ["// Generated from the complete actual ARM Log manifest; do not edit."]
    for name, value in strings.items():
        lines.extend(["#[rustfmt::skip]", f"pub const {name}: &str = {quote(value)};"])
    for name, value in (
            ("MANIFEST_BYTES", len(raw)), ("ARCHIVE_BYTES", manifest["archive"]["bytes"]),
            ("ARCHIVE_HEX_BYTES", manifest["archive_hex"]["bytes"]),
            ("OBJECT_COUNT", len(manifest["members"])),
            ("SHARED_ACK_OBJECT_COUNT", shared["object_count"]),
            ("TOTAL_OBJECT_COUNT", manifest["total_object_count"]),
            ("SHARED_ACK_ARCHIVE_BYTES", shared["archive"]["bytes"]),
            ("SHARED_ACK_MANIFEST_BYTES", shared["manifest"]["bytes"])):
        need(type(value) is int and value >= 0, "exact Log binding extent")
        lines.append(f"pub const {name}: usize = {value};")
    for name, values in (("EXPORTS", manifest["exports"]),
                         ("RUNTIME_IMPORTS", manifest["runtime_imports"]),
                         ("SHARED_IMPORTS", manifest["shared_imports"])):
        lines.extend(["#[rustfmt::skip]", f"pub const {name}: &[&str] = &["])
        lines.extend("    " + quote(value) + "," for value in values)
        lines.append("];")
    lines.extend(["#[rustfmt::skip]", "pub const SOURCES: &[(&str, usize, u32, &str)] = &["])
    for name, pin in sorted(manifest["sources"].items()):
        lines.append(f"    ({quote(name)}, {pin['bytes']}, {pin['mode']}, {quote(pin['sha256'])}),")
    lines.append("];")
    return ("\n".join(lines) + "\n").encode()

def package(output, native_qualification):
    need(platform.system() == "Linux" and platform.machine() == "aarch64"
         and os.sysconf("SC_PAGE_SIZE") == 4096, "native ARM Linux with qualified pages")
    output = Path(output)
    need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent
         and not output.exists(), "fresh independent Log packaging directory")
    output.mkdir(mode=0o700)
    commands = []
    result = {"schema": "trnm.worker-log.aarch64-static-package.v1", "status": "FAIL",
              "commands": commands, "whole_log_qualified": False,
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
             "actual deterministic Log archive command: " + name)
        return stdout
    try:
        raw = read(native_qualification)[0]
        need(identity(raw) == NATIVE_QUALIFICATION,
             "actual complete original Log native qualification")
        qualified = json.loads(raw)
        need(qualified["status"] ==
             "ACTUAL_ARM_LOG_THIN_SHARED_ACK_AND_ORIGINAL_C_CPP_MATRIX_PASSED"
             and len(qualified["commands"]) == 43
             and all(row["exit_code"] == 0 and row["timed_out"] is False
                     and row["launch_error"] is None for row in qualified["commands"])
             and qualified["complete_final_elf_count"] == 8
             and qualified["actual_borrowed_abi_refusals"] == 448
             and qualified["actual_mmap_enomem_controls"] == 8,
             "original complete native Log matrix")
        for row in qualified["commands"]:
            fixed(row["stdout"])
            fixed(row["stderr"])
        original_sources = json.loads(fixed(qualified["source_after"]))
        need(len(original_sources) == 10842 and
             original_sources == json.loads(fixed(qualified["source_before"])),
             "complete actual original qualified Log source")
        protected = {}
        prefixes = (
            LOG_SOURCE_PREFIX,
            "hia/platform/worker_journal_ack_append_aarch64_v1/",
            "hia/platform/worker_journal_read_aarch64_v1/",
            "hia/platform/worker_journal_file_aarch64_v1/",
            "hia/platform/worker_clock_aarch64_v1/",
            "hia/src/worker_agent/",
        )
        for name, pin in before.items():
            if name.startswith(prefixes) and name in original_sources:
                need(pin == original_sources[name],
                     "qualified instruction-producing source changed: " + name)
                protected[name] = pin
        original_log = {name for name in original_sources
                        if name.startswith(LOG_SOURCE_PREFIX) and not name.endswith(".md")}
        need(len(original_log) == 7 and original_log <= set(protected),
             "all seven qualified Log instruction-producing files")
        need(identity(read(HERE / "static_binding.py")[0]) == QUALIFIED_BINDER,
             "unchanged original eight-object inspector")
        roles = static_binding.private_inspector()["ROLES"]
        need(set(roles) == set(ack.MEMBERS) | set(MEMBERS),
             "six shared and exactly two additive Log roles")
        actual_objects = qualified["actual_objects"]
        need(set(actual_objects) == set(roles), "complete actual eight-object roster")
        all_objects = {}
        definitions, imports = set(), set()
        for role in roles:
            body = fixed(actual_objects[role])
            expected = EXPECTED_OBJECTS[role] if role in MEMBERS else ack.EXPECTED_OBJECTS[role]
            need(identity(body) == expected, "qualified complete object: " + role)
            parts = static_binding.original.elf.elf_parts(body)
            need(parts["header"][:3] == (1, 183, 1), "actual AArch64 relocatable")
            defined = sorted(s["name"] for s in parts["symbols"] if s["bind"] and s["index"] > 0)
            undefined = sorted(s["name"] for s in parts["symbols"] if s["name"] and not s["index"])
            need(defined == roles[role]["exports"] and undefined == roles[role]["imports"]
                 and not definitions.intersection(defined), "complete eight-role symbol closure")
            definitions.update(defined)
            imports.update(undefined)
            all_objects[role] = body
        need(imports - definitions == set(ack.static_binding.PLATFORM_IMPORTS),
             "same explicit platform imports and shared owner")
        shared_raw = read(ROOT / SHARED_MANIFEST)[0]
        shared = json.loads(shared_raw)
        need(shared["schema"] == ack.SCHEMA and shared["profile"] == PROFILE
             and shared["target"] == TARGET and shared["object_count"] == 6
             and shared["archive"] == ack.EXPECTED_ARCHIVE
             and shared["sources"] == ack.sources(),
             "fresh current same-source Ack package required")
        shared_encoded = read(ROOT / ack.NATIVE / "ack_append_direct.hex")[0]
        shared_archive = bytes.fromhex(shared_encoded.decode("ascii"))
        compact = shared_archive.hex()
        need(identity(shared_encoded) == shared["archive_hex"]
             and identity(shared_archive) == ack.EXPECTED_ARCHIVE
             and shared_encoded == (
                 "\n".join(compact[n:n + 96] for n in range(0, len(compact), 96)) + "\n").encode()
             and shared_archive == fixed(qualified["actual_shared_ack_archive"]),
             "one complete original shared Ack archive")
        image = fixed(qualified["shared_reader"])
        reader.inspect_image(image)
        need(identity(image) == shared["reader"] and len(image) == 61440,
             "one complete shared Reader/File image")
        script = read(ROOT / shared["linker_script"]["path"])[0]
        need(identity(script) == {key: shared["linker_script"][key]
                                 for key in ("bytes", "sha256")}
             and script == fixed(qualified["shared_linker_script"])
             and script == read(Path(ack.__file__).parent / "owner_sections.ld")[0],
             "unchanged single qualified shared linker layout")
        member_bytes = {name + ".o": all_objects[name] for name in MEMBERS}
        for name, body in member_bytes.items():
            put(output / name, body, actual_objects[name[:-2]]["mode"])
        archive = output / "libtrnm_worker_log_append_aarch64.a"
        command("actual-two-object-deterministic-archive",
                [tool, "crsD", archive, *member_bytes])
        need(command("complete-two-member-archive-list", [tool, "t", archive])
             == ("\n".join(member_bytes) + "\n").encode(), "exact qualified Log archive order")
        for name, body in member_bytes.items():
            need(command("archive-" + name + "-full-readback", [tool, "p", archive, name])
                 == body, "all complete qualified Log archive bytes")
        command("deterministic-archive-repeat", [tool, "crsD", output / "repeat.a", *member_bytes])
        archive_raw = read(archive)[0]
        need(identity(archive_raw) == EXPECTED_ARCHIVE
             and read(output / "repeat.a")[0] == archive_raw
             and fixed(qualified["actual_log_archive"]) == archive_raw,
             "same complete actual qualified deterministic Log archive")
        compact = archive_raw.hex()
        encoded = ("\n".join(compact[n:n + 96] for n in range(0, len(compact), 96)) + "\n").encode()
        hex_ref = put(output / "log_append_direct.hex", encoded)
        exports = sorted({value for role in MEMBERS for value in roles[role]["exports"]})
        manifest = {
            "schema": SCHEMA, "profile": PROFILE, "target": TARGET,
            "toolchain_commit": TOOLCHAIN_COMMIT, "object_count": 2,
            "archive": identity(archive_raw), "archive_hex": identity(encoded),
            "members": {name: identity(body) for name, body in member_bytes.items()},
            "member_order": list(member_bytes), "sources": before,
            "exports": exports, "runtime_imports": list(RUNTIME_IMPORTS),
            "shared_imports": list(SHARED_IMPORTS), "total_object_count": 8,
            "shared_ack": {"manifest_path": SHARED_MANIFEST, "manifest": identity(shared_raw),
                           "archive": ack.EXPECTED_ARCHIVE, "object_count": 6,
                           "reader": identity(image),
                           "linker_script": shared["linker_script"]},
            "one_shared_reader_cache": True, "additional_linker_script": False,
            "original_native_qualification": NATIVE_QUALIFICATION,
            "retained_qualified_producer_paths": sorted(protected),
            "cargo_qualified_by_packaging": False, "whole_worker_qualified": False,
        }
        manifest_ref = save(output / "log_append_source.json", manifest)
        binding_ref = put(output / "log_append_binding.rs",
                          rust_binding(manifest, read(manifest_ref["path"])[0]))
        need(sources() == before and ref(tool) == tool_before,
             "complete Log packaging source and real archiver interval")
        result.update(status="ACTUAL_QUALIFIED_LOG_ARCHIVE_PACKAGED_CARGO_QUALIFICATION_PENDING",
                      native_qualification=ref(native_qualification),
                      actual_archive=ref(archive), actual_members={name: ref(output / name)
                                                                  for name in member_bytes},
                      manifest=manifest_ref, binding=binding_ref, archive_hex=hex_ref,
                      sources=before, source_after=save(output / "source-after.json", sources()),
                      archiver=tool_before, no_instruction_generation=True,
                      qualified_instruction_producer_sources_unchanged=True,
                      retained_qualified_producer_paths=sorted(protected),
                      whole_qualified_source_map_byte_identical=False,
                      current_shared_ack_manifest=ref(ROOT / SHARED_MANIFEST),
                      complete_eight_objects_preserved=True,
                      one_shared_reader_cache=True, additional_linker_script=False)
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        save(output / "result.json", result)
