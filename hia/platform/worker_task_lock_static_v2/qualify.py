"""Execute retained Rust semantics and ordinary static TaskLock consumers.

An optional four-owner peer set adds an actual whole-archive collision proof
and final five-owner C/C++ executables. It does not select an ordinary Worker.
"""
from collections import Counter
from importlib import import_module
from pathlib import Path
import argparse
import json
import traceback

from hia.platform.worker_task_lock import qualify as retained
from . import build

require, identity, save = build.require, build.identity, build.save
PEERS = {
    "private": "hia.platform.worker_private_submission_static_v6.build",
    "ingress": "hia.platform.worker_journal_ingress_snapshot_static_v1.build",
    "replace": "hia.platform.worker_journal_replace_static_v2.build",
    "flush": "hia.platform.worker_ingress_flush_update_static_v1.build",
}
OBSERVATION = {
    "status": "PASS", "live_contention": True, "independent_tasks": True,
    "retained_dup_explicit_unlock": True, "owned_fd_closed": True,
    "stable_inode": True, "retained_bytes": True, "repeated_owners": 32,
    "abi_refusal_unchanged": True,
}


def peer_inputs(directories):
    if directories is None:
        return {}, {}, {}
    require(isinstance(directories, dict) and set(directories) == set(PEERS),
            "A coexistence proof needs exactly the four complete current owners")
    records, modules, artifacts = {}, {}, {}
    for role, module_name in PEERS.items():
        directory = Path(directories[role]).resolve(strict=True)
        require(not directory.is_relative_to(build.ROOT), "Retained peer products must be outside source")
        modules[role] = import_module(module_name)
        manifest_path = directory / "static-owner.json"
        manifest = json.loads(manifest_path.read_bytes())
        source_before = json.loads((directory / "source-before.json").read_bytes())
        source_after = json.loads((directory / "source-after.json").read_bytes())
        require(manifest["status"] == "PASS" and source_before == source_after == manifest["sources"]
                and manifest["defined_globals"] == sorted(set(manifest["defined_globals"]))
                and manifest["member_order"] and len(manifest["member_order"]) == len(set(manifest["member_order"]))
                and set(manifest["members"]) == set(manifest["member_order"]),
                "Peer owner has an incomplete member/global roster: " + role)
        paths = {"manifest": manifest_path, "archive": directory / "owner.a",
                 "linker_script": directory / "owner_sections.ld",
                 "source_before": directory / "source-before.json", "source_after": directory / "source-after.json"}
        require(identity(paths["archive"]) == manifest["archive"]
                and identity(paths["linker_script"])
                == {key: manifest["linker_script"][key] for key in ("bytes", "sha256")},
                "Actual peer archive or script differs: " + role)
        for name in manifest["member_order"]:
            expected = manifest["members"][name]
            require(set(expected) == {"bytes", "sha256"} and Path(name).name == name,
                    "Peer member identity shape or name differs")
            for kind in ("objects", "recovered"):
                path = directory / kind / name
                require(identity(path) == expected, "Actual peer member differs: " + role + "/" + name)
                artifacts[str(path)] = expected
        for path in paths.values():
            artifacts[str(path)] = identity(path)
        records[role] = {
            "directory": str(directory),
            **{key: {"path": str(path), **identity(path)} for key, path in paths.items()},
            "defined_globals": manifest["defined_globals"], "public": manifest["public"],
            "runtime_imports": manifest["runtime_imports"], "members": manifest["members"],
            "member_order": manifest["member_order"],
        }
    return records, modules, artifacts


def peer_sources(modules):
    result = {}
    for module in modules.values():
        for name, value in module.sources().items():
            require(name not in result or result[name] == value, "Peer source identities disagree")
            result[name] = value
    return result


