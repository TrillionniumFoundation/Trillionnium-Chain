"""Qualify thin Log ownership with the one Ack image and five Worker peers."""
from pathlib import Path
import argparse
import json
import traceback

from hia.platform.worker_journal_ack_append_static_v2 import qualify as peers_contract
from hia.platform.worker_journal_log_append_v2 import qualify as native_qualification
from . import build

require, identity, save = build.require, build.identity, build.save


def admit_native_evidence(directory, manifest):
    directory = Path(directory).resolve(strict=True)
    proof = json.loads((directory / "qualification.json").read_bytes())
    native = json.loads((directory / "native/build.json").read_bytes())
    require(proof["status"] == "PASS" and proof["source_unchanged"]
            and proof["source_inputs"] == proof["source_after"] == native["source_inputs"]
            and native["status"] == "PASS" and native["source_unchanged"]
            and proof["construction"] == identity(directory / "native/build.json")
            and proof["complete_original_transaction_bodies"] and proof["complete_file_contents_retained"]
            and proof["same_locked_file_reader"] and proof["no_duplicate_append_image_or_cache"]
            and proof["no_log_clock_operation"] and not proof["synthetic_utf8_or_json_witness_used"]
            and proof["filesystem_cases"] == 35 and proof["capacity_cases"] == 17
            and native["members"] == manifest["members"] and native["shared_ack_archive"] == manifest["shared_ack_archive"],
            "Retained Log evidence is not the actual complete qualified shared-owner composition")
    for name, expected in native["members"].items():
        require(identity(directory / "native" / name) == expected, "Qualified Log object changed since original comparison")
    for name, expected in proof["source_inputs"].items():
        require(identity(directory / "native/source" / name) == expected and identity(build.ROOT / name) == expected,
                "Qualified Log captured/current source differs: " + name)
    return {"directory": str(directory), "report": identity(directory / "qualification.json"),
            "native_build": identity(directory / "native/build.json"),
            "original_calls": proof["original_calls"], "original_native_pairs": proof["original_native_pairs"],
            "authentic_failed_byte_pairs": proof["authentic_failed_byte_pairs"],
            "actual_native_members_match": True, "actual_shared_owner_archive_matches": True,
            "retained_source_inputs_match": True}


def qualify(output, *, native_evidence=None, peers=None):
    out = Path(output).resolve()
    require(not out.is_relative_to(build.ROOT), "Keep Log static qualification outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = build.sources()
    save(out / "source-before.json", before)
    peer_records, peer_modules, artifacts = peers_contract.peer_inputs(peers)
    peer_before = peers_contract.peer_sources(peer_modules)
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
        admitted = admit_native_evidence(native_evidence, manifest)
        ack_dir = out / "native/native/shared-ack"
        ack = json.loads((ack_dir / "static-owner.json").read_bytes())
        components = {"log": (archive, manifest), "ack": (ack_dir / "owner.a", ack)}
        for role, record in peer_records.items():
            components[role] = (Path(record["archive"]["path"]), json.loads(Path(record["manifest"]["path"]).read_bytes()))
        composition = build.partial_link(out / "current-owner-composition", components)
        legacy = build.partial_link(out / "frozen-ack-composition", {
            **components, "frozen_ack": (ack_dir / "frozen-ack.a", build.shared.frozen_ack())})
        archives = [value[0] for value in components.values()]
        scripts = [out / "native/owner_sections.ld", ack_dir / "owner_sections.ld",
                   *(Path(row["linker_script"]["path"]) for row in peer_records.values())]
        source = build.native.HERE / "ownership_consumer.c"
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
                        "Complete owners did not inspect the same final Log executable")
                filesystem = out / (name + "-fs")
                filesystem.mkdir()
                stdout = build.command(out / "commands" / (name + "-execute"), [binary, filesystem], inputs=(binary,))
                require(stdout == b"LOG_SHARED_OWNERS_PASS 35\n", "Static shared Ack/Log ownership consumer did not finish all calls")
                require(identity(binary) == inspection["artifact"] and identity(compiler) == compiler_before,
                        "Actual final Log consumer/compiler changed")
                consumers.append({"name": name, "calls": 35, "compiler": {"path": str(compiler), **compiler_before},
                                  "inspection": inspection, "peer_inspections": peer_inspections,
                                  "mixed_ack_event_progress_same_image": True,
                                  "failed_path_replaced_or_unlinked_after_return": True,
                                  "independent_failure_owners": True, "checked_release_completed": True})
        result.update(status="PASS", archive=manifest["archive"], static_manifest=identity(out / "native/static-owner.json"),
                      native_objects=len(manifest["members"]), defined_globals=manifest["defined_globals"],
                      public=manifest["public"], runtime_imports=manifest["runtime_imports"],
                      required_native_imports=manifest["required_native_imports"],
                      qualified_native_evidence=admitted, consumers=consumers,
                      consumer_executions=len(consumers), consumer_calls=sum(row["calls"] for row in consumers),
                      shared_ack_archive=ack["archive"], peer_components=peer_records,
                      composition=composition, frozen_ack_composition=legacy,
                      seven_owner_coexistence_qualified=bool(peer_records),
                      one_shared_ack_append_file_cache=True, no_duplicate_append_image_or_cache=True,
                      all_native_texts_in_final_elf_compared=True, authentic_same_read_utf8_and_json_loans=True,
                      whole_original_transaction_order=True, no_log_clock_operation=True,
                      runtime_host_business_proxy=False, allocator_panic_unwind_equivalence=False,
                      full_worker_qualification_required_for_selection=True)
    except Exception as error:
        result["failure"] = repr(error)
        (out / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        after, peer_after = build.sources(), peers_contract.peer_sources(peer_modules)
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
    require(result["status"] == "PASS", "Complete shared Log static qualification failed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--native-evidence")
    parser.add_argument("--peers")
    args = parser.parse_args()
    peers = None if args.peers is None else json.loads(Path(args.peers).read_bytes())
    result = qualify(args.output, native_evidence=args.native_evidence, peers=peers)
    print(json.dumps({key: result[key] for key in ("status", "native_objects", "defined_globals",
        "consumer_executions", "consumer_calls", "seven_owner_coexistence_qualified")}))
