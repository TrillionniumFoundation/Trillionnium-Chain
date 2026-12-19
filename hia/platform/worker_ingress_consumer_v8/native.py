"""Build and inspect eight complete, separately bound ordinary Worker owners."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import argparse
import json

from hia.platform.worker_journal_ingress_snapshot_static_v1 import build as ingress
from hia.platform.worker_private_submission_static_v6 import build as private
from hia.platform.worker_journal_replace_static_v2 import build as replacement
from hia.platform.worker_ingress_flush_update_static_v1 import build as flush
from hia.platform.worker_task_lock_static_v2 import build as task_lock
from hia.platform.worker_journal_ack_append_static_v2 import build as ack
from hia.platform.worker_journal_log_append_static_v2 import build as log
from hia.platform.worker_journal_ack_lookup_static_v2 import build as lookup
from hia.platform.worker_journal_ingress_snapshot_v3.contract import require
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
COMPONENTS = {"private": private, "ingress": ingress, "replace": replacement,
              "flush": flush, "task_lock": task_lock, "ack": ack, "log": log, "ack_lookup": lookup}
FLUSH_GLOBALS = ["trnm_worker_ingress_flush_update_hia_v1"]
TASK_LOCK_PUBLIC = ["trnm_worker_task_lock_acquire_v1", "trnm_worker_task_lock_release_v1",
                    "trnm_worker_task_lock_snapshot_v1"]
TASK_LOCK_GLOBALS = TASK_LOCK_PUBLIC + ["wtl_path_hia"]
ACK_PUBLIC = ['trnm_worker_journal_append_ack_borrowed_v2', 'trnm_worker_journal_append_ack_v2', 'trnm_worker_journal_append_diagnostic_context_v2', 'trnm_worker_journal_append_diagnostic_release_v2', 'trnm_worker_journal_append_diagnostic_view_v2', 'trnm_worker_journal_append_v2']
ACK_GLOBALS = ['trnm_worker_journal_append_ack_borrowed_v2', 'trnm_worker_journal_append_ack_v2', 'trnm_worker_journal_append_diagnostic_context_v2', 'trnm_worker_journal_append_diagnostic_release_v2', 'trnm_worker_journal_append_diagnostic_view_v2', 'trnm_worker_journal_append_v2', 'wja2_policy_hia', 'wja2_reader_image', 'wja2_reader_state', 'wjaa2_encode_hia', 'wjaa2_millis_hia', 'wjaa2_now_ms']
ACK_IMPORTS = ['__errno_location', 'clock_gettime']
LOG_PUBLIC = ["trnm_worker_journal_append_log_borrowed_v2",
              "trnm_worker_journal_log_append_event_v2",
              "trnm_worker_journal_log_append_progress_v2"]
LOG_GLOBALS = sorted(LOG_PUBLIC + ["wjla2_encode_hia"])
LOG_IMPORTS = ["trnm_worker_journal_append_v2"]
LOOKUP_MEMBERS = tuple(lookup.MEMBERS)
LOOKUP_GLOBALS = list(lookup.GLOBALS)
LOOKUP_PUBLIC = list(lookup.PUBLIC)
LOOKUP_IMPORTS = list(lookup.RUNTIME_IMPORTS)
NATIVE_OBJECTS = 40 + len(LOOKUP_MEMBERS)
NATIVE_GLOBALS = 95 + len(LOOKUP_GLOBALS)
SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-log-lookup-native-composition.v8"
RUST_NEEDED = ("libgcc_s.so.1", "libc.so.6", "ld-linux-x86-64.so.2")
identity, save = ingress.identity, ingress.save


def sources():
    names = set().union(*(component.sources() for component in COMPONENTS.values()))
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    names.update(path.relative_to(ROOT).as_posix()
                 for path in (ROOT / "hia/platform/worker_journal_ack_records_v1").rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    return {name: identity(ROOT / name) for name in sorted(names)}


def component_record(directory, manifest):
    return {"directory": str(directory),
            **{key: {"path": str(directory / name), **identity(directory / name)}
               for key, name in (("archive", "owner.a"), ("linker_script", "owner_sections.ld"),
                                 ("manifest", "static-owner.json"))},
            **{key: manifest[key] for key in ("defined_globals", "public", "runtime_imports")}}


def build(output):
    out = Path(output).resolve()
    require(not out.is_relative_to(ROOT), "Keep composed construction outside the source")
    out.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(out / "source-before.json", before)
    result = {"schema": SCHEMA, "status": "FAIL", "production_activation": False,
              "ordinary_worker_selected": False, "ordinary_worker_runtime_accepted": False,
              "whole_worker_native": False, "retirement_accepted": False,
              "original_private_binding_replaced": False, "original_ingress_v3_changed": False,
              "original_replace_v1_changed": False, "original_flush_business_source_changed": False,
              "original_task_lock_business_source_changed": False,
              "original_ack_business_source_changed": False, "original_log_business_source_changed": False,
              "original_ack_lookup_business_source_changed": False}
    try:
        archives, manifests = {}, {}
        for role, component in COMPONENTS.items():
            archives[role], manifests[role] = component.build(out / role)
            require(manifests[role]["status"] == "PASS", "Native owner construction failed: " + role)
        definitions, public, imports = set(), set(), set()
        counts = {role: len(manifest["members"]) for role, manifest in manifests.items()}
        for role, manifest in manifests.items():
            names = manifest["defined_globals"]
            require(names and names == sorted(set(names)) and not definitions.intersection(names),
                    "Native owner globals are incomplete or colliding: " + role)
            definitions.update(names)
            public.update(manifest["public"])
            imports.update(manifest["runtime_imports"])
        require(counts["private"] == 19 and counts["ingress"] == 6 and counts["replace"] > 0
                and counts["flush"] == 1 and counts["task_lock"] == 2 and counts["ack"] == 6
                and counts["log"] == 2
                and counts["ack_lookup"] == len(LOOKUP_MEMBERS)
                and manifests["ack_lookup"]["member_order"] == list(LOOKUP_MEMBERS)
                and set(manifests["ack_lookup"]["members"]) == set(LOOKUP_MEMBERS)
                and manifests["ack_lookup"]["defined_globals"] == LOOKUP_GLOBALS
                and manifests["ack_lookup"]["public"] == LOOKUP_PUBLIC
                and manifests["ack_lookup"]["runtime_imports"] == LOOKUP_IMPORTS
                and sum(counts.values()) == NATIVE_OBJECTS and len(definitions) == NATIVE_GLOBALS
                and len(manifests["private"]["defined_globals"]) == 43
                and len(manifests["ingress"]["defined_globals"]) == 17
                and manifests["flush"]["defined_globals"] == FLUSH_GLOBALS
                and manifests["flush"]["public"] == FLUSH_GLOBALS
                and manifests["flush"]["runtime_imports"] == []
                and manifests["task_lock"]["defined_globals"] == TASK_LOCK_GLOBALS
                and manifests["task_lock"]["public"] == TASK_LOCK_PUBLIC
                and manifests["task_lock"]["runtime_imports"] == []
                and manifests["ack"]["defined_globals"] == ACK_GLOBALS
                and manifests["ack"]["public"] == ACK_PUBLIC
                and manifests["ack"]["runtime_imports"] == ACK_IMPORTS
                and manifests["log"]["defined_globals"] == LOG_GLOBALS
                and manifests["log"]["public"] == LOG_PUBLIC
                and manifests["log"]["runtime_imports"] == LOG_IMPORTS
                and manifests["log"]["shared_ack_archive"] == manifests["ack"]["archive"]
                and manifests["log"]["shared_ack_members"] == manifests["ack"]["members"],
                "The exact eight-owner composition roster changed")
        providers = {name: role for role, manifest in manifests.items()
                     for name in manifest["defined_globals"]}
        resolved = {role: {name: providers[name] for name in manifest["runtime_imports"]
                           if name in providers}
                    for role, manifest in manifests.items()
                    if set(manifest["runtime_imports"]) & set(providers)}
        require(resolved == {"log": {"trnm_worker_journal_append_v2": "ack"}},
                "The sole inter-owner dependency must resolve to the shared Ack append image")
        ack_path = private.ACK_BOUNDARY / "ack_append_source.json"
        ack = json.loads(ack_path.read_bytes())
        ack_archive = out / "frozen-ack.a"
        ack_archive.write_bytes(bytes.fromhex((private.ACK_BOUNDARY / "ack_append_selfhost.hex").read_text()))
        require(identity(ack_archive) == ack["archive"] and not definitions.intersection(ack["defined_globals"]),
                "The actual retained Ack identity or namespace changed")
        partial = out / "private-ingress-replace-flush-lock-ack2-log2-lookup2-frozen-ack.o"
        ingress.command(out / "commands/partial-link", [ingress.TOOLS["ld"], "-r", "--whole-archive",
            *archives.values(), ack_archive, "--no-whole-archive", "-o", partial])
        header, _, symbols, _ = elf(partial.read_bytes())
        require(header[1] == 1, "Actual eight-owner partial link did not produce ET_REL")
        table = symbols(".symtab")
        actual = Counter(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
        expected = definitions | set(ack["defined_globals"])
        require(set(actual) == expected and all(count == 1 for count in actual.values())
                and not any(row["info"] >> 4 == 2 for row in table),
                "Complete composed strong-global roster changed in the actual partial link")
        undefined = sorted({row["name"] for row in table if row["name"] and not row["section"]})
        require(undefined == sorted((imports | set(ack["runtime_imports"])) - expected),
                "Actual partial-link host imports differ")
        result.update(status="PASS", source_inputs=before,
            **{role + "_directory": str(out / role) for role in COMPONENTS},
            components={role: component_record(out / role, manifest) for role, manifest in manifests.items()},
            defined_globals=sorted(definitions), public=sorted(public), runtime_imports=sorted(imports - definitions),
            resolved_native_dependencies=resolved,
            native_object_count=sum(counts.values()),
            **{role + "_native_object_count": count for role, count in counts.items()},
            partial_link={"artifact": identity(partial), "defined_globals": sorted(actual),
                          "runtime_imports": undefined,
                          "command": identity(out / "commands/partial-link/command.json")},
            frozen_ack={"archive": identity(ack_archive), "manifest": identity(ack_path),
                        "defined_globals": ack["defined_globals"]},
            exact_native_namespaces_disjoint=True, component_archives_remain_separate=True,
            component_section_plans_remain_separate=True, original_private_archive_unchanged=True,
            final_worker_elf_inspected_by_build=False)
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = sources()
        save(out / "source-after.json", after)
        result["source_unchanged"] = before == after
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
        save(out / "composition.json", result)
    require(result["status"] == "PASS" and result["source_unchanged"],
            "Complete current native construction was not accepted")
    return result


def inspect_consumer(path, directory, *, expected_needed=RUST_NEEDED, expected_runpaths=()):
    directory = Path(directory)
    manifest = json.loads((directory / "composition.json").read_bytes())
    require(manifest["schema"] == SCHEMA and manifest["status"] == "PASS"
            and manifest["source_unchanged"] and set(manifest["components"]) == set(COMPONENTS)
            and manifest["private_native_object_count"] == 19
            and manifest["ingress_native_object_count"] == 6
            and manifest["replace_native_object_count"] > 0
            and manifest["flush_native_object_count"] == 1
            and manifest["task_lock_native_object_count"] == 2
            and manifest["ack_native_object_count"] == 6
            and manifest["log_native_object_count"] == 2
            and manifest["ack_lookup_native_object_count"] == len(LOOKUP_MEMBERS)
            and manifest["native_object_count"] == 36 + manifest["replace_native_object_count"]
                + manifest["ack_lookup_native_object_count"] == NATIVE_OBJECTS
            and len(manifest["defined_globals"]) == NATIVE_GLOBALS
            and manifest["components"]["ack_lookup"]["defined_globals"] == LOOKUP_GLOBALS
            and manifest["components"]["ack_lookup"]["public"] == LOOKUP_PUBLIC
            and manifest["components"]["ack_lookup"]["runtime_imports"] == LOOKUP_IMPORTS
            and manifest["components"]["flush"]["defined_globals"] == FLUSH_GLOBALS
            and manifest["components"]["task_lock"]["defined_globals"] == TASK_LOCK_GLOBALS
            and manifest["components"]["ack"]["defined_globals"] == ACK_GLOBALS
            and manifest["components"]["log"]["defined_globals"] == LOG_GLOBALS
            and manifest["components"]["log"]["runtime_imports"] == LOG_IMPORTS
            and manifest["resolved_native_dependencies"] == {"log": {"trnm_worker_journal_append_v2": "ack"}},
            "Eight-owner native manifest is not an accepted exact construction")
    for role in COMPONENTS:
        part = manifest["components"][role]
        require(part["directory"] == manifest[role + "_directory"] == str(directory / role),
                "A composed native directory changed: " + role)
        for key, name in (("archive", "owner.a"), ("linker_script", "owner_sections.ld"),
                          ("manifest", "static-owner.json")):
            require(part[key]["path"] == str(directory / role / name)
                    and identity(directory / role / name)
                    == {field: part[key][field] for field in ("bytes", "sha256")},
                    "A source-bound native artifact changed: " + role + "/" + name)
    require(identity(directory / "private-ingress-replace-flush-lock-ack2-log2-lookup2-frozen-ack.o") == manifest["partial_link"]["artifact"]
            and identity(directory / "commands/partial-link/command.json") == manifest["partial_link"]["command"]
            and identity(directory / "frozen-ack.a") == manifest["frozen_ack"]["archive"],
            "The retained actual eight-owner link proof changed")
    before = identity(path)
    observations = {}
    for role, component in COMPONENTS.items():
        observations[role] = component.inspect_consumer(path, directory / role,
            expected_needed=expected_needed, expected_runpaths=expected_runpaths)
        require(identity(path) == before == observations[role]["artifact"],
                "The actual final Worker changed during its complete native inspections")
    require(observations["private"]["exactly_one_private_context_and_cache"]
            and observations["ingress"]["exactly_one_ingress_reader_cache"]
            and observations["task_lock"]["exactly_one_task_lock_file_cache"]
            and observations["task_lock"]["original_static_archive_unchanged"]
            and observations["ack"]["exactly_one_ack_append_file_cache"]
            and observations["ack"]["ack_image_and_cache_do_not_alias_other_sections"]
            and observations["ack"]["all_complete_native_texts_compared"]
            and observations["log"]["direct_shared_native_append_reference_verified"]
            and observations["log"]["exactly_one_shared_ack_append_file_cache"]
            and observations["log"]["no_duplicate_append_image_or_cache"]
            and observations["log"]["file_caches"] == 0
            and observations["log"]["mutable_native_storage_bytes"] == 0
            and observations["log"]["shared_ack_inspection"]["native_text"] == observations["ack"]["native_text"]
            and observations["ack_lookup"]["exactly_one_ack_lookup_file_cache"]
            and observations["ack_lookup"]["ack_lookup_image_and_cache_do_not_alias_other_sections"]
            and observations["ack_lookup"]["all_complete_native_texts_compared"]
            and observations["ack_lookup"]["all_constants_and_initial_state_compared"]
            and observations["ack_lookup"]["complete_native_objects"] == len(LOOKUP_MEMBERS)
            and observations["ack_lookup"]["file_caches"] == 1
            and observations["ack_lookup"]["mutable_native_storage_bytes"] == 4096,
            "An actual native owner cache is not uniquely preserved")
    _, _, symbols, _ = elf(Path(path).read_bytes())
    gates = [row for row in symbols(".symtab")
             if row["name"] == "trnm_worker_journal_append_rust_gate_v2" and row["section"]]
    require(len(gates) == 1 and gates[0]["info"] >> 4 == 1,
            "Actual Worker must retain exactly one strong safe Ack/append cache gate")
    lookup_gates = [row for row in symbols(".symtab")
                    if row["name"] == "trnm_worker_journal_ack_lookup_rust_gate_v2" and row["section"]]
    require(len(lookup_gates) == 1 and lookup_gates[0]["info"] >> 4 == 1
            and lookup_gates[0]["value"] != gates[0]["value"],
            "Actual Worker must retain one separate safe Ack lookup cache gate")
    require(identity(path) == before, "Actual Worker changed during the Rust gate inspection")
    return {"schema": SCHEMA, "status": "PASS", "artifact": before, **observations,
            "defined_globals": manifest["defined_globals"], "public": manifest["public"],
            "native_object_count": manifest["native_object_count"],
            "replace_native_object_count": manifest["replace_native_object_count"],
            "flush_native_object_count": manifest["flush_native_object_count"],
            "task_lock_native_object_count": manifest["task_lock_native_object_count"],
            "ack_native_object_count": manifest["ack_native_object_count"],
            "log_native_object_count": manifest["log_native_object_count"],
            "ack_lookup_native_object_count": manifest["ack_lookup_native_object_count"],
            "resolved_native_dependencies": manifest["resolved_native_dependencies"],
            "one_actual_safe_ack_log_append_gate": True,
            "one_actual_safe_ack_lookup_gate": True,
            "one_actual_safe_ack_append_gate": True,
            "same_final_executable_inspected": True, "ordinary_worker_runtime_qualified_by_inspection": False,
            "private_dso_loaded": False, "ingress_dso_loaded": False, "replace_dso_loaded": False,
            "flush_dso_loaded": False, "task_lock_dso_loaded": False, "ack_dso_loaded": False, "log_dso_loaded": False,
            "ack_lookup_dso_loaded": False,
            "whole_worker_native": False, "production_activation": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = build(args.output)
    print(json.dumps({key: result[key] for key in ("schema", "status", "native_object_count", "source_unchanged")},
                     sort_keys=True))
