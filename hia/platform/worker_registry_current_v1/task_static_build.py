"""Produce a source-bound AArch64 TaskExecutionLock static archive.

The platform and path objects are the already qualified actual HIA outputs.
GNU ld -r, objcopy and ar only compose, localize and package their existing
instructions; complete object and final-executable bindings prove this.
"""
from pathlib import Path
import hashlib
import json
import os
import stat
import subprocess
import time
import traceback

from hia.platform.worker_task_lock_aarch64_v1 import contract
from hia.platform.worker_task_lock_aarch64_v1 import elf_binding
from hia.platform.worker_task_lock_aarch64_v1 import static_binding
from . import task_binding as wide_path_binding

HERE = Path(__file__).resolve().parents[1] / "worker_task_lock_aarch64_v1"
ROOT = HERE.parents[2]
SCHEMA = "trnm.worker-task-lock-aarch64-static-binding.v2"
TARGET = "aarch64-unknown-linux-gnu"
PROFILE = "aarch64-direct"
TOOLCHAIN_REVISION = "62649f3b05e84ef1309837de52958ca6df8fb923"
DIRECT_ENTRY_SHA256 = "944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8"
PATH_BYTES = 33856
PATH_SHA256 = "591c5b039a3968f7b79d72d33cdfb1aeccdbabb5487a23b4a599f15cad47d346"
BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary"
NATIVE = BOUNDARY + "/native/task_lock_aarch64_v1"
MEMBER = "task-lock.o"
LINK_OPTIONS = ("-Wl,-z,max-page-size=4096,-z,separate-code,-z,noexecstack,-z,relro,-z,now",
                "-Wl,--build-id=none")
require = contract.require


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    path = Path(path)
    before = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1, "regular unaliased static build input required")
    raw = path.read_bytes()
    after = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "static build input changed during acquisition")
    return raw


def put(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o644)
    require(read(path) == raw, "static output readback differs")
    return digest(raw)


def save(path, value):
    return put(path, (json.dumps(value, sort_keys=True, indent=2) + "\n").encode())


def sources():
    """Bind all platform code plus the actual ordinary Cargo selection boundary."""
    names = set()
    for prefix in ("worker_task_lock_aarch64_v1", "worker_journal_lock_aarch64_v1",
                   "worker_journal_file_aarch64_v1"):
        directory = ROOT / "hia/platform" / prefix
        require(directory.is_dir() and not directory.is_symlink(), "closed source directory")
        for path in directory.rglob("*"):
            require(not path.is_symlink(), "source closure may not contain symlinks")
            if path.is_file() and path.suffix != ".md":
                require("__pycache__" not in path.parts and path.suffix != ".pyc",
                        "generated interpreter bytes are not source inputs")
                names.add(path.relative_to(ROOT).as_posix())
    names.update((
        "hia/platform/worker_process_aarch64_v1/elf_binding.py",
        "hia/platform/worker_task_lock/qualification/reuse_client.c",
        "hia/platform/worker_task_lock/worker_task_lock.h",
        "hia/src/worker_agent/task_lock_path.hepta",
        "hia/toolchain.lock.json",
        BOUNDARY + "/build.rs", BOUNDARY + "/Cargo.toml",
        BOUNDARY + "/task_lock_aarch64_build.rs", BOUNDARY + "/src/task_lock.rs",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_task_lock_aarch64.rs",
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
    ))
    names.update(wide_path_binding.source_names())
    require(32 <= len(names) <= 512, "complete bounded static source closure required")
    return {name: digest(read(ROOT / name)) for name in sorted(names)}


def rust_binding(manifest, raw):
    def quoted(value):
        require(isinstance(value, str) and value.isascii(), "ASCII binding constant")
        return json.dumps(value)
    lines = ["// Generated from the actual AArch64 static owner; do not edit.",
             "// The typed table is checked against the complete raw manifest."]
    strings = {
        "SCHEMA": manifest["schema"], "TARGET": manifest["target"],
        "PROFILE": manifest["profile"], "TOOLCHAIN_REVISION": manifest["toolchain_revision"],
        "PATH_ENTRY_PROFILE": manifest["path_entry_profile"],
        "DIRECT_ENTRY_SHA256": manifest["direct_entry_sha256"],
        "MANIFEST_SHA256": hashlib.sha256(raw).hexdigest(),
        "ARCHIVE_SHA256": manifest["archive"]["sha256"],
        "SCRIPT_PATH": manifest["linker_script"]["path"],
        "SCRIPT_SHA256": manifest["linker_script"]["sha256"],
    }
    for name, value in strings.items():
        lines.extend(["#[rustfmt::skip]", f"pub const {name}: &str = {quoted(value)};"])
    for name, value in (("ARCHIVE_BYTES", manifest["archive"]["bytes"]),
                        ("SCRIPT_BYTES", manifest["linker_script"]["bytes"]),
                        ("KERNEL_PAGE_BYTES", manifest["kernel_page_bytes"])):
        require(type(value) is int and value >= 0, "binding extent")
        lines.append(f"pub const {name}: usize = {value};")
    require(manifest["path_foreign_buffer_capacity_bytes"] is None,
            "actual slice entries must not declare a fixed business capacity")
    lines.append("pub const PATH_HAS_FIXED_BUSINESS_CAPACITY: bool = false;")
    lines.append("pub const PATH_LENGTH_REPRESENTATION_MAX: usize = 9223372036854775807;")
    for name, values in (("EXPORTS", manifest["exports"]),
                         ("RUNTIME_IMPORTS", manifest["runtime_imports"])):
        lines.extend(["#[rustfmt::skip]", f"pub const {name}: &[&str] = &["])
        lines.extend("    " + quoted(value) + "," for value in values)
        lines.append("];")
    lines.extend(["#[rustfmt::skip]", "pub const SOURCES: &[(&str, usize, &str)] = &["])
    for name, value in sorted(manifest["sources"].items()):
        lines.append(f"    ({quoted(name)}, {value['bytes']}, {quoted(value['sha256'])}),")
    lines.append("];")
    return ("\n".join(lines) + "\n").encode()


