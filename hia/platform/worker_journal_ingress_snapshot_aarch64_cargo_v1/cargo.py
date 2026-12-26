"""Bind the six qualified Snapshot objects to explicit ordinary Worker Cargo reads.

The unchanged static builder rechecks the actual constructor products, all five
Core and entry receipts, every member, and the complete reader layout. This
package selects the existing Snapshot-to-Worker DTO adapter; save/CAS remains
the original Rust implementation.
"""
from pathlib import Path
import argparse
import json
import stat
import struct
import traceback
from hia.platform.worker_journal_ingress_snapshot_aarch64_static_v1 import build as native
from hia.platform.worker_journal_ingress_snapshot_aarch64_v1 import contract as c

ROOT = c.ROOT
SCHEMA = "trnm.worker-ingress-snapshot-aarch64-static-binding.v1"
NAMESPACE = "trnm.worker-ingress-snapshot-aarch64-cargo.v1"
TARGET = "aarch64-unknown-linux-gnu"
PROFILE = "aarch64-direct"
TOOLCHAIN = "62649f3b05e84ef1309837de52958ca6df8fb923"
NATIVE_BUILD = {"bytes": 19682, "sha256": "7cd6ddba654e84799f9944a5a2e0e7465af3244df8aa96fbef13b1d5135a267c"}
NATIVE_BINDING = {"bytes": 7644, "sha256": "d7679ed64a4599b4987b30b4b15c1d415a8e16696324bce11fdea655af02b30a"}
NATIVE_CONTRACT = {"bytes": 12453, "sha256": "d5a18d7a5e033c2b8fceb71bf1f7cc5396cdcb95d2b1f043275da80bf8f9cefd"}
ARCHIVE = {"bytes":1104736,"sha256":"9f2df35191deadf88534ed50a51665fed21cea612569f341bffeaa5d5ba3d277"}
MEMBERS = {
    "snapshot-v3.o": {
        "bytes": 68960,
        "sha256": "7a20c8aaeddd99eee33ab4153b7adfde12c75b82f37fc16080c03b753b8a4099"
    },
    "wis3-ack.o": {
        "bytes": 347552,
        "sha256": "24fa1e5fcf9314b9058915700bf78fda654dc6f9f07817b2bcd7212f662fa019"
    },
    "wis3-capture.o": {
        "bytes": 10384,
        "sha256": "068db302c9fe420c9abdbd61185cd6060b8d19473002d957560d7c50d43194db"
    },
    "wis3-digest.o": {
        "bytes": 106752,
        "sha256": "eeab4286e19d8e87be17bb19175cda130a3c975d54afd2bdca0e33b39656be31"
    },
    "wis3-ingress.o": {
        "bytes": 547040,
        "sha256": "f95c8688025175fa882a286ff380c5a0ca6c5c4f2e275b4ff7f831fe86683236"
    },
    "wis3-plan.o": {
        "bytes": 22880,
        "sha256": "db5f845245a9ec623aba799503a843d8bb3a83a245cf9bc3abbcbc0cf0506ee4"
    }
}
SCRIPT = {"bytes":506,"sha256":"10809e3e68c90bc623e2218d00a9663f1a942a1541299996675b3efccc4d2659"}
BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary"
DESTINATION = BOUNDARY + "/native/ingress_snapshot_aarch64_v1"
FILES = ("ingress_snapshot_source.json", "ingress_snapshot_binding.rs",
         "ingress_snapshot_direct.hex", "ingress_snapshot_sections.ld")
