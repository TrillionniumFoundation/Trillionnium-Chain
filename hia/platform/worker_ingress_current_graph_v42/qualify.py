"""Qualify current Worker sources with unchanged owners built in a genuine frozen donor."""
from __future__ import annotations

from pathlib import Path
import argparse
import json
import re
import sys
import traceback

from hia.platform.worker_private_main_split_v2.commands import Commands
from hia.platform.worker_private_consumer_v3_qualification import checkout
from . import contract as c
from .package import all_files
from hia.platform.worker_ingress_consumer_v9 import transform


def native_inputs(directory):
    directory = Path(directory)
    paths = sorted(path.relative_to(directory).as_posix() for path in directory.rglob("*")
                   if path.is_file())
    c.require(paths and "composition.json" in paths, "Native artifact interval is empty")
    return {name: c.identity(c.read(directory, name)) for name in paths}


def materialize(commands, reference, output, package_directory):
    root = Path(output) / "candidate-checkout"
    reference_root = Path(reference["context"]["root"])
    parent = reference["context"]["head"]
    checkout.clone(commands, reference_root, root, parent,
                   branch="feature/chain-worker-current-v42-qualified")
    proof = transform.materialize(reference_root, root, package_directory)
    paths = sorted(set(proof["candidate_sources"]) | set(proof["artifacts"]))
    c.require(proof["schema"] == transform.SCHEMA
              and len(proof["candidate_sources"]) == transform.SOURCE_COUNT
              and len(proof["artifacts"]) == len(transform.ARTIFACT_NAMES)
              and len(paths) == transform.CHANGE_COUNT and len(transform.ORIGINALS) == 7
              and set(proof["inverse"]) == set(transform.ORIGINALS), "Unexpected composed Worker change roster")
    c.save(Path(output) / "materialization.json", proof)
    commands.run("candidate-stage-exact-sources", ["git", "add", "--", *paths], cwd=root)
    commands.run("candidate-staged-preflight", ["bash", "scripts/project-preflight.sh", "--staged"],
                 cwd=root, timeout=30)
    commands.run("candidate-staged-byte-check", ["git", "diff", "--cached", "--check"], cwd=root)
    commands.run("candidate-real-commit", ["git", "-c", "user.name=Codex",
        "-c", "user.email=codex@openai.com", "commit", "-s", "-m",
        "test(worker): select complete unchanged native owners with current graph admission"], cwd=root)
    captured = c.capture(root, "candidate")
    actual_parent = c.original.snapshot.git(root, "show", "-s", "--format=%P", "HEAD").decode().strip()
    c.require(actual_parent == parent, "Composed candidate is not a real direct child of the reference")
    diff = c.original.snapshot.git(root, "diff", "--name-only", parent, "HEAD").decode().splitlines()
    c.require(sorted(diff) == paths, "Complete candidate Git-tree difference changed")
    statuses = c.original.snapshot.git(root, "diff", "--name-status", parent, "HEAD").decode().splitlines()
    expected = [("M" if name in transform.ORIGINALS else "A") + "\t" + name for name in paths]
    c.require(statuses == expected, "Candidate is not seven exact modifications and thirty-six additions")
    modes = c.original.snapshot.git(root, "ls-files", "--stage", "--", *paths).decode().splitlines()
    c.require(len(modes) == len(paths) and all(row.startswith("100644 ") for row in modes),
              "Candidate changed a selected source or artifact mode")
    c.require(transform.admit(reference_root, root) == proof["candidate_sources"],
              "Real candidate changed after materialization")
    c.save(Path(output) / "candidate-before.json", captured)
    bundle = Path(output) / "actual-candidate.bundle"
    commands.run("candidate-genuine-bundle", ["git", "bundle", "create", bundle, parent + "..HEAD"], cwd=root)
    commands.run("candidate-bundle-verify", ["git", "bundle", "verify", bundle], cwd=root)
    return root, captured, proof