def package(output, platform_object, path_object, journal_image, *, path_receipt,
            path_core, bounded_path_object, bounded_path_receipt):
    """Execute all four original static consumers and retain every actual command."""
    require(os.uname().sysname == "Linux" and os.uname().machine == "aarch64"
            and os.sysconf("SC_PAGE_SIZE") == contract.KERNEL_PAGE_BYTES == 4096,
            "native Linux AArch64 with 4096-byte pages required")
    output = Path(output).resolve()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    before = sources()
    save(output / "source-before.json", before)
    commands = []
    result = {"schema": "trnm.worker-task-lock-aarch64-static-consumers.v1",
              "status": "FAIL", "commands": commands, "whole_worker_qualified": False,
              "production_activation": False, "research_targets": []}
    tools = {name: Path("/usr/bin", "g++" if name == "c++" else name).resolve(strict=True)
             for name in ("ld", "objcopy", "ar", "cc", "c++")}
    tool_inputs = {name: digest(read(path)) for name, path in tools.items()}
    def command(name, argv, *, cwd=output, timeout=90):
        directory = output / "commands" / ("%03d-" % len(commands) + name)
        directory.mkdir(parents=True, exist_ok=False)
        started = time.monotonic_ns()
        try:
            actual = subprocess.run([str(v) for v in argv], cwd=cwd,
                                    env={"PATH": "/usr/bin:/bin", "LC_ALL": "C",
                                         "PYTHONDONTWRITEBYTECODE": "1"},
                                    capture_output=True, timeout=timeout)
            stdout, stderr, code, timed_out = actual.stdout, actual.stderr, actual.returncode, False
        except subprocess.TimeoutExpired as error:
            stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
        row = {"name": name, "argv": [str(v) for v in argv], "cwd": str(cwd),
               "exit_code": code, "timed_out": timed_out, "timeout_seconds": timeout,
               "started_monotonic_ns": started, "finished_monotonic_ns": time.monotonic_ns(),
               "stdout": {"path": str(directory / "stdout.raw"),
                          **put(directory / "stdout.raw", stdout)},
               "stderr": {"path": str(directory / "stderr.raw"),
                          **put(directory / "stderr.raw", stderr)}}
        commands.append(row)
        save(directory / "command.json", row)
        require(code == 0 and not timed_out and not stderr,
                "static command failed: " + name + "\n" + stderr.decode(errors="replace"))
        return stdout
    try:
        platform_raw, original_path_raw, image = map(read, (platform_object, path_object, journal_image))
        path_evidence = wide_path_binding.verify(
            original_path_raw, read(path_receipt), read(path_core),
            read(bounded_path_object), read(bounded_path_receipt))
        result["path_entry_evidence"] = path_evidence
        contract.image_holes(platform_raw)
        contract.lock_image(image)
        require(digest(original_path_raw) == {"bytes": PATH_BYTES, "sha256": PATH_SHA256},
                "qualified actual HIA path object identity differs")
        platform = output / "adapter.o"
        original_path = output / "path-original.o"
        private_path = output / "path-private.o"
        put(platform, platform_raw)
        put(original_path, original_path_raw)
        command("private-path-rename", [tools["objcopy"], "--redefine-sym", "f0=wtl_path_hia",
                "--redefine-sym", "abort=wtl_abort", "--redefine-sym", "memcpy=wtl_memcpy",
                original_path, private_path])
        renamed_path_raw = read(private_path)
        result["path_adaptation"] = elf_binding.path_symbol_adaptation(original_path_raw, renamed_path_raw)
        merged = output / "merged-global.o"
        command("ordinary-relocatable-composition", [tools["ld"], "-m", "aarch64linux", "-r",
                "--build-id=none", platform, private_path, "-o", merged])
        merged_raw = read(merged)
        result["merged_object"] = static_binding.inspect_merged_object(
            merged_raw, platform_raw, original_path_raw, renamed_path_raw, image, localized=False)
        member = output / MEMBER
        localize = [tools["objcopy"]]
        for name in static_binding.PRIVATE:
            localize.extend(("--localize-symbol", name))
        command("localize-private-helpers", [*localize, merged, member])
        member_raw = read(member)
        result["localization"] = static_binding.inspect_localization(merged_raw, member_raw)
        result["local_object"] = static_binding.inspect_merged_object(
            member_raw, platform_raw, original_path_raw, renamed_path_raw, image, localized=True)
        archive = output / "libtrnm_worker_task_lock_aarch64.a"
        command("archive", [tools["ar"], "crsD", archive, MEMBER])
        require(command("archive-list", [tools["ar"], "t", archive]) == (MEMBER + "\n").encode(),
                "static archive member roster")
        require(command("archive-readback", [tools["ar"], "p", archive, MEMBER]) == member_raw,
                "static archive member bytes")
        repeated = output / "repeat.a"
        command("archive-repeat", [tools["ar"], "crsD", repeated, MEMBER])
        archive_raw = read(archive)
        require(read(repeated) == archive_raw, "static archive is not deterministic")
        script = output / "task_lock_sections.ld"
        script_raw = read(HERE / "owner_sections.ld")
        put(script, script_raw)
        original_client = ROOT / "hia/platform/worker_task_lock/qualification/reuse_client.c"
        observations = []
        expected = {"status": "PASS", "live_contention": True, "independent_tasks": True,
                    "retained_dup_explicit_unlock": True, "owned_fd_closed": True,
                    "stable_inode": True, "retained_bytes": True, "repeated_owners": 32,
                    "abi_refusal_unchanged": True}
        for compiler, standard in (("cc", "c11"), ("c++", "c++17")):
            for optimization in ("-O0", "-O2"):
                name = standard.replace("+", "p") + optimization
                binary = output / (name + "-static")
                argv = [tools[compiler], "-std=" + standard, optimization, "-Wall", "-Wextra",
                        "-Werror", "-pedantic", "-DTRNM_STATIC_TASK_LOCK", original_client,
                        archive, "-Wl,-T," + str(script), *LINK_OPTIONS, "-o", binary]
                require(not command(name + "-compile", argv), "static compiler stdout")
                inspection = static_binding.inspect_static_consumer(
                    binary, platform_raw, original_path_raw, renamed_path_raw, image)
                directory = output / (name + "-fs")
                directory.mkdir()
                observed = json.loads(command(name + "-execute", [binary, directory]))
                require(observed == expected, "original complete static consumer observations differ")
                require(digest(read(binary)) == inspection["artifact"],
                        "static executable changed during observation")
                observations.append({"standard": standard, "optimization": optimization,
                                     "inspection": inspection, "observation": observed})
        after = sources()
        save(output / "source-after.json", after)
        require(after == before, "static source closure changed during qualification")
        require({name: digest(read(path)) for name, path in tools.items()} == tool_inputs,
                "static packaging or consumer compiler changed")
        manifest = {
            "schema": SCHEMA, "profile": PROFILE, "target": TARGET,
            "toolchain_revision": TOOLCHAIN_REVISION, "direct_entry_sha256": DIRECT_ENTRY_SHA256,
            "kernel_page_bytes": contract.KERNEL_PAGE_BYTES,
            "archive": digest(archive_raw), "members": {MEMBER: digest(member_raw)},
            "sources": before, "linker_script": {"path": NATIVE + "/task_lock_sections.ld",
                                               **digest(script_raw)},
            "exports": list(contract.PUBLIC), "private_helpers": list(static_binding.PRIVATE),
            "runtime_imports": [], "qualified_platform_object": digest(platform_raw),
            "qualified_path_object": digest(original_path_raw), "qualified_journal_image": digest(image),
            "genuine_hia_path": True, "platform_isa_boundary": True,
            "path_foreign_buffer_capacity_bytes": None,
            "path_entry_profile": wide_path_binding.entry.PROFILE,
            "path_entry_contract": wide_path_binding.entry.entry_contract(),
            "qualified_path_evidence": path_evidence,
            "whole_worker_native": False, "production_activation": False,
            "source_owned_final_link_options": list(LINK_OPTIONS),
        }
        save(output / "task_lock_source.json", manifest)
        manifest_raw = read(output / "task_lock_source.json")
        put(output / "task_lock_binding.rs", rust_binding(manifest, manifest_raw))
        encoded = archive_raw.hex()
        put(output / "task_lock_direct.hex",
            ("\n".join(encoded[i:i + 96] for i in range(0, len(encoded), 96)) + "\n").encode())
        result.update(status="PASS", archive=digest(archive_raw),
                      binding=digest(manifest_raw), sources=before,
                      tools={name: {"path": str(tools[name]), **identity}
                             for name, identity in tool_inputs.items()},
                      consumers=observations, source_unchanged=True,
                      original_static_client_unchanged=True,
                      no_machine_instructions_generated_by_packaging=True)
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        save(output / "result.json", result)