ORIGINAL_SCRIPT = "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/owner_sections.ld"
REQUIRED_SOURCES = [
    "hia/platform/worker_journal_ingress_snapshot_aarch64_cargo_v1/cargo.py",
    "hia/platform/worker_journal_ingress_snapshot_aarch64_cargo_v1/README.md",
    "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/build.py",
    "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/elf_binding.py",
    "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/owner_sections.ld",
    "hia/platform/worker_ingress_consumer_v1/adapter.rs",
    "hia/platform/worker_ingress_consumer_v1/regression_tests.rs",
    "hia/platform/worker_ingress_consumer_v1/contract.py",
    "hia/platform/worker_journal_ingress_snapshot_v3/rust_boundary.rs",
    "hia/platform/worker_journal_ingress_snapshot_v3/utf8_error.rs",
    "hia/platform/worker_journal_ingress_snapshot_v2/serde_error.rs",
    "hia/toolchain.lock.json",
    "trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml",
    "trillionnium/crates/trnm-worker-task-state-boundary/build.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/ingress_snapshot_aarch64_build.rs",
    "trillionnium/crates/trnm-worker-agent/Cargo.toml",
    "trillionnium/crates/trnm-worker-agent/build.rs",
    "trillionnium/crates/trnm-worker-agent/src/main.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_ingress_snapshot_aarch64.rs",
    "trillionnium/crates/trnm-worker-agent/src/ingress_snapshot_consumer_v1.rs"
]
SOURCE_COUNT = 48


def fixed(ref):
    c.need(isinstance(ref, dict) and set(ref) >= {"path", "identity"},
           "Complete fixed Snapshot input reference")
    raw = c.read(ref["path"])
    c.need(c.identity(raw) == ref["identity"], "Actual whole Snapshot input identity")
    for key in ("physical_mode", "mode"):
        if key in ref:
            c.need(stat.S_IMODE(Path(ref["path"]).stat().st_mode) == ref[key],
                   "Actual Snapshot input mode")
    return raw


def sources():
    expected = {
        "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/build.py": NATIVE_BUILD,
        "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/elf_binding.py": NATIVE_BINDING,
        "hia/platform/worker_journal_ingress_snapshot_aarch64_v1/contract.py": NATIVE_CONTRACT,
    }
    c.need(Path(native.__file__).resolve() == ROOT /
           "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/build.py"
           and Path(c.__file__).resolve() == ROOT /
           "hia/platform/worker_journal_ingress_snapshot_aarch64_v1/contract.py",
           "Exact original Snapshot module locations")
    for name, wanted in expected.items():
        c.need(c.identity(c.read(ROOT / name)) == wanted,
               "Unmodified original complete Snapshot implementation")
    result = dict(native.sources())
    for name in REQUIRED_SOURCES:
        row = {"identity": c.identity(c.read(ROOT / name)),
               "mode": stat.S_IMODE((ROOT / name).stat().st_mode)}
        c.need(name not in result or result[name] == row, "Original/Cargo source union differs")
        result[name] = row
    result = dict(sorted(result.items()))
    c.need(len(result) == SOURCE_COUNT
           and not any(name.startswith(DESTINATION + "/") for name in result),
           "Complete exact noncyclic Snapshot Cargo source roster")
    c.need(c.identity(c.read(ROOT / ORIGINAL_SCRIPT)) == SCRIPT,
           "Whole previously qualified reader layout")
    return result


def binding_bytes(manifest, manifest_raw, encoded, script):
    c.need(manifest_raw == c.jb(manifest) and c.identity(script) == SCRIPT,
           "Canonical source manifest and exact complete linker script")
    values = {
        "SCHEMA": SCHEMA, "TARGET": TARGET, "PROFILE": PROFILE,
        "TOOLCHAIN_COMMIT": TOOLCHAIN,
        "MANIFEST_SHA256": c.identity(manifest_raw)["sha256"],
        "ARCHIVE_SHA256": ARCHIVE["sha256"],
        "ARCHIVE_HEX_SHA256": c.identity(encoded)["sha256"],
        "SCRIPT_SHA256": SCRIPT["sha256"],
        "SCRIPT_PATH": DESTINATION + "/" + FILES[3],
    }
    lines = ["// Generated by the actual source-bound ARM Snapshot packager; do not edit."]
    lines += ["pub const " + name + ": &str = " + json.dumps(value) + ";"
              for name, value in values.items()]
    for name, value in (("MANIFEST_BYTES", len(manifest_raw)),
                        ("ARCHIVE_BYTES", ARCHIVE["bytes"]),
                        ("ARCHIVE_HEX_BYTES", len(encoded)), ("OBJECT_COUNT", 6),
                        ("SCRIPT_BYTES", SCRIPT["bytes"])):
        lines.append("pub const " + name + ": usize = " + str(value) + ";")
    for name, values in (("EXPORTS", native.GLOBALS), ("RUNTIME_IMPORTS", native.IMPORTS)):
        lines.append("pub const " + name + ": &[&str] = &[" +
                     ", ".join(json.dumps(v) for v in values) + "];")
    lines += ["#[rustfmt::skip]", "pub const SOURCES: &[(&str, usize, u32, &str)] = &["]
    for name, row in manifest["sources"].items():
        lines.append("    (" + json.dumps(name) + ", " + str(row["identity"]["bytes"])
                     + ", " + str(row["mode"]) + ", "
                     + json.dumps(row["identity"]["sha256"]) + "),")
    return ("\n".join([*lines, "];"]) + "\n").encode()