def qualify(output, target, donor, expected_head):
    c.require(Path.cwd().resolve() == c.ROOT, "Run from the actual clean producer root")
    output, target, donor = (Path(value).resolve() for value in (output, target, donor))
    c.require(re.fullmatch(r"[0-9a-f]{40}", expected_head) and donor.is_dir()
              and donor != c.ROOT and not donor.is_relative_to(c.ROOT)
              and not c.ROOT.is_relative_to(donor), "Use an exact producer and genuine separate donor")
    c.require(not output.exists() and not target.exists()
              and not any(path.is_relative_to(root) or root.is_relative_to(path)
                          for path in (output, target) for root in (c.ROOT, donor))
              and not output.is_relative_to(target) and not target.is_relative_to(output),
              "Use fresh independent output and Cargo target directories outside the source")
    output.mkdir(parents=True)
    target.mkdir(parents=True)
    result = {"schema": c.SCHEMA, "status": "FAIL", "full_worker_accepted": False,
              "production_activation": False, "whole_worker_native": False,
              "whole_chain_native": False, "rust_packages_retired": 0,
              "original_qualifiers_modified": False, "old_failures_relabelled": False,
              "expected_head": expected_head, "hia_donor_commit": c.DONOR,
              "producer_graph_replaced": False, "old_results_reused": False,
              "original_graph_pin_relabelled_as_current": False}
    before = reference = candidate = native_before = commands = None
    admission = donor_before = core_before = tools_before = package_before = None
    native = output / "package/frozen-package/native"
    try:
        before = c.capture(c.ROOT, "reference")
        c.require(before["context"]["head"] == expected_head, "Actual producer differs from expected commit")
        c.save(output / "producer-before.json", before)
        commands = Commands(output / "commands", c.ROOT, before["sources"])
        result["qualifier_sources"] = before["qualifier_sources"]
        result["original_worker_binding"] = c.original.bind_original_worker(c.ROOT)
        admission = c.reference_admission(c.ROOT, donor)
        c.require(admission["current_snapshot"] == before, "Actual producer changed during admission")
        donor_before = admission["donor_snapshot"]
        c.save(output / "donor-before.json", donor_before)
        result["frozen_private_source_admission"] = admission["frozen_private_admission"]
        result["graph_relation"] = admission["graph_relation"]
        core_before = c.graph_core(c.ROOT, before, admission["graph_relation"])
        c.save(output / "include-admission-before.json", core_before)
        tools_before = c.exact_tools()
        c.save(output / "tools-before.json", tools_before)
        additions = c.additions(c.ROOT)
        reference_root = output / "reference-checkout"
        checkout.clone(commands, c.ROOT, reference_root, before["context"]["head"])
        reference = c.capture(reference_root, "reference")
        c.require(reference["sources"] == before["sources"]
                  and reference["git_bindings"] == before["git_bindings"],
                  "Fresh reference source differs from the actual producer")
        c.save(output / "reference-before.json", reference)
        result["actual_reference"] = reference["context"]
        commands.run("fresh-persisted-value-package", [sys.executable, "-B", "-m",
            "hia.platform.worker_ingress_current_graph_v42.package", "--output", output / "package",
            "--donor", donor, "--expected-head", expected_head],
            cwd=c.ROOT, timeout=900, env=c.original.qualification_environment())
        package = c.graph.read(output / "package/manifest.json")
        c.require(package["schema"] == c.PACKAGE_SCHEMA
                  and package["profile"] == transform.PROFILE_VALUE
                  and package["feature"] == transform.FEATURE
                  and set(package["archives"]) == set(package["scripts"]) == set(c.ROLES)
                  and package["native"]["status"] == "PASS", "Fresh composed package was not accepted")
        package_result = c.graph.read(output / "package/result.json")
        c.require(package["producer"] == before["context"]
                  and package["donor"] == donor_before["context"]
                  and package["graph_relation"] == admission["graph_relation"]
                  and package["graph_core"] == core_before
                  and package_result["status"] == "PASS"
                  and package_result["source_unchanged"] is True,
                  "Actual new/frozen package source domains differ")
        package_before = all_files(output / "package")
        c.save(output / "package-before.json", package_before)
        roster = c.native_roster(package["native"])
        native_before = native_inputs(native)
        c.save(output / "native-before.json", native_before)
        result["native_package"] = {"manifest": c.identity((output / "package/manifest.json").read_bytes()),
                                    "objects": roster["native_objects"],
                                    "native_globals": roster["native_globals"],
                                    "native_roster": roster,
                                    "original_private_binding_changed": False}
        candidate_root, candidate, proof = materialize(commands, reference, output, output / "package")
        result["actual_candidate"] = candidate["context"]
        result["candidate_source_contract"] = proof
        result["candidate_admission"] = c.effective_admission(candidate_root, "candidate", donor)
        phases = {}
        for role, root in (("reference", reference_root), ("candidate", candidate_root)):
            phase_output = output / (role + "-worker")
            process = commands.run(role + "-complete-worker-phase", [sys.executable, "-B", "-m",
                "hia.platform.worker_ingress_current_graph_v42.worker", "--output", phase_output,
                "--target-dir", target, "--role", role, "--native", native, "--donor", donor], cwd=root,
                env=c.original.qualification_environment(), timeout=3600,
                succeeds=False, keep_timeout=True)
            receipt = phase_output / "result.json"
            if receipt.is_file():
                phase = c.graph.read(receipt)
                domain = reference if role == "reference" else candidate
                c.require(phase.get("schema") == c.SCHEMA and phase.get("role") == role
                          and phase.get("actual_context") == domain["context"]
                          and phase.get("qualifier_sources") == before["qualifier_sources"],
                          "Worker phase receipt belongs to another actual source domain")
            else:
                phase = {"status": "FAIL", "failure": "No complete Worker phase receipt"}
            observed = commands.records[-1]
            if observed["timed_out"] or process.returncode not in (0, 1):
                phase.update(status="FAIL", phase_process_failure={
                    "exit_code": process.returncode, "timed_out": observed["timed_out"]})
            if process.returncode == 1 and phase.get("status") == "PASS":
                phase.update(status="FAIL", phase_process_failure="Nonzero phase with PASS receipt")
            phases[role] = phase
            c.save(output / "worker-phases.json", phases)
        result["actual_worker_phases"] = phases
        if all(set(phase.get("suites", {})) == set(c.SUITES) for phase in phases.values()):
            result["comparison"] = c.compare(phases["reference"], phases["candidate"], additions)
            result["full_worker_accepted"] = result["comparison"]["full_worker_accepted"]
        result["status"] = "PASS" if result["full_worker_accepted"] else "FAIL"
        if result["status"] != "PASS":
            result["failure"] = "An original/selected Worker gate failed or did not execute completely."
    except Exception as error:
        result.update(status="FAIL", full_worker_accepted=False, failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        try:
            if before is not None:
                after = c.capture(c.ROOT, "reference")
                c.save(output / "producer-after.json", after)
                c.require(before == after, "Producer source changed during the complete gate")
            for role, prior in (("reference", reference), ("candidate", candidate)):
                if prior is not None:
                    after = c.capture(Path(prior["context"]["root"]), role)
                    c.save(output / (role + "-after.json"), after)
                    c.require(prior == after, "Actual Worker source changed: " + role)
            if native_before is not None:
                after = native_inputs(native)
                c.save(output / "native-after.json", after)
                c.require(native_before == after, "Actual native owner artifacts changed")
            result["all_actual_source_domains_unchanged"] = all(
                value is not None for value in (before, reference, candidate, native_before))
        except Exception as error:
            result.update(status="FAIL", full_worker_accepted=False,
                          all_actual_source_domains_unchanged=False, source_failure=repr(error))
        try:
            if admission is not None:
                after_admission = c.reference_admission(c.ROOT, donor)
                c.save(output / "donor-after.json", after_admission["donor_snapshot"])
                c.require(after_admission == admission, "Actual current/frozen source admission changed")
            if core_before is not None:
                after_core = c.graph_core(c.ROOT, before, admission["graph_relation"])
                c.save(output / "include-admission-after.json", after_core)
                c.require(after_core == core_before, "Original current include admission changed")
            if tools_before is not None:
                after_tools = c.exact_tools()
                c.save(output / "tools-after.json", after_tools)
                c.require(after_tools == tools_before, "Actual compiler/Rust/toolchain changed")
            if package_before is not None:
                after_package = all_files(output / "package")
                c.save(output / "package-after.json", after_package)
                c.require(after_package == package_before, "Actual complete new/frozen package changed")
            complete = all(value is not None for value in
                           (admission, donor_before, core_before, tools_before, package_before))
            result["current_graph_donor_tool_package_intervals_verified"] = complete
            c.require(complete or result["status"] != "PASS", "An exact-domain interval was not executed")
        except Exception as error:
            result.update(status="FAIL", full_worker_accepted=False,
                          all_actual_source_domains_unchanged=False,
                          current_graph_donor_tool_package_intervals_verified=False,
                          current_graph_source_failure=repr(error),
                          current_graph_failure_traceback=traceback.format_exc())
        if commands is not None:
            result["commands"] = commands.records
        c.save(output / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-dir", required=True, type=Path)
    parser.add_argument("--donor", required=True, type=Path)
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    result = qualify(args.output, args.target_dir, args.donor, args.expected_head)
    print(json.dumps({name: result[name] for name in ("schema", "status", "full_worker_accepted")}, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)
