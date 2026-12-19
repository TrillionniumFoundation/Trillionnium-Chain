"""Compose the three explicitly versioned owners for one explicitly selected Worker image.

The private and ingress archives remain separate source-bound products. Their
section plans and exact inspectors remain separate as well. This preparation
does not mutate the old private binding or select an ordinary Worker by itself.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import argparse
import json

from hia.platform.worker_journal_ingress_snapshot_static_v1 import build as ingress
from hia.platform.worker_private_submission_static_v6 import build as private
from hia.platform.worker_journal_replace_static_v2 import build as replacement
from hia.platform.worker_journal_ingress_snapshot_v3.contract import require
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
identity, save = ingress.identity, ingress.save
SCHEMA = "trnm.worker-private-ingress-replace-native-composition.v2"
RUST_NEEDED = ("libgcc_s.so.1", "libc.so.6", "ld-linux-x86-64.so.2")


def sources():
    names = set(ingress.sources()) | set(private.sources()) | set(replacement.sources())
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    return {name: identity(ROOT / name) for name in sorted(names)}


def _component(directory, manifest):
    directory = Path(directory)
    return {"directory": str(directory), "archive": {"path": str(directory / "owner.a"),
                                                      **identity(directory / "owner.a")},
            "linker_script": {"path": str(directory / "owner_sections.ld"),
                              **identity(directory / "owner_sections.ld")},
            "manifest": {"path": str(directory / "static-owner.json"),
                         **identity(directory / "static-owner.json")},
            "defined_globals": manifest["defined_globals"],
            "public": manifest["public"], "runtime_imports": manifest["runtime_imports"]}


def build(output):
    """Return a manifest of freshly built private/ingress components and link proof."""
    out = Path(output).resolve()
    require(not out.is_relative_to(ROOT), "Keep composed native output outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(out / "source-before.json", before)
    result = {"schema": SCHEMA, "status": "FAIL", "production_activation": False,
              "ordinary_worker_selected": False, "ordinary_worker_runtime_accepted": False,
              "whole_worker_native": False, "retirement_accepted": False,
              "original_private_binding_replaced": False, "original_ingress_v3_changed": False}
    try:
        private_archive, private_manifest = private.build(out / "private")
        ingress_archive, ingress_manifest = ingress.build(out / "ingress")
        replace_archive, replace_manifest = replacement.build(out / "replace")
        require(private_manifest["status"] == ingress_manifest["status"] == replace_manifest["status"] == "PASS",
                "A composed native component failed its own exact construction")
        private_globals = set(private_manifest["defined_globals"])
        ingress_globals = set(ingress_manifest["defined_globals"])
        replace_globals = set(replace_manifest["defined_globals"])
        replace_objects = len(replace_manifest["members"])
        require(replace_objects > 0 and replace_globals
                and len(replace_globals) == len(replace_manifest["defined_globals"])
                and not replace_globals & (private_globals | ingress_globals),
                "Replacement namespace collides or omits actual members")
        require(len(private_globals) == 43 and len(ingress_globals) == 17
                and not private_globals & ingress_globals,
                "The complete private/ingress native namespaces collide")
        ack_manifest_path = private.ACK_BOUNDARY / "ack_append_source.json"
        ack_manifest = json.loads(ack_manifest_path.read_bytes())
        ack_archive = out / "frozen-ack.a"
        ack_archive.write_bytes(bytes.fromhex((private.ACK_BOUNDARY / "ack_append_selfhost.hex").read_text()))
        require(identity(ack_archive) == ack_manifest["archive"], "Frozen Ack archive identity changed")
        ack_globals = set(ack_manifest["defined_globals"])
        require(not (private_globals | ingress_globals | replace_globals) & ack_globals,
                "A composed owner collides with the actual frozen Ack namespace")
        partial = out / "private-ingress-replace-ack.o"
        ingress.command(out / "commands/partial-link",
                        [ingress.TOOLS["ld"], "-r", "--whole-archive", private_archive,
                         ingress_archive, replace_archive, ack_archive, "--no-whole-archive", "-o", partial])
        header, _, symbols, _ = elf(partial.read_bytes())
        require(header[1] == 1, "Actual composed partial link did not produce ET_REL")
        table = symbols(".symtab")
        definitions = Counter(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
        expected_globals = private_globals | ingress_globals | replace_globals | ack_globals
        require(set(definitions) == expected_globals and all(count == 1 for count in definitions.values())
                and not any(row["info"] >> 4 == 2 for row in table),
                "Actual composed partial link changed the complete strong-global roster")
        undefined = sorted({row["name"] for row in table if row["name"] and not row["section"]})
        expected_imports = sorted((set(private_manifest["runtime_imports"])
                                   | set(ingress_manifest["runtime_imports"])
                                   | set(replace_manifest["runtime_imports"])
                                   | set(ack_manifest["runtime_imports"])) - expected_globals)
        require(undefined == expected_imports, "Actual composed partial link changed platform imports")
        components = {"private": _component(out / "private", private_manifest),
                      "ingress": _component(out / "ingress", ingress_manifest),
                      "replace": _component(out / "replace", replace_manifest)}
        result.update(status="PASS", source_inputs=before,
                      private_directory=str(out / "private"), ingress_directory=str(out / "ingress"),
                      replace_directory=str(out / "replace"),
                      components=components,
                      defined_globals=sorted(private_globals | ingress_globals | replace_globals),
                      public=sorted(set(private_manifest["public"]) | set(ingress_manifest["public"])
                                    | set(replace_manifest["public"])),
                      runtime_imports=sorted(set(private_manifest["runtime_imports"])
                                             | set(ingress_manifest["runtime_imports"])
                                             | set(replace_manifest["runtime_imports"])),
                      native_object_count=25 + replace_objects, private_native_object_count=19,
                      ingress_native_object_count=6, replace_native_object_count=replace_objects,
                      partial_link={"artifact": identity(partial), "defined_globals": sorted(definitions),
                                    "runtime_imports": undefined,
                                    "command": identity(out / "commands/partial-link/command.json")},
                      frozen_ack={"archive": identity(ack_archive),
                                  "manifest": identity(ack_manifest_path),
                                  "defined_globals": sorted(ack_globals)},
                      exact_native_namespaces_disjoint=True,
                      private_and_ingress_archives_remain_separate=True,
                      private_and_ingress_section_plans_remain_separate=True,
                      original_private_archive_unchanged=True,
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
            "Current composed native construction was not accepted")
    return result


def inspect_consumer(path, directory, *, expected_needed=RUST_NEEDED, expected_runpaths=()):
    """Apply all three complete native inspections to exactly the same final Worker."""
    directory = Path(directory)
    manifest = json.loads((directory / "composition.json").read_bytes())
    require(manifest["schema"] == SCHEMA and manifest["status"] == "PASS"
            and manifest["source_unchanged"] and manifest["replace_native_object_count"] > 0
            and manifest["native_object_count"] == 25 + manifest["replace_native_object_count"]
            and manifest["private_native_object_count"] == 19
            and manifest["ingress_native_object_count"] == 6,
            "Composed owner manifest is not an accepted exact construction")
    for kind in ("private", "ingress", "replace"):
        part = manifest["components"][kind]
        for key, relative in (("archive", "owner.a"), ("linker_script", "owner_sections.ld"),
                              ("manifest", "static-owner.json")):
            expected = {field: part[key][field] for field in ("bytes", "sha256")}
            require(identity(directory / kind / relative) == expected,
                    "A source-bound composed native artifact changed: " + kind + "/" + relative)
    require(identity(directory / "private-ingress-replace-ack.o") == manifest["partial_link"]["artifact"]
            and identity(directory / "commands/partial-link/command.json") == manifest["partial_link"]["command"]
            and identity(directory / "frozen-ack.a") == manifest["frozen_ack"]["archive"],
            "The retained actual composed link proof changed")
    binary_before = identity(path)
    private_result = private.inspect_consumer(path, directory / "private",
                                             expected_needed=expected_needed, expected_runpaths=expected_runpaths)
    ingress_result = ingress.inspect_consumer(path, directory / "ingress",
                                             expected_needed=expected_needed, expected_runpaths=expected_runpaths)
    replace_result = replacement.inspect_consumer(path, directory / "replace",
        expected_needed=expected_needed, expected_runpaths=expected_runpaths)
    require(identity(path) == binary_before == private_result["artifact"] == ingress_result["artifact"]
            == replace_result["artifact"],
            "The final Worker changed between its three complete native inspections")
    require(private_result["exactly_one_private_context_and_cache"]
            and ingress_result["exactly_one_ingress_reader_cache"],
            "A composed owner cache is not uniquely preserved")
    return {"schema": SCHEMA, "status": "PASS", "artifact": binary_before,
            "private": private_result, "ingress": ingress_result, "replace": replace_result,
            "defined_globals": manifest["defined_globals"], "public": manifest["public"],
            "native_object_count": manifest["native_object_count"],
            "replace_native_object_count": manifest["replace_native_object_count"],
            "same_final_executable_inspected": True,
            "private_dso_loaded": False, "ingress_dso_loaded": False, "replace_dso_loaded": False,
            "ordinary_worker_runtime_qualified_by_inspection": False,
            "whole_worker_native": False, "production_activation": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = build(args.output)
    print(json.dumps({key: receipt[key] for key in ("schema", "status", "private_directory",
                     "ingress_directory", "native_object_count", "source_unchanged")}, sort_keys=True))
