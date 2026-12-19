"""Package the private, ingress-read, replacement, flush, task-lock, Ack-v2, Log-v2, Ack lookup-v2 owners and persisted-Ack HIA kernels for an explicit Worker candidate.

The original private manifest and its admission implementation remain frozen.
Reference and effective source identities are separate domains: the seven
overwritten Worker paths retain their real original identities here. The
generated binding is covered by the final candidate's actual Git/source
qualification, without a circular claim that the binding hashes itself.
"""
from __future__ import annotations

from pathlib import Path
import argparse
import json
import traceback

from hia.platform.worker_private_consumer_v3_qualification import contract as c
from hia.platform.worker_private_submission_static_v6 import package as frozen_package
from hia.platform.worker_ingress_consumer_v6 import transform as retained_transform
from . import native, transform

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-log-lookup-persisted-values-package.v9"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
TOOLCHAIN_COMMIT = "f33d8da316de8fdf27b504371f1a5310997ff548"
ROLES = ("private", "ingress", "replace", "flush", "task_lock", "ack", "log", "ack_lookup", "persisted")
MAX_BYTES = 64 * 1024 * 1024
require, identity, read, save = c.require, c.identity, c.read_source, c.save


def _identity(value):
    require(isinstance(value, dict) and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and 0 <= value["bytes"] <= MAX_BYTES
            and isinstance(value["sha256"], str) and len(value["sha256"]) == 64
            and all(char in "0123456789abcdef" for char in value["sha256"]),
            "Invalid composed source or artifact identity")
    return value


def _name(name):
    require(isinstance(name, str) and name and not name.startswith("/")
            and not any(char in name for char in "\\\n\r\0")
            and all(part not in ("", ".", "..") for part in name.split("/")),
            "Invalid composed relative source path")
    return name


def source_domains(frozen):
    """Capture original inputs without replacing their known expected hashes."""
    original = {}
    native_inputs, transformation = native.sources(), transform.sources(ROOT)
    for domain in (frozen["sources"], native_inputs, transformation):
        for name, expected in sorted(domain.items()):
            _name(name)
            _identity(expected)
            require(name not in original or original[name] == expected,
                    "Inconsistent overlapping source domain: " + name)
            require(identity(read(ROOT, name)) == expected,
                    "Actual composed producer source differs: " + name)
            original[name] = expected
    effective_raw = transform.preview(ROOT)
    require(len(effective_raw) == transform.SOURCE_COUNT and len(original) >= 435,
            "Incomplete composed source domains")
    effective = {_name(name): _identity(identity(raw))
                 for name, raw in sorted(effective_raw.items())}
    overwritten = set(original) & set(effective)
    require(overwritten == set(transform.ORIGINALS),
            "Unexpected reference/effective source overlap")
    restored = transform.inverse(effective_raw)
    require(set(restored) == overwritten
            and all(identity(raw) == original[name] for name, raw in restored.items())
            and all(original[name] == frozen["sources"][name]
                    for name in transform.private.ORIGINALS)
            and identity(restored[retained_transform.ADAPTER]) == retained_transform.ADAPTER_IDENTITY,
            "Composed inverse did not recover all seven genuine original identities")
    require(not set(transform.ARTIFACT_NAMES) & (set(original) | set(effective)),
            "Generated artifacts cannot enter their own source identity domain")
    return dict(sorted(original.items())), effective, native_inputs


def _component(output, composition, role):
    """Read only the declared freshly built component at its exact location."""
    directory = output / "native" / role
    part = composition["components"][role]
    require(part["directory"] == str(directory)
            and composition[role + "_directory"] == str(directory),
            "Composed component directory differs: " + role)
    raw = {}
    for key, name in (("archive", "owner.a"), ("linker_script", "owner_sections.ld"),
                      ("manifest", "static-owner.json")):
        require(part[key]["path"] == str(directory / name),
                "Composed component artifact path differs: " + role + "/" + name)
        expected = _identity({field: part[key][field] for field in ("bytes", "sha256")})
        raw[key] = read(directory, name)
        require(identity(raw[key]) == expected,
                "Composed component artifact differs: " + role + "/" + name)
    manifest = c.original.unique_json(raw["manifest"])
    require(manifest["status"] == "PASS" and manifest["target"] == "x86_64-unknown-linux-gnu"
            and manifest["backend"] == "selfhost" and manifest["self_hosted"]
            and manifest["compiler_sha256"] == COMPILER_SHA256 and not manifest["fallback_used"]
            and manifest["defined_globals"] == part["defined_globals"]
            and manifest["public"] == part["public"]
            and manifest["runtime_imports"] == part["runtime_imports"]
            and manifest["archive"] == identity(raw["archive"])
            and {key: manifest["linker_script"][key] for key in ("bytes", "sha256")}
            == identity(raw["linker_script"]),
            "Composed component manifest differs: " + role)
    require(raw["archive"].startswith(b"!<arch>\n"), "Native archive header differs: " + role)
    members, order = manifest["members"], manifest["member_order"]
    require(isinstance(members, dict) and members and isinstance(order, list)
            and len(order) == len(set(order)) == len(members) and set(order) == set(members),
            "Composed component member roster differs: " + role)
    for name, expected in members.items():
        require(isinstance(name, str) and name.endswith(".o") and name != ".o"
                and name.isascii() and all(char.isalnum() or char in "_.-" for char in name),
                "Invalid composed archive member name: " + role)
        _identity(expected)
        require(identity(read(directory / "objects", name)) == expected
                and identity(read(directory / "recovered", name)) == expected,
                "Actual composed archive member differs: " + role + "/" + name)
    return raw, manifest