def manifest_for(source_map, encoded, script):
    c.need(c.identity(script) == SCRIPT, "Exact source-owned Snapshot linker script")
    return {"schema": SCHEMA, "publication_namespace": NAMESPACE, "target": TARGET,
            "profile": PROFILE, "toolchain_commit": TOOLCHAIN, "sources": source_map,
            "archive": ARCHIVE, "archive_hex": c.identity(encoded),
            "members": MEMBERS, "member_order": [name for name, _ in native.MEMBERS],
            "object_count": 6, "public": list(native.PUBLIC),
            "defined_globals": list(native.GLOBALS), "runtime_imports": list(native.IMPORTS),
            "linker_script": SCRIPT, "linker_script_source": ORIGINAL_SCRIPT,
            "reader_image": c.READER, "production_roles": ["snapshot", "plan", "ack", "ingress",
                                                          "digest", "capture"],
            "existing_worker_dto_adapter": "hia/platform/worker_ingress_consumer_v1/adapter.rs",
            "save_and_cas_owner": "original-rust", "runtime_emitter": False,
            "host_business_callback": False}


def validate_outputs(directory):
    directory = Path(directory)
    source_map = sources()
    originals = {name: c.read(directory / name) for name in FILES}
    manifest_raw, binding, encoded, script = (originals[name] for name in FILES)
    c.need(encoded.endswith(b"\n") and encoded.count(b"\n") == 1
           and all(v in b"0123456789abcdef" for v in encoded[:-1]),
           "Canonical complete Snapshot archive encoding")
    archive = bytes.fromhex(encoded[:-1].decode("ascii"))
    c.need(c.identity(archive) == ARCHIVE and archive.startswith(b"!<arch>\n"),
           "Exact source-owned Snapshot archive")
    expected = manifest_for(source_map, encoded, script)
    c.need(json.loads(manifest_raw) == expected and manifest_raw == c.jb(expected)
           and binding == binding_bytes(expected, manifest_raw, encoded, script)
           and script == c.read(ROOT / ORIGINAL_SCRIPT),
           "Whole manifest, archive, script and typed source binding agree")
    c.need(sources() == source_map
           and all(c.read(directory / name) == raw for name, raw in originals.items()),
           "Complete generated output and source read interval")
    return expected


