"""Export and execute the actual task-lock owner for ordinary static consumers.

HIA remains the object producer; GNU ar only packages those exact objects.
The final executable must use the checked section script to preserve the
retained cache address. This finite gate does not qualify a complete Worker.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import struct
import subprocess
import time

from hia.platform.worker_task_lock.build import ROOT, HERE, build, identity, save, sources as native_sources
from hia.platform.worker_profiles_current_v1 import common
from hia.platform.worker_task_lock.contract import COMPILER_SHA256, PUBLIC, require
from hia.platform.worker_journal_write.contract import elf

SCHEMA = "trnm.worker-task-lock-static-binding.v1"
MEMBERS = ("adapter.o", "path-private.o")
BOUNDARY = common.CURRENT_REL


def sources():
    return common.source_union(native_sources())


def rust_binding(manifest, raw):
    """Keep the original Cargo graph by generating typed build-time constants."""
    import hashlib

    def quoted(value):
        require(isinstance(value, str) and value.isascii(), "Non-ASCII build binding constant")
        return json.dumps(value)

    lines = ["// Generated from the actually qualified static owner; do not edit.",
             "// No JSON parser or new Cargo dependency is needed by the build."]
    strings = {
        "PUBLICATION_NAMESPACE": manifest["publication_namespace"],
        "SCHEMA": manifest["schema"], "TARGET": manifest["target"],
        "TOOLCHAIN_REVISION": manifest["toolchain_revision"],
        "COMPILER_SHA256": manifest["compiler_sha256"],
        "MANIFEST_SHA256": hashlib.sha256(raw).hexdigest(),
        "ARCHIVE_SHA256": manifest["archive"]["sha256"],
        "SCRIPT_PATH": manifest["linker_script"]["path"],
        "SCRIPT_SHA256": manifest["linker_script"]["sha256"],
    }
    for name, value in strings.items():
        lines.extend(["#[rustfmt::skip]", f"pub const {name}: &str = {quoted(value)};"])
    for name, value in (("ARCHIVE_BYTES", manifest["archive"]["bytes"]),
                        ("SCRIPT_BYTES", manifest["linker_script"]["bytes"])):
        require(type(value) is int and value >= 0, "Invalid build binding extent")
        lines.append(f"pub const {name}: usize = {value};")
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


def command(argv, directory, *, cwd=None, timeout=60):
    """Retain failed commands and their exact streams as well as successes."""
    directory.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    try:
        result = subprocess.run(list(map(str, argv)), cwd=cwd or ROOT,
                                capture_output=True, timeout=timeout)
        stdout, stderr = result.stdout, result.stderr
        code, timed_out = result.returncode, False
    except subprocess.TimeoutExpired as error:
        stdout, stderr = error.stdout or b"", error.stderr or b""
        code, timed_out = None, True
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    save(directory / "command.json", {
        "argv": list(map(str, argv)), "cwd": str(cwd or ROOT),
        "exit_code": code, "timed_out": timed_out, "timeout_seconds": timeout,
        "wall_seconds": time.monotonic() - started,
        "stdout": identity(directory / "stdout.raw"),
        "stderr": identity(directory / "stderr.raw"),
    })
    require(code == 0 and not timed_out and not stderr,
            "Task-lock static command failed: " + repr(argv) + "\n" +
            stderr.decode(errors="replace"))
    return stdout


def inspect_static_consumer(path, native):
    """Check the final ELF, including its actual load segment permissions."""
    raw = Path(path).read_bytes()
    header, sections, symbols, _ = elf(raw)
    require(header[1] in (2, 3) and header[9] == 56,
            "Static task owner consumer must be an ELF executable or PIE")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * 56)
                for i in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    require(loads and all((row[1] & 3) != 3 for row in loads),
            "Final task-lock consumer has a writable executable segment")
    require([row[1] for row in programs if row[0] == 0x6474e551] == [6],
            "Final task-lock consumer needs one non-executable stack")
    require(any(row[0] == 0x6474e552 for row in programs),
            "Final task-lock consumer needs GNU RELRO")
    rx, rw = sections[".wtl_lock_rx"], sections[".wtl_lock_rw"]
    original = (Path(native) / "lock/owner.elf").read_bytes()
    require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"])
            == (16384, 4096, 6, 3)
            and rw["address"] == rx["address"] + 16384
            and rx["data"] + rw["data"] == original,
            "Final task-lock consumer changed lock instructions or cache position")
    for section, flags in ((rx, 5), (rw, 6)):
        owners = [row for row in loads if row[3] <= section["address"]
                  and section["address"] + section["bytes"] <= row[3] + row[6]]
        require(len(owners) == 1 and owners[0][1] == flags,
                "Final task-lock image segment protection differs")
    _, path_sections, path_symbols, _ = elf((Path(native) / "path-private.o").read_bytes())
    body = path_sections[".text"]["data"]
    expected = [row for row in path_symbols(".symtab") if row["name"] == "wtl_path_hia"]
    actual = [row for row in symbols(".symtab") if row["name"] == "wtl_path_hia"]
    require(len(expected) == len(actual) == 1, "Final genuine HIA path symbol missing")
    text = sections[".text"]
    offset = actual[0]["value"] - text["address"] - expected[0]["value"]
    require(offset >= 0 and text["data"][offset:offset + len(body)] == body,
            "Final genuine HIA path instruction bytes differ")
    for name in PUBLIC:
        found = [row for row in symbols(".symtab") if row["name"] == name and row["section"]]
        require(len(found) == 1, "Final task-lock public symbol missing: " + name)
    return {"artifact": identity(path), "elf_type": header[1],
            "lock_rx_bytes": rx["bytes"], "lock_rw_bytes": rw["bytes"],
            "exact_lock_image": True, "exact_hia_path_instructions": True,
            "rwx": False, "stack_executable": False, "relro": True,
            "single_embedded_statx_cache": True}


def package(output):
    output = Path(output).resolve()
    require(not output.is_relative_to(ROOT), "Current output must stay outside source")
    output.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(output / "source-before.json", before)
    native_path, proof = build(output / "native")
    native = native_path.parent
    ar = Path("/usr/bin/ar").resolve(strict=True)
    archive = output / "libtrnm_worker_task_lock_hia.a"
    ar_identity = identity(ar)
    command([ar, "crsD", archive, *MEMBERS], output / "archive-build", cwd=native)
    require(command([ar, "t", archive], output / "archive-list") ==
            ("\n".join(MEMBERS) + "\n").encode(), "Static archive members differ")
    for name in MEMBERS:
        require(command([ar, "p", archive, name], output / (name + "-readback")) ==
                (native / name).read_bytes(), "Static archive changed native object: " + name)
    repeated = output / "repeat.a"
    command([ar, "crsD", repeated, *MEMBERS], output / "archive-repeat", cwd=native)
    require(repeated.read_bytes() == archive.read_bytes(), "Static archive is not deterministic")
    require(identity(ar) == ar_identity, "Static archive tool changed")
    definitions, imports = set(), set()
    for name in MEMBERS:
        header, _, symbols, _ = elf((native / name).read_bytes())
        require(header[1] == 1, "Static archive member is not a relocatable ELF")
        for symbol in symbols(".symtab"):
            if not symbol["name"]:
                continue
            if symbol["section"] == 0:
                imports.add(symbol["name"])
            elif symbol["info"] >> 4 == 1:
                definitions.add(symbol["name"])
    require(not imports - definitions, "Static task owner has external runtime imports")
    require(definitions == {*PUBLIC, "wtl_path_hia"}, "Static task owner global symbols differ")
    script = output / "task_lock_sections.ld"
    shutil.copyfile(HERE / "owner_sections.ld", script)
    records = []
    for compiler, standard in (("cc", "c11"), ("c++", "c++17")):
        compiler_path = Path("/usr/bin", compiler).resolve(strict=True)
        compiler_identity = identity(compiler_path)
        for optimization in ("-O0", "-O2"):
            name = standard.replace("+", "p") + optimization
            binary = output / (name + "-static")
            argv = [compiler_path, "-std=" + standard, optimization,
                    "-Wall", "-Wextra", "-Werror", "-pedantic", "-DTRNM_STATIC_TASK_LOCK",
                    HERE / "qualification/reuse_client.c", archive,
                    "-Wl,-T," + str(script), "-Wl,-z,noexecstack,-z,relro,-z,now", "-o", binary]
            require(not command(argv, output / (name + "-compile")),
                    "Static client compiler produced unexpected stdout")
            inspection = inspect_static_consumer(binary, native)
            directory = output / (name + "-fs")
            directory.mkdir()
            observed = json.loads(command([binary, directory], output / (name + "-execute")))
            require(observed == {
                "status": "PASS", "live_contention": True, "independent_tasks": True,
                "retained_dup_explicit_unlock": True, "owned_fd_closed": True,
                "stable_inode": True, "retained_bytes": True, "repeated_owners": 32,
                "abi_refusal_unchanged": True,
            }, "Static owner consumer observation is incomplete")
            require(identity(binary) == inspection["artifact"], "Static consumer changed during execution")
            records.append({"compiler": {"path": str(compiler_path), **compiler_identity},
                            "standard": standard, "optimization": optimization,
                            "inspection": inspection, "observation": observed})
        require(identity(compiler_path) == compiler_identity, "Static consumer compiler changed")
    after = sources()
    save(output / "source-after.json", after)
    require(before == after, "Static owner current source changed during qualification")
    common.native_domain(before, proof["source_inputs"], native_sources())
    legacy_archive = common.unchanged_archive("task_lock", archive)
    pin = json.loads((ROOT / "hia/toolchain.lock.json").read_bytes())
    manifest = {
        "schema": SCHEMA, "publication_namespace": common.NAMESPACE,
        "retained_history": legacy_archive, "target": "x86_64-unknown-linux-gnu",
        "toolchain_revision": pin["revision"], "compiler_sha256": COMPILER_SHA256,
        "archive": identity(archive), "members": {name: identity(native / name) for name in MEMBERS},
        "sources": before,
        "linker_script": {"path": BOUNDARY + "/task_lock_sections.ld", **identity(script)},
        "exports": list(PUBLIC), "runtime_imports": [],
        "platform_isa_boundary": True, "genuine_hia_path": True,
        "whole_worker_native": False, "production_activation": False,
    }
    save(output / "task_lock_source.json", manifest)
    (output / "task_lock_binding.rs").write_bytes(
        rust_binding(manifest, (output / "task_lock_source.json").read_bytes()))
    encoded = archive.read_bytes().hex()
    (output / "task_lock_selfhost.hex").write_text(
        "\n".join(encoded[i:i + 96] for i in range(0, len(encoded), 96)) + "\n")
    result = {"schema": "trnm.worker-task-lock-static-consumers.v1", "status": "PASS",
              "binding": identity(output / "task_lock_source.json"), "archive": identity(archive),
              "native_owner": proof["artifact"], "consumers": records,
              "source_unchanged": True, "whole_worker_native": False,
              "production_activation": False, "original_rust_comparison": False}
    save(output / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.output), sort_keys=True))
