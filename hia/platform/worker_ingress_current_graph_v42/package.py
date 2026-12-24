"""Build unchanged frozen native owners and bind a current-graph package."""
from pathlib import Path
import argparse
import sys
import traceback

from hia.platform.worker_private_main_split_v2.commands import Commands
from hia.platform.worker_ingress_consumer_v9 import package as legacy_package
from hia.platform.worker_ingress_consumer_v9 import transform
from . import contract as c


def all_files(directory):
    directory = Path(directory).resolve(strict=True)
    paths = sorted(path for path in directory.rglob("*") if path.is_file())
    c.require(paths and not any(path.is_symlink() for path in directory.rglob("*")),
              "Artifact interval is empty or contains a symlink")
    return {path.relative_to(directory).as_posix(): c.graph.identity(path) for path in paths}


def package(output, donor, expected_head):
    output, donor = Path(output).resolve(), Path(donor).resolve(strict=True)
    c.require(Path.cwd().resolve() == c.ROOT and not output.exists()
              and not any(output.is_relative_to(path) or path.is_relative_to(output)
                          for path in (c.ROOT, donor)),
              "Use fresh package evidence outside both genuine source checkouts")
    output.mkdir(parents=True)
    result = {"schema": c.PACKAGE_SCHEMA, "status": "FAIL",
              "source_unchanged": False, "ordinary_worker_runtime_accepted": False,
              "production_activation": False, "whole_worker_native": False,
              "whole_chain_native": False, "retirement_accepted": False,
              "legacy_package_modified": False, "producer_graph_replaced": False,
              "old_source_pair_results_reused": False}
    admission = core = frozen_interval = commands = None
    try:
        admission = c.reference_admission(c.ROOT, donor)
        c.require(admission["actual_context"]["head"] == expected_head,
                  "The actual package producer is not the required commit")
        before = admission["current_snapshot"]
        c.save(output / "producer-before.json", before)
        c.save(output / "donor-before.json", admission["donor_snapshot"])
        core = c.graph_core(c.ROOT, before, admission["graph_relation"])
        c.save(output / "include-admission-before.json", core)
        commands = Commands(output / "commands", c.ROOT, before["sources"])
        frozen_directory = output / "frozen-package"
        commands.run("unchanged-frozen-native-package",
                     [sys.executable, "-B", "-m",
                      "hia.platform.worker_ingress_consumer_v9.package",
                      "--output", frozen_directory],
                     cwd=donor, env=c.original.qualification_environment(), timeout=900)
        frozen = c.graph.read(frozen_directory / "manifest.json")
        frozen_result = c.graph.read(frozen_directory / "result.json")
        c.require(frozen["schema"] == c.retained.PACKAGE_SCHEMA
                  and frozen["profile"] == transform.PROFILE_VALUE
                  and frozen["feature"] == transform.FEATURE
                  and frozen_result["status"] == "PASS"
                  and frozen_result["source_unchanged"] is True,
                  "The unchanged package did not pass in its actual frozen donor")
        c.require(frozen["frozen_private_admission"] == admission["frozen_private_admission"],
                  "Fresh native construction changed its real legacy admission")
        c.native_roster(frozen["native"])
        frozen_interval = all_files(frozen_directory)
        c.save(output / "frozen-package-before.json", frozen_interval)
        for name, wanted in frozen["sources"].items():
            c.require(admission["donor_snapshot"]["sources"].get(name) == wanted,
                      "Fresh frozen package consumed a foreign source: " + name)
        for name, wanted in frozen["native"]["source_inputs"].items():
            c.require(admission["donor_snapshot"]["sources"].get(name) == wanted,
                      "Fresh native component consumed a foreign source: " + name)

        actual_sources = c.package_sources(admission, core)
        effective = {name: c.identity(raw) for name, raw in transform.preview(c.ROOT).items()}
        c.require(effective == frozen["candidate_sources"],
                  "The unchanged transform produced different selected Worker bytes")
        # Keep the complete original package and its graph pin byte-for-byte.
        # This separately named manifest records the actual current source map.
        manifest = dict(frozen)
        manifest.update(
            schema=c.PACKAGE_SCHEMA,
            sources=actual_sources,
            historical_sources=admission["historical_sources"],
            donor_source_catalogue=admission["donor_source_catalogue"],
            candidate_sources=effective,
            overwritten_reference_sources={name: actual_sources[name]
                                           for name in transform.ORIGINALS},
            producer=admission["actual_context"],
            donor=admission["donor_snapshot"]["context"],
            graph_relation=admission["graph_relation"],
            current_v42_producer_graph=admission["current_v42_producer_graph"],
            graph_core=core,
            frozen_package_manifest=c.graph.identity(frozen_directory / "manifest.json"),
            frozen_package_result=c.graph.identity(frozen_directory / "result.json"),
            frozen_native_source_inputs=frozen["native"]["source_inputs"],
            source_domain_policy={
                "reference": "Actual committed current producer; its component graph is retained.",
                "donor": "Genuine fixed donor; the unchanged original graph admission and package execute here.",
                "candidate": "The unchanged 23-source transform, seven originals recovered exactly, with 43 real Git changes.",
                "native": "Every freshly emitted object and native source input remains bound to its actual donor.",
                "binding": "Actual generated binding is covered by the final candidate Git/source interval.",
                "binding_self_hash_claimed": False,
            },
            new_graph_is_a_frozen_graph=False,
            original_private_binding_replaced=False,
            old_package_relabelled_as_new=False,
            graph_core_is_native_qualification=False,
        )
        for name in transform.ARTIFACT_NAMES:
            filename = Path(name).name
            if filename in ("manifest.json", "binding.rs"):
                continue
            raw = c.read(frozen_directory, filename)
            role = filename.split(".")[0]
            expected = (frozen["archives"][role]["hex"] if filename.endswith(".hex")
                        else {key: frozen["scripts"][role][key] for key in ("bytes", "sha256")})
            c.require(c.identity(raw) == expected, "A real frozen native artifact changed")
            (output / filename).write_bytes(raw)
        c.save(output / "manifest.json", manifest)
        raw_manifest = c.read(output, "manifest.json")
        c.require(c.graph.read(output / "manifest.json") == manifest,
                  "The new source-domain manifest readback differs")
        binding = legacy_package.binding(manifest, raw_manifest)
        (output / "binding.rs").write_bytes(binding)
        c.require(c.read(output, "binding.rs") == binding,
                  "The unchanged binding generator readback differs")
        artifacts = {name: c.identity(c.read(output, Path(name).name))
                     for name in transform.ARTIFACT_NAMES}
        c.require(len(artifacts) == len(transform.ARTIFACT_NAMES),
                  "The original complete artifact roster differs")
        result.update(status="PASS", expected_head=expected_head,
                      producer=admission["actual_context"], donor=admission["donor_context"],
                      manifest=c.identity(raw_manifest), artifacts=artifacts,
                      native_objects=49, native_globals=116,
                      native_directory=str(frozen_directory / "native"),
                      unchanged_transform_sources=len(effective),
                      graph_core_admission=core)
    except BaseException as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        failures = {}
        if admission is not None:
            try:
                after = c.reference_admission(c.ROOT, donor)
                c.save(output / "producer-after.json", after["current_snapshot"])
                c.save(output / "donor-after.json", after["donor_snapshot"])
                c.require(after == admission, "Actual current or historical sources changed")
                result["source_unchanged"] = True
                if core is not None:
                    after_core = c.graph_core(c.ROOT, after["current_snapshot"], after["graph_relation"])
                    c.save(output / "include-admission-after.json", after_core)
                    c.require(after_core == core, "The current original-parser closure changed")
                if frozen_interval is not None:
                    after_native = all_files(output / "frozen-package")
                    c.save(output / "frozen-package-after.json", after_native)
                    c.require(after_native == frozen_interval, "The real frozen package changed")
            except BaseException as error:
                failures["source-and-native-interval"] = {"error": repr(error), "traceback": traceback.format_exc()}
        if failures or not result["source_unchanged"]:
            result["status"] = "FAIL"
            result["final_failures"] = failures
        if commands is not None:
            c.save(output / "commands.json", commands.records)
        c.save(output / "result.json", result)
    c.require(result["status"] == "PASS", "Current-graph package was not accepted")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--donor", required=True, type=Path)
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    result = package(args.output, args.donor, args.expected_head)
    print(c.graph.canonical_json({key: result[key] for key in
                                 ("status", "expected_head", "native_objects", "native_globals")}).decode())


if __name__ == "__main__":
    main()
