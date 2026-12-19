"""Validate complete Ack static ownership with five retained Worker owners."""
from collections import Counter
from importlib import import_module
from pathlib import Path
import argparse
import json
import traceback

from hia.platform.worker_journal_ack_append_v2 import qualify as native_qualification
from . import build

require, identity, save = build.require, build.identity, build.save
PEERS = {
    "private": "hia.platform.worker_private_submission_static_v6.build",
    "ingress": "hia.platform.worker_journal_ingress_snapshot_static_v1.build",
    "replace": "hia.platform.worker_journal_replace_static_v2.build",
    "flush": "hia.platform.worker_ingress_flush_update_static_v1.build",
    "task_lock": "hia.platform.worker_task_lock_static_v2.build",
}


def peer_inputs(directories):
    if directories is None:
        return {}, {}, {}
    require(isinstance(directories, dict) and set(directories) == set(PEERS),
            "A coexistence proof needs exactly the five complete current owners")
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
    partial = output / "ack-with-six-owners.o"
    archives = [archive, *(Path(peer["archive"]["path"]) for peer in peers.values())]
    build.command(output / "commands/partial-link",
                  [build.TOOLS["ld"], "-r", "--whole-archive", *archives, "--no-whole-archive", "-o", partial],
                  inputs=archives)
    header, _, symbols, _ = build.elf(partial.read_bytes())
    require(header[1] == 1, "Six-owner partial link did not produce ET_REL")
    table = symbols(".symtab")
    actual = Counter(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
    undefined = sorted({row["name"] for row in table if row["name"] and not row["section"]})
    require(actual == Counter({name: 1 for name in definitions})
            and not any(row["info"] >> 4 == 2 for row in table)
            and undefined == sorted(imports - definitions),
            "Actual six-owner strong-global/import roster differs")
    return {"artifact": identity(partial), "native_object_count": object_count,
            "defined_globals": sorted(definitions), "runtime_imports": undefined,
            "exact_complete_namespaces_disjoint": True,
            "command": identity(output / "commands/partial-link/command.json")}


def admit_native_evidence(directory, manifest):
    directory = Path(directory).resolve(strict=True)
    proof = json.loads((directory / "qualification.json").read_bytes())
    native = json.loads((directory / "native/build.json").read_bytes())
    require(proof["status"] == "PASS" and proof["source_unchanged"]
            and proof["source_inputs"] == proof["source_after"] == native["source_inputs"]
            and native["status"] == "PASS" and native["source_unchanged"]
            and proof["construction"] == identity(directory / "native/build.json")
            and proof["complete_original_ack_functions"] and proof["ordinary_real_clock"]
            and not proof["clock_override_used"] and not proof["synthetic_failure_bytes_used"]
            and native["members"] == manifest["members"], "Retained Ack native evidence is not the actual complete qualified owner")
    for name, expected in native["members"].items():
        require(identity(directory / "native" / name) == expected, "Qualified Ack member changed since original comparison")
    for name, expected in proof["source_inputs"].items():
        require(identity(directory / "native/source" / name) == expected and identity(build.ROOT / name) == expected,
                "Qualified Ack source capture or current source differs: " + name)
    return {"directory": str(directory), "report": identity(directory / "qualification.json"),
            "native_build": identity(directory / "native/build.json"),
            "original_transaction_cases": proof["original_transaction_cases"],
            "original_native_pairs": proof["original_native_pairs"],
            "authentic_failed_byte_pairs": proof["authentic_failed_byte_pairs"],
            "actual_native_members_match": True, "retained_source_inputs_match": True}


def legacy_composition(out, archive, manifest, peers):
    frozen = build.frozen_ack()
    archives = [archive, *(Path(peer["archive"]["path"]) for peer in peers.values()), out / "native/frozen-ack.a"]
    names = [*manifest["defined_globals"], *frozen["defined_globals"]]
    imports = set(manifest["runtime_imports"]) | set(frozen["runtime_imports"])
    members = len(manifest["members"]) + len(frozen["members"])
    for peer in peers.values():
        names.extend(peer["defined_globals"])
        imports.update(peer["runtime_imports"])
        members += len(peer["members"])
    require(len(names) == len(set(names)), "Old Ack probe collides with complete current owner composition")
    target = out / "all-owners-with-frozen-ack.o"
    build.command(out / "commands/all-with-frozen-ack", [build.TOOLS["ld"], "-r", "--whole-archive",
                  *archives, "--no-whole-archive", "-o", target], inputs=archives)
    header, _, symbols, _ = build.elf(target.read_bytes())
    table = symbols(".symtab")
    defined = Counter(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
    unresolved = sorted({row["name"] for row in table if row["name"] and not row["section"]})
    require(header[1] == 1 and not any(row["info"] >> 4 == 2 for row in table)
            and defined == Counter({name: 1 for name in names}) and unresolved == sorted(imports - set(names)),
            "Actual current-owner plus frozen-Ack partial-link roster differs")
    return {"artifact": identity(target), "native_object_count": members,
            "defined_globals": sorted(defined), "runtime_imports": unresolved,
            "all_namespaces_disjoint": True, "frozen_ack_archive": frozen["archive"]}


def qualify(output, *, native_evidence=None, peers=None):
    out = Path(output).resolve()
    require(not out.is_relative_to(build.ROOT), "Keep Ack qualification outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = build.sources()
    save(out / "source-before.json", before)
    peer_records, peer_modules, artifacts = peer_inputs(peers)
    peer_before = peer_sources(peer_modules)
    save(out / "peer-source-before.json", peer_before)
    result = {"schema": build.SCHEMA + ".qualification", "status": "FAIL",
              "whole_worker_native": False, "ordinary_worker_selected": False,
              "ordinary_worker_runtime_accepted": False, "production_activation": False,
              "retirement_accepted": False, "clock_interposition": False,
              "fault_clock_unwind_qualified": False, "four_second_service_budget_qualified": False}
    try:
        if native_evidence is None:
            native_evidence = out / "native-comparison"
            native_qualification.qualify(native_evidence)
        archive, manifest = build.build(out / "native")
        qualified = admit_native_evidence(native_evidence, manifest)
        composition_proof = composition(out, archive, manifest, peer_records)
        legacy_proof = legacy_composition(out, archive, manifest, peer_records)
        source = build.native.HERE / "ownership_consumer.c"
        archives = [archive, *(Path(peer["archive"]["path"]) for peer in peer_records.values())]
        scripts = [out / "native/owner_sections.ld", *(Path(peer["linker_script"]["path"]) for peer in peer_records.values())]
        consumers = []
        for compiler_name, language, standard in (("cc", "c", "c11"), ("c++", "c++", "c++17")):
            compiler = Path("/usr/bin", compiler_name).resolve(strict=True)
            compiler_before = identity(compiler)
            for optimization in ("-O0", "-O2"):
                name = standard.replace("+", "p") + optimization
                binary = out / (name + "-static")
                argv = [compiler, "-x", language, "-std=" + standard, optimization,
                        "-Wall", "-Wextra", "-Werror", "-pedantic", "-fPIE", "-pie", source,
                        "-x", "none", "-Wl,--whole-archive", *archives, "-Wl,--no-whole-archive",
                        *("-Wl,-T," + str(script) for script in scripts),
                        "-Wl,-z,noexecstack,-z,relro,-z,now,--as-needed", "-o", binary]
                build.command(out / "commands" / (name + "-compile"), argv,
                              inputs=(compiler, source, *archives, *scripts))
                inspection = build.inspect_consumer(binary, out / "native")
                peer_inspections = {role: module.inspect_consumer(binary, peer_records[role]["directory"],
                    expected_needed=("libc.so.6",), expected_runpaths=()) for role, module in peer_modules.items()}
                require(all(row["artifact"] == inspection["artifact"] for row in peer_inspections.values()),
                        "Complete owners were not inspected in the same final Ack executable")
                filesystem = out / (name + "-fs")
                filesystem.mkdir()
                stdout = build.command(out / "commands" / (name + "-execute"), [binary, filesystem], inputs=(binary,))
                require(stdout == b"ACK_OWNERS_PASS 35\n", "Static complete Ack consumer did not finish all owned calls")
                require(identity(binary) == inspection["artifact"] and identity(compiler) == compiler_before,
                        "Actual final Ack consumer/compiler changed")
                consumers.append({"name": name, "calls": 35, "compiler": {"path": str(compiler), **compiler_before},
                                  "inspection": inspection, "peer_inspections": peer_inspections,
                                  "real_clock": True, "failed_path_replaced_or_unlinked_after_return": True,
                                  "independent_failure_owners": True, "checked_release_completed": True})
        result.update(status="PASS", archive=manifest["archive"],
                      static_manifest=identity(out / "native/static-owner.json"),
                      native_objects=len(manifest["members"]), defined_globals=manifest["defined_globals"],
                      public=manifest["public"], runtime_imports=manifest["runtime_imports"],
                      qualified_native_evidence=qualified, consumers=consumers,
                      consumer_executions=len(consumers), consumer_calls=sum(row["calls"] for row in consumers),
                      peer_components=peer_records, composition=composition_proof,
                      frozen_ack_composition=legacy_proof, five_owner_coexistence_qualified=bool(peer_records),
                      one_shared_ack_append_file_cache=True, all_native_texts_in_final_elf_compared=True,
                      authentic_same_read_utf8_and_json_loans=True, whole_original_transaction_order=True,
                      runtime_host_business_proxy=False, allocator_panic_unwind_equivalence=False,
                      full_worker_qualification_required_for_selection=True)
    except Exception as error:
        result["failure"] = repr(error)
        (out / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        after, peer_after = build.sources(), peer_sources(peer_modules)
        observed = {name: identity(name) for name in artifacts}
        save(out / "source-after.json", after)
        save(out / "peer-source-after.json", peer_after)
        save(out / "peer-artifacts-before.json", artifacts)
        save(out / "peer-artifacts-after.json", observed)
        result.update(source_unchanged=before == after, peer_source_unchanged=peer_before == peer_after,
                      peer_artifacts_unchanged=artifacts == observed)
        if not (before == after and peer_before == peer_after and artifacts == observed):
            result["status"] = "FAIL"
        save(out / "result.json", result)
    require(result["status"] == "PASS", "Complete static Ack qualification failed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--native-evidence")
    parser.add_argument("--peers")
    args = parser.parse_args()
    peers = None if args.peers is None else json.loads(Path(args.peers).read_bytes())
    result = qualify(args.output, native_evidence=args.native_evidence, peers=peers)
    print(json.dumps({key: result[key] for key in ("schema", "status", "native_objects", "defined_globals",
        "consumer_executions", "consumer_calls", "five_owner_coexistence_qualified")}))