def _encode(raw):
    encoded = raw.hex()
    return ("\n".join(encoded[offset:offset + 128]
                     for offset in range(0, len(encoded), 128)) + "\n").encode("ascii")


def binding(manifest, raw_manifest):
    """Generate data consumed by the independently source-bound build module."""
    quote = lambda value: json.dumps(value, ensure_ascii=False)
    rows = [
        "// Generated by worker_ingress_consumer_v9.package.",
        "// This file is bound by final candidate Git/source qualification, not a self-hash.",
        "pub const COMPILER_SHA256: &str = " + quote(manifest["compiler_sha256"]) + ";",
        "pub const TOOLCHAIN_COMMIT: &str = " + quote(manifest["toolchain_commit"]) + ";",
        "pub const MANIFEST_BYTES: usize = " + str(len(raw_manifest)) + ";",
        "pub const MANIFEST_SHA256: &str = " + quote(identity(raw_manifest)["sha256"]) + ";",
        "pub const NATIVE_OBJECT_COUNT: usize = " + str(manifest["native"]["native_object_count"]) + ";",
    ]
    for constant, field in (("SOURCES", "sources"), ("CANDIDATE_SOURCES", "candidate_sources")):
        rows.append("pub const " + constant + ": &[(&str, usize, &str)] = &[")
        rows.extend("    (" + quote(name) + ", " + str(value["bytes"]) + ", "
                    + quote(value["sha256"]) + "),"
                    for name, value in sorted(manifest[field].items()))
        rows.append("];")
    rows.append("pub const ARCHIVES: &[(&str, &str, usize, &str, usize, &str)] = &[")
    for role in ROLES:
        archive = manifest["archives"][role]
        rows.append("    (" + quote(role) + ", " + quote(archive["path"]) + ", "
                    + str(archive["hex"]["bytes"]) + ", " + quote(archive["hex"]["sha256"]) + ", "
                    + str(archive["decoded"]["bytes"]) + ", " + quote(archive["decoded"]["sha256"]) + "),")
    rows.append("];")
    rows.append("pub const SCRIPTS: &[(&str, &str, usize, &str)] = &[")
    for role in ROLES:
        script = manifest["scripts"][role]
        rows.append("    (" + quote(role) + ", " + quote(script["path"]) + ", "
                    + str(script["bytes"]) + ", " + quote(script["sha256"]) + "),")
    rows.append("];")
    for constant in ("NATIVE_MEMBERS", "COMPONENT_GLOBALS"):
        rows.append("pub const " + constant + ": &[(&str, &[&str])] = &[")
        for role in ROLES:
            names = (sorted(manifest["native_members"][role]) if constant == "NATIVE_MEMBERS"
                     else manifest["native"]["components"][role]["defined_globals"])
            rows.append("    (" + quote(role) + ", &[")
            rows.extend("        " + quote(name) + "," for name in names)
            rows.append("    ]),")
        rows.append("];")
    rows.append("pub const NATIVE_GLOBALS: &[&str] = &[")
    rows.extend("    " + quote(name) + "," for name in manifest["native"]["defined_globals"])
    return ("\n".join(rows + ["];", ""])).encode("utf-8")


