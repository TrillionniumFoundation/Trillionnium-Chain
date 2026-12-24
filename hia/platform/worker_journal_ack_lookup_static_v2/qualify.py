"""Actual C/C++ lookup ownership and coexistence with seven complete owners."""
from pathlib import Path
import argparse
import json
import traceback

from hia.platform.worker_journal_ack_append_static_v2 import build as ack_static
from hia.platform.worker_journal_ack_lookup_v2 import qualify as native_qualification
from . import build, peers as peers_contract

require, identity, save = build.require, build.identity, build.save


def admit_native_evidence(directory, native_directory, manifest):
    directory, native_directory = Path(directory).resolve(strict=True), Path(native_directory)
    proof = json.loads((directory / "qualification.json").read_bytes())
    qualified = json.loads((directory / "native/build.json").read_bytes())
    current = json.loads((native_directory / "native/build.json").read_bytes())
    require(proof["status"] == "PASS" and proof["source_unchanged"]
            and proof["source_inputs"] == proof["source_after"] == qualified["source_inputs"]
            and qualified["status"] == "PASS" and qualified["source_unchanged"]
            and proof["construction"] == identity(directory / "native/build.json")
            and proof["complete_original_operations_unchanged"] and proof["original_case_count"] == 35
            and proof["complete_typed_before_accepted_projection"] and proof["each_direct_query_performs_new_complete_file_read"]
            and proof["same_read_utf8_and_typed_json_owners"] and proof["source_file_closed_before_failure_publication"]
            and proof["consumer_executions"] == 4 and not proof["synthetic_utf8_or_typed_json_witness_used"]
            and qualified["members"] == manifest["members"] and qualified["reader_image"] == manifest["reader_image"],
            "Retained lookup evidence is not the actual complete qualified native owner")
    for name, expected in qualified["members"].items():
        require(identity(directory / "native" / name) == expected, "Qualified native object changed: " + name)
    for name, expected in proof["source_inputs"].items():
        require(identity(directory / "native/source" / name) == expected and identity(build.ROOT / name) == expected
                and current["source_inputs"].get(name) == expected, "Qualified captured/current source differs: " + name)
    extra = set(current["source_inputs"]) - set(proof["source_inputs"])
    allowed = {"hia/platform/worker_journal_ack_lookup_v2/rust_boundary.rs",
               "hia/platform/worker_journal_ack_lookup_v2/worker_adapter.rs"}
    require(extra <= allowed, "Native semantic source domain gained an unqualified executable input")
    return {"directory": str(directory), "report": identity(directory / "qualification.json"),
            "native_build": identity(directory / "native/build.json"), "original_calls": proof["original_calls"],
            "original_native_pairs": proof["original_native_pairs"], "authentic_failure_owners": proof["authentic_failure_owners"],
            "actual_native_members_match": True, "same_reader_image": True, "retained_source_inputs_match": True,
            "later_rust_sources_not_executed_by_c_gate": {name: current["source_inputs"][name] for name in sorted(extra)}}


def qualify(output, *, native_evidence=None, peers=None):
    out = Path(output).resolve()
    require(not out.is_relative_to(build.ROOT), "Keep lookup static qualification outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = build.sources()
    save(out / "source-before.json", before)
    peer_records, peer_modules, artifacts = peers_contract.peer_inputs(peers)
    peer_before = peers_contract.peer_sources(peer_modules)
    save(out / "peer-source-before.json", peer_before)
    result = {"schema": build.SCHEMA + ".qualification", "status": "FAIL", "ordinary_worker_selected": False,
              "whole_worker_native": False, "ordinary_worker_runtime_accepted": False,
              "production_activation": False, "retirement_accepted": False}
    try:
        if native_evidence is None:
            native_evidence = out / "native-comparison"
            native_qualification.qualify(native_evidence)
        archive, manifest = build.build(out / "native")
        admitted = admit_native_evidence(native_evidence, out / "native", manifest)
        components = {"ack_lookup": (archive, manifest)}
        for role, record in peer_records.items():
            components[role] = (Path(record["archive"]["path"]), json.loads(Path(record["manifest"]["path"]).read_bytes()))
        composition = build.partial_link(out / "current-owner-composition", components)
        legacy = None
        if peer_records:
            ack_dir = Path(peer_records["ack"]["directory"])
            legacy = build.partial_link(out / "frozen-ack-composition", {
                **components, "frozen_ack": (ack_dir / "frozen-ack.a", ack_static.frozen_ack())})
        archives = [value[0] for value in components.values()]
        scripts = [out / "native/owner_sections.ld", *(Path(row["linker_script"]["path"]) for row in peer_records.values())]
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
                build.command(out / "commands" / (name + "-compile"), argv, inputs=(compiler, source, *archives, *scripts))
                inspected = build.inspect_consumer(binary, out / "native")
                other = {role: module.inspect_consumer(binary, peer_records[role]["directory"],
                    expected_needed=("libc.so.6",), expected_runpaths=()) for role, module in peer_modules.items()}
                require(all(row["artifact"] == inspected["artifact"] for row in other.values()),
                        "Complete existing owners did not inspect the same final executable")
                filesystem = out / (name + "-fs")
                filesystem.mkdir()
                stdout = build.command(out / "commands" / (name + "-execute"), [binary, filesystem], inputs=(binary,))
                actual = [json.loads(line) for line in stdout.splitlines()]
                require(actual == [{"status": "PASS", "public_calls": 6},
                    {"status": "PASS", "public_calls": 63, "original_public_calls": 6, "failure_cases": 4, "set_cases": 2}],
                    "Static C/C++ ownership consumer did not complete all calls")
                require(identity(binary) == inspected["artifact"] and identity(compiler) == compiler_before,
                        "Actual final consumer/compiler changed")
                consumers.append({"name": name, "calls": actual[1]["public_calls"], "compiler": {"path": str(compiler), **compiler_before},
                                  "inspection": inspected, "peer_inspections": other,
                                  "source_replaced_or_unlinked_after_return": True,
                                  "independent_set_and_failure_owners": True, "fresh_direct_membership": True})
        result.update(status="PASS", static_manifest=identity(out / "native/static-owner.json"), archive=manifest["archive"],
                      native_objects=len(manifest["members"]), defined_globals=manifest["defined_globals"],
                      public=manifest["public"], runtime_imports=manifest["runtime_imports"], qualified_native_evidence=admitted,
                      consumers=consumers, consumer_executions=len(consumers), consumer_calls=sum(row["calls"] for row in consumers),
                      peer_components=peer_records, composition=composition, frozen_ack_composition=legacy,
                      eight_owner_coexistence_qualified=bool(peer_records), one_independent_lookup_file_cache=True,
                      all_native_texts_in_final_elf_compared=True, same_read_utf8_and_typed_json_owners=True,
                      direct_query_performs_fresh_complete_read=True, runtime_host_business_proxy=False,
                      allocator_panic_unwind_equivalence=False, full_worker_qualification_required_for_selection=True)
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
    require(result["status"] == "PASS", "Complete lookup static qualification did not close")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--native-evidence")
    parser.add_argument("--peers")
    args = parser.parse_args()
    peers = None if args.peers is None else json.loads(Path(args.peers).read_bytes())
    result = qualify(args.output, native_evidence=args.native_evidence, peers=peers)
    print(json.dumps({key: result[key] for key in ("status", "native_objects", "consumer_executions",
                                                   "consumer_calls", "eight_owner_coexistence_qualified")}))