def package(output, *, owner_image, reader_image, operation_manifest):
    output = Path(output).absolute()
    c.need(not output.exists() and not output.is_symlink()
           and output.parent.resolve(strict=True) == output.parent
           and not output.is_relative_to(ROOT), "Fresh external Snapshot Cargo package")
    output.mkdir(mode=0o700)
    result = {"schema": "trnm.worker-ingress-snapshot-aarch64-cargo-package.v1",
              "status": "FAIL", "cargo_executed": False, "whole_worker_qualified": False,
              "actual_hia_constructor_execution_by_this_package": False}
    before = None
    try:
        before = sources()
        native.save(output / "source-before.json", before)
        archive_path, built = native.build(output / "native", owner_image=owner_image,
                                           reader_image=reader_image,
                                           operation_manifest=operation_manifest)
        native_raw = c.read(output / "native/build.json")
        c.need(json.loads(native_raw) == built and built["status"] == "PASS"
               and len(built["commands"]) == 15
               and all(x["returncode"] == 0 and x["timed_out"] is False
                       and x["timeout_seconds"] == 60 for x in built["commands"])
               and built["source_unchanged"] and built["final_guard_errors"] == []
               and built["sources"] == built["source_after"] == native.sources()
               and built["exact_native_object_count"] == 6,
               "Original complete fifteen-command Snapshot native package")
        dependency = json.loads(fixed(built["original_native_build"]))
        c.need(dependency["status"] == "EXACT_HIA_OWNER_AND_FIVE_ORIGINAL_OPERATIONS_LINKED"
               and dependency["actual_command_count"] == 8
               and dependency["final_guard_errors"] == []
               and len(dependency["complete_text_bindings"]) == 6
               and all(x["returncode"] == 0 and not x["timed_out"]
                       for x in dependency["commands"]),
               "All eight original native link operations and complete text bindings")
        archive = c.read(archive_path)
        c.need(c.identity(archive) == ARCHIVE and built["archive"] == ARCHIVE
               and built["members"] == MEMBERS
               and built["member_order"] == [name for name, _ in native.MEMBERS],
               "Exact previously qualified original six-object archive")
        members = {}
        for name, wanted in MEMBERS.items():
            path = output / "native/objects" / name
            raw = c.read(path)
            c.need(c.identity(raw) == wanted, "Every complete original native member")
            members[name] = {"path": str(path), "identity": wanted}
        script = c.read(output / "native/owner_sections.ld")
        c.need(script == c.read(ROOT / ORIGINAL_SCRIPT) and c.identity(script) == SCRIPT,
               "Exact complete source-owned Snapshot layout")
        encoded = (archive.hex() + "\n").encode()
        manifest = manifest_for(before, encoded, script)
        manifest_raw = c.jb(manifest)
        generated = output / "generated"
        generated.mkdir(mode=0o700)
        outputs = {}
        for name, raw in zip(FILES, (manifest_raw, binding_bytes(manifest, manifest_raw, encoded, script),
                                    encoded, script)):
            ref = native.put(generated / name, raw)
            (generated / name).chmod(0o644)
            c.need(c.read(generated / name) == raw
                   and stat.S_IMODE((generated / name).stat().st_mode) == 0o644,
                   "Complete generated Cargo file and mode readback")
            outputs[name] = {**ref, "physical_mode": 0o644}
        c.need(validate_outputs(generated) == manifest, "Independent whole generated validation")
        result.update(status="PASS", sources=before,
                      native_package={"path": str(output / "native/build.json"),
                                      "identity": c.identity(native_raw)},
                      original_native_build=built["original_native_build"],
                      archive={"path": str(archive_path), "identity": ARCHIVE}, members=members,
                      linker_script={"path": str(output / "native/owner_sections.ld"),
                                     "identity": SCRIPT},
                      generated=outputs, source_count=len(before),
                      original_native_command_count=8, original_packaging_command_count=15,
                      actual_archive_byte_identical_to_published_foundation=True,
                      reused_actual_constructor_inputs={"owner": {"path": str(owner_image),
                          "identity": c.identity(c.read(owner_image))}, "reader": {
                          "path": str(reader_image), "identity": c.identity(c.read(reader_image))},
                          "operations": {"path": str(operation_manifest),
                          "identity": c.identity(c.read(operation_manifest))}})
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        if before is not None:
            try:
                after = sources()
                result["source_after"] = after
                result["source_interval_unchanged"] = after == before
                if after != before:
                    result["status"] = "FAIL"
            except BaseException as error:
                result.update(status="FAIL", final_guard_error=repr(error))
        native.save(output / "result.json", result)
    c.need(result["status"] == "PASS", "Snapshot Cargo package failed; complete failure retained")
    return result