def composition(output, archive, manifest, peers):
    if not peers:
        return None
    definitions = set(manifest["defined_globals"])
    imports = set(manifest["runtime_imports"])
    object_count = len(manifest["members"])
    for role, peer in peers.items():
        require(not definitions.intersection(peer["defined_globals"]), "Native owner globals collide: " + role)
        definitions.update(peer["defined_globals"])
        imports.update(peer["runtime_imports"])
        object_count += len(peer["members"])
    partial = output / "task-lock-with-four-owners.o"
    archives = [archive, *(Path(peer["archive"]["path"]) for peer in peers.values())]
    build.command(output / "commands/partial-link",
                  [build.TOOLS["ld"], "-r", "--whole-archive", *archives, "--no-whole-archive", "-o", partial],
                  inputs=archives)
    header, _, symbols, _ = build.elf(partial.read_bytes())
    require(header[1] == 1, "Five-owner partial link did not produce ET_REL")
    table = symbols(".symtab")
    actual = Counter(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
    undefined = sorted({row["name"] for row in table if row["name"] and not row["section"]})
    require(actual == Counter({name: 1 for name in definitions})
            and not any(row["info"] >> 4 == 2 for row in table)
            and undefined == sorted(imports - definitions),
            "Actual five-owner strong-global/import roster differs")
    return {"artifact": identity(partial), "native_object_count": object_count,
            "defined_globals": sorted(definitions), "runtime_imports": undefined,
            "exact_complete_namespaces_disjoint": True,
            "command": identity(output / "commands/partial-link/command.json")}


def qualify(output, *, original_evidence=None, peers=None):
    out = Path(output).resolve()
    require(not out.is_relative_to(build.ROOT), "Keep TaskLock qualification outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = build.sources()
    save(out / "source-before.json", before)
    peer_records, peer_modules, artifacts = peer_inputs(peers)
    peer_before = peer_sources(peer_modules)
    save(out / "peer-source-before.json", peer_before)
    result = {"schema": build.SCHEMA + ".qualification", "status": "FAIL", "source_unchanged": False,
              "four_owner_coexistence_qualified": False, "ordinary_worker_selected": False,
              "ordinary_worker_runtime_accepted": False, "production_activation": False,
              "whole_worker_native": False, "retirement_accepted": False,
              "allocator_panic_unwind_equivalence": False, "fault_injection": False,
              "runtime_observer_interposition": False, "exploit_reproduction": False}
    try:
        if original_evidence is None:
            original_directory = out / "original-comparison"
            retained.qualify(original_directory)
        else:
            original_directory = Path(original_evidence).resolve(strict=True)
            require(not original_directory.is_relative_to(build.ROOT),
                    "Original comparison evidence must be outside source")
        original_readback = retained.validate(original_directory)
        original_report = json.loads((original_directory / "report.json").read_bytes())
        require(original_report["original"]["complete_original_functions_compiled"]
                and original_report["original"]["original_drop_unchanged"]
                and not original_report["original"]["original_body_instrumented"],
                "Retained Rust oracle is not the unchanged complete TaskLock")
        archive, manifest = build.build(out / "native")
        for name in build.MEMBERS:
            require(identity(original_directory / "native" / name) == manifest["members"][name],
                    "Static capsule is not the actually Rust-compared native object: " + name)
        linked = composition(out, archive, manifest, peer_records)
        script = out / "native/owner_sections.ld"
        source = build.original.HERE / "qualification/reuse_client.c"
        archives = [archive, *(Path(peer["archive"]["path"]) for peer in peer_records.values())]
        scripts = [script, *(Path(peer["linker_script"]["path"]) for peer in peer_records.values())]
        consumers = []
        for compiler_name, standard, language in (("cc", "c11", "c"), ("c++", "c++17", "c++")):
            compiler = Path("/usr/bin", compiler_name).resolve(strict=True)
            compiler_before = identity(compiler)
            for optimization in ("-O0", "-O2"):
                name = standard.replace("+", "p") + optimization
                binary = out / (name + "-static")
                arguments = [compiler, "-x", language, "-std=" + standard, optimization,
                             "-Wall", "-Wextra", "-Werror", "-pedantic", "-fPIE", "-pie",
                             "-DTRNM_STATIC_TASK_LOCK", source, "-x", "none",
                             "-Wl,--whole-archive", *archives, "-Wl,--no-whole-archive",
                             *("-Wl,-T," + str(path) for path in scripts),
                             "-Wl,-z,noexecstack,-z,relro,-z,now,--as-needed", "-o", binary]
                build.command(out / "commands" / (name + "-compile"), arguments,
                              inputs=(compiler, source, *archives, *scripts))
                native_inspection = build.inspect_consumer(binary, out / "native")
                peer_inspections = {
                    role: module.inspect_consumer(binary, peer_records[role]["directory"],
                                                   expected_needed=("libc.so.6",), expected_runpaths=())
                    for role, module in peer_modules.items()
                }
                require(all(row["artifact"] == native_inspection["artifact"] for row in peer_inspections.values()),
                        "Complete native inspections did not examine the same final executable")
                filesystem = out / (name + "-fs")
                filesystem.mkdir()
                observed = json.loads(build.command(out / "commands" / (name + "-execute"),
                                                     [binary, filesystem], inputs=(binary,)))
                require(observed == OBSERVATION, "Ordinary static TaskLock lifetime observation is incomplete")
                require(identity(binary) == native_inspection["artifact"] and identity(compiler) == compiler_before,
                        "Final TaskLock consumer or compiler changed during observation")
                consumers.append({"compiler": {"path": str(compiler), **compiler_before},
                                  "language": standard, "optimization": optimization,
                                  "inspection": native_inspection, "peer_inspections": peer_inspections,
                                  "observation": observed})
        require(len(consumers) == 4, "Incomplete TaskLock C11/C++17 optimizer roster")
        result.update(status="PASS", archive=manifest["archive"],
                      static_manifest=identity(out / "native/static-owner.json"),
                      native_objects=len(manifest["members"]), defined_globals=manifest["defined_globals"],
                      original_comparison={"directory": str(original_directory),
                                           "report": identity(original_directory / "report.json"),
                                           "readback": original_readback,
                                           "reused_existing_observation": original_evidence is not None},
                      complete_original_tasklock_functions_compared=True,
                      original_rust_boundary_changed=False, original_static_archive_unchanged=True,
                      consumers=consumers, peer_components=peer_records, composition=linked,
                      four_owner_coexistence_qualified=bool(peer_records),
                      full_worker_qualification_required_for_selection=True)
    except Exception as error:
        result["failure"] = repr(error)
        (out / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        after = build.sources()
        peer_after = peer_sources(peer_modules)
        save(out / "source-after.json", after)
        save(out / "peer-source-after.json", peer_after)
        actual_artifacts = {name: identity(name) for name in artifacts}
        save(out / "peer-artifacts-before.json", artifacts)
        save(out / "peer-artifacts-after.json", actual_artifacts)
        result["source_unchanged"] = before == after
        result["peer_source_unchanged"] = peer_before == peer_after
        result["peer_artifacts_unchanged"] = artifacts == actual_artifacts
        if not (result["source_unchanged"] and result["peer_source_unchanged"] and result["peer_artifacts_unchanged"]):
            result["status"] = "FAIL"
        save(out / "result.json", result)
    require(result["status"] == "PASS", "TaskLock static qualification failed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--original-evidence", type=Path)
    parser.add_argument("--peers", type=Path, help="JSON map of private/ingress/replace/flush native directories")
    args = parser.parse_args()
    peers = None if args.peers is None else json.loads(args.peers.read_bytes())
    result = qualify(args.output, original_evidence=args.original_evidence, peers=peers)
    print(json.dumps({key: result[key] for key in ("schema", "status", "source_unchanged",
                     "native_objects", "defined_globals", "four_owner_coexistence_qualified")}, sort_keys=True))