def package(output):
    output = Path(output).resolve()
    require(not output.is_relative_to(ROOT), "Keep composed package output outside the source")
    output.mkdir(parents=True, exist_ok=False)
    result = {"schema": SCHEMA, "status": "FAIL", "source_unchanged": False,
              "ordinary_worker_selected": False, "ordinary_worker_runtime_accepted": False,
              "original_private_binding_replaced": False, "production_activation": False}
    before = effective = native_inputs = admission = frozen = manifest = None
    try:
        # Invoke the unchanged admission at its real original source path.
        admission = c.reference_admission(ROOT)
        frozen = c.manifest(ROOT)
        require(frozen["compiler_sha256"] == COMPILER_SHA256
                and frozen["toolchain_commit"] == TOOLCHAIN_COMMIT,
                "Frozen private compiler/toolchain binding differs")
        before, effective, native_inputs = source_domains(frozen)
        save(output / "source-before.json", {"sources": before, "candidate_sources": effective,
                                             "native_source_inputs": native_inputs})
        composed = native.build(output / "native")
        require(composed["schema"] == native.SCHEMA and composed["status"] == "PASS"
                and composed["source_unchanged"] and composed["source_inputs"] == native_inputs
                and composed["private_native_object_count"] == 19
                and composed["ingress_native_object_count"] == 6
                and composed["flush_native_object_count"] == 1
                and composed["task_lock_native_object_count"] == 2
                and composed["ack_native_object_count"] == 6
                and composed["log_native_object_count"] == 2
                and composed["persisted_native_object_count"] == 2
                and composed["ack_lookup_native_object_count"] == len(native.LOOKUP_MEMBERS)
                and set(composed["components"]) == set(ROLES),
                "Fresh composed native construction was not accepted")
        composition_raw = read(output / "native", "composition.json")
        require(c.original.unique_json(composition_raw) == composed,
                "Composed construction receipt differs from the returned native result")
        artifacts, archives, scripts, parts = {}, {}, {}, {}
        for role in ROLES:
            raw, component = _component(output, composed, role)
            parts[role] = component
            encoded = _encode(raw["archive"])
            artifacts[role + ".hex"] = encoded
            artifacts[role + ".ld"] = raw["linker_script"]
            archives[role] = {"path": role + ".hex", "hex": identity(encoded),
                              "decoded": identity(raw["archive"]),
                              "encoding": "lowercase-hex-64-byte-lines-lf"}
            scripts[role] = {"path": role + ".ld", **identity(raw["linker_script"])}
        complete_globals = set()
        for role in ROLES:
            actual = parts[role]["defined_globals"]
            require(isinstance(actual, list) and actual and actual == sorted(set(actual))
                    and all(name and name.isascii()
                            and all(char.isalnum() or char == "_" for char in name)
                            for name in actual)
                    and not complete_globals.intersection(actual),
                    "Composed native global roster is incomplete or colliding: " + role)
            complete_globals.update(actual)
        member_rosters = {role: dict(sorted(parts[role]["members"].items())) for role in ROLES}
        object_counts = {role: len(member_rosters[role]) for role in ROLES}
        require(object_counts["private"] == 19 and object_counts["ingress"] == 6
                and object_counts["replace"] > 0 and object_counts["flush"] == 1
                and object_counts["task_lock"] == 2 and object_counts["ack"] == 6
                and object_counts["log"] == 2 and object_counts["persisted"] == 2
                and parts["persisted"]["member_order"] == list(native.PERSISTED_MEMBERS)
                and set(parts["persisted"]["members"]) == set(native.PERSISTED_MEMBERS)
                and parts["persisted"]["defined_globals"] == native.PERSISTED_GLOBALS
                and parts["persisted"]["public"] == native.PERSISTED_PUBLIC
                and parts["persisted"]["runtime_imports"] == native.PERSISTED_IMPORTS
                and object_counts["ack_lookup"] == len(native.LOOKUP_MEMBERS)
                and parts["ack_lookup"]["member_order"] == list(native.LOOKUP_MEMBERS)
                and set(parts["ack_lookup"]["members"]) == set(native.LOOKUP_MEMBERS)
                and parts["ack_lookup"]["defined_globals"] == native.LOOKUP_GLOBALS
                and parts["ack_lookup"]["public"] == native.LOOKUP_PUBLIC
                and parts["ack_lookup"]["runtime_imports"] == native.LOOKUP_IMPORTS
                and parts["flush"]["defined_globals"] == native.FLUSH_GLOBALS
                and parts["flush"]["public"] == native.FLUSH_GLOBALS
                and parts["flush"]["runtime_imports"] == []
                and parts["task_lock"]["defined_globals"] == native.TASK_LOCK_GLOBALS
                and parts["task_lock"]["public"] == native.TASK_LOCK_PUBLIC
                and parts["task_lock"]["runtime_imports"] == []
                and parts["ack"]["defined_globals"] == native.ACK_GLOBALS
                and parts["ack"]["public"] == native.ACK_PUBLIC
                and parts["ack"]["runtime_imports"] == native.ACK_IMPORTS
                and parts["log"]["defined_globals"] == native.LOG_GLOBALS
                and parts["log"]["public"] == native.LOG_PUBLIC
                and parts["log"]["runtime_imports"] == native.LOG_IMPORTS
                and parts["log"]["shared_ack_archive"] == parts["ack"]["archive"]
                and parts["log"]["shared_ack_members"] == parts["ack"]["members"]
                and all(type(composed[role + "_native_object_count"]) is int
                        and composed[role + "_native_object_count"] == object_counts[role]
                        for role in ROLES)
                and type(composed["native_object_count"]) is int
                and composed["native_object_count"] == sum(object_counts.values()) == native.NATIVE_OBJECTS
                and len(parts["private"]["defined_globals"]) == 43
                and len(parts["ingress"]["defined_globals"]) == 17
                and composed["defined_globals"] == sorted(complete_globals)
                and len(complete_globals) == 83 + len(parts["replace"]["defined_globals"])
                    + len(parts["ack_lookup"]["defined_globals"]) == native.NATIVE_GLOBALS
                and composed["public"] == sorted(set().union(
                    *(parts[role]["public"] for role in ROLES)))
                and composed["runtime_imports"] == sorted(set().union(
                    *(parts[role]["runtime_imports"] for role in ROLES)) - complete_globals)
                and composed["resolved_native_dependencies"] == {
                    "log": {"trnm_worker_journal_append_v2": "ack"}},
                "The actual complete composed native object or global union differs")
        require(frozen_package.static_binding(output / "native/private", parts["private"])
                == frozen["static_owner"]
                and archives["private"]["decoded"] == frozen["archive"]
                and identity(artifacts["private.ld"]) == frozen["linker_script"],
                "Fresh private native owner differs from the genuine frozen binding")
        for name, raw in artifacts.items():
            (output / name).write_bytes(raw)
        manifest = {
            "schema": SCHEMA, "profile": transform.PROFILE_VALUE, "feature": transform.FEATURE,
            "target": "x86_64-unknown-linux-gnu", "backend": "selfhost", "self_hosted": True,
            "compiler_sha256": COMPILER_SHA256, "toolchain_commit": TOOLCHAIN_COMMIT,
            "sources": before, "candidate_sources": effective,
            "overwritten_reference_sources": {name: before[name]
                                               for name in sorted(transform.ORIGINALS)},
            "source_domain_policy": {
                "reference": "Actual unchanged producer inputs, including every frozen private source hash.",
                "candidate": "Exact complete transform; the seven reference originals remain separately bound.",
                "binding": "Complete generated binding is bound by the actual final Git/source qualification.",
                "binding_self_hash_claimed": False,
            },
            "frozen_private_admission": admission,
            "archives": archives, "scripts": scripts,
            "native": composed, "native_members": member_rosters,
            "native_composition_manifest": identity(composition_raw),
            "whole_archive_each": True, "retain_all_native_globals": len(complete_globals),
            "original_private_binding_replaced": False, "original_ingress_v3_changed": False,
            "original_replace_v1_changed": False, "original_flush_business_source_changed": False,
            "ordinary_worker_selected": False, "ordinary_worker_runtime_accepted": False,
            "original_rust_error_equivalence_qualified_by_package": False,
            "allocator_panic_poisoning_clock_equivalence": False,
            "whole_worker_native": False, "whole_chain_native": False,
            "rust_packages_retired": 0, "production_activation": False, "fallback_used": False,
        }
        save(output / "manifest.json", manifest)
        raw_manifest = read(output, "manifest.json")
        require(c.original.unique_json(raw_manifest) == manifest, "Composed manifest readback differs")
        raw_binding = binding(manifest, raw_manifest)
        (output / "binding.rs").write_bytes(raw_binding)
        artifacts.update({"manifest.json": raw_manifest, "binding.rs": raw_binding})
        require(set(artifacts) == {Path(name).name for name in transform.ARTIFACT_NAMES},
                "Composed package artifact roster differs from the exact source transform")
        for name, raw in artifacts.items():
            require(read(output, name) == raw, "Composed package artifact readback differs: " + name)
        require(c.reference_admission(ROOT) == admission,
                "The unchanged frozen private source admission changed during packaging")
        result.update(status="PASS", manifest=identity(raw_manifest),
                      artifacts={name: identity(raw) for name, raw in sorted(artifacts.items())},
                      native_object_count=sum(object_counts.values()),
                      native_globals=len(complete_globals))
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        if before is not None:
            try:
                after, effective_after, native_after = source_domains(frozen)
                save(output / "source-after.json", {"sources": after, "candidate_sources": effective_after,
                                                      "native_source_inputs": native_after})
                result["source_unchanged"] = (before == after and effective == effective_after
                                              and native_inputs == native_after)
                require(result["source_unchanged"], "Composed source domains changed during packaging")
            except Exception as error:
                result.update(status="FAIL", source_unchanged=False, source_failure=repr(error))
        save(output / "result.json", result)
    require(result["status"] == "PASS" and result["source_unchanged"],
            "Composed package source construction was not accepted")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = package(args.output)
    print(json.dumps({"schema": result["schema"], "status": "PASS",
                      "source_files": len(result["sources"]), "candidate_sources": len(result["candidate_sources"]),
                      "native_objects": result["native"]["native_object_count"],
                      "ordinary_worker_selected": False}, sort_keys=True))