def runtime_libraries(raw):
    header, sections, _, _ = native.elf(raw)
    c.need(header[1] == 3 and header[2] == 183, "Actual default ARM Rust PIE reference")
    dynamic, strings = sections[".dynamic"], sections[".dynstr"]
    c.need(dynamic["size"] % 16 == 0
           and dynamic["offset"] + dynamic["size"] <= len(raw)
           and strings["offset"] + strings["size"] <= len(raw),
           "Complete default Rust runtime tables")
    table = raw[strings["offset"]:strings["offset"] + strings["size"]]
    needed = []
    for tag, value in struct.iter_unpack("<QQ", raw[dynamic["offset"]:dynamic["offset"] + dynamic["size"]]):
        c.need(tag not in (15, 29), "Default Rust reference has no runtime search path")
        if tag != 1:
            continue
        end = table.find(b"\0", value)
        c.need(0 <= value < len(table) and end >= 0, "Complete default runtime name")
        name = table[value:end].decode("ascii")
        c.need(name and "/" not in name and "\\" not in name, "Plain default runtime library")
        needed.append(name)
    c.need(needed and len(needed) == len(set(needed)) and "libc.so.6" in needed,
           "Exact distinct original Rust runtime library table")
    return needed


def inspect_rust_consumer(path, package_directory, *, default_reference):
    """The caller authenticates the immutable reference as its same-source default."""
    package_directory = Path(package_directory)
    source_map = sources()
    package_raw = c.read(package_directory / "result.json")
    packaged = json.loads(package_raw)
    c.need(packaged["schema"] == "trnm.worker-ingress-snapshot-aarch64-cargo-package.v1"
           and packaged["status"] == "PASS" and packaged["source_interval_unchanged"]
           and packaged["sources"] == packaged["source_after"] == source_map,
           "Whole current Snapshot Cargo package source authority")
    native_raw = fixed(packaged["native_package"])
    product = json.loads(native_raw)
    c.need(product["schema"] == native.SCHEMA and product["status"] == "PASS"
           and product["source_unchanged"] and product["final_guard_errors"] == []
           and product["sources"] == product["source_after"] == native.sources()
           and product["archive"] == ARCHIVE and product["members"] == MEMBERS,
           "Unchanged original complete native Snapshot package")
    archive = fixed(packaged["archive"])
    c.need(c.identity(archive) == ARCHIVE, "Complete actual Cargo production archive")
    originals = {name: fixed(ref) for name, ref in packaged["members"].items()}
    c.need({name: c.identity(raw) for name, raw in originals.items()} == MEMBERS,
           "Every actual Cargo production member")
    validate_outputs(package_directory / "generated")
    reference = fixed(default_reference)
    needed = runtime_libraries(reference)
    raw = c.read(path)
    inspection = native.inspect_consumer(path, package_directory / "native",
                                         expected_needed=tuple(needed), expected_runpaths=())
    c.need(c.read(path) == raw and fixed(default_reference) == reference
           and fixed(packaged["native_package"]) == native_raw
           and fixed(packaged["archive"]) == archive
           and all(fixed(packaged["members"][name]) == data for name, data in originals.items())
           and c.read(package_directory / "result.json") == package_raw
           and sources() == source_map, "Whole selected Rust and input read interval")
    return {**inspection, "default_reference": default_reference,
            "default_runtime_libraries": needed,
            "default_reference_provenance_requires_caller_validation": True,
            "original_native_inspector_unchanged": True,
            "save_and_cas_owner": "original-rust"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--owner-image", type=Path, required=True)
    parser.add_argument("--reader-image", type=Path, required=True)
    parser.add_argument("--operation-manifest", type=Path, required=True)
    args = parser.parse_args()
    value = package(args.output, owner_image=args.owner_image, reader_image=args.reader_image,
                    operation_manifest=args.operation_manifest)
    print(json.dumps({"status": value["status"], "result_path": str(args.output / "result.json")}))


if __name__ == "__main__":
    main()
