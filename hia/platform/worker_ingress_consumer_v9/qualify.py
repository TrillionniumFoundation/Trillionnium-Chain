"""Qualify the actual Worker with private, read, CAS, pure flush, task-lock, Ack, Log and Ack lookup owners and measured persisted Ack values."""
from __future__ import annotations

from pathlib import Path
import argparse
import json
import sys
import traceback

from hia.platform.worker_private_main_split_v2.commands import Commands
from hia.platform.worker_private_consumer_v3_qualification import checkout
from . import contract as c, transform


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
                   branch="feature/chain-private-ingress-replace-flush-lock-ack-log-lookup-persisted-values-v9-qualified")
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
        "test(worker): select measured HIA persisted Ack values with the complete native owners"], cwd=root)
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


def qualify(output, target):
    c.require(Path.cwd().resolve() == c.ROOT, "Run from the actual clean producer root")
    output, target = Path(output).resolve(), Path(target).resolve()
    c.require(not output.exists() and not target.exists()
              and not any(path.is_relative_to(c.ROOT) for path in (output, target))
              and not output.is_relative_to(target) and not target.is_relative_to(output),
              "Use fresh independent output and Cargo target directories outside the source")
    output.mkdir(parents=True)
    target.mkdir(parents=True)
    result = {"schema": c.SCHEMA, "status": "FAIL", "full_worker_accepted": False,
              "production_activation": False, "whole_worker_native": False,
              "whole_chain_native": False, "rust_packages_retired": 0,
              "original_qualifiers_modified": False, "old_failures_relabelled": False}
    before = reference = candidate = native_before = commands = None
    native = output / "package/native"
    try:
        before = c.capture(c.ROOT, "reference")
        c.save(output / "producer-before.json", before)
        commands = Commands(output / "commands", c.ROOT, before["sources"])
        result["qualifier_sources"] = before["qualifier_sources"]
        result["original_worker_binding"] = c.original.bind_original_worker(c.ROOT)
        result["frozen_private_source_admission"] = c.original.reference_admission(c.ROOT)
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
            "hia.platform.worker_ingress_consumer_v9.package", "--output", output / "package"],
            cwd=c.ROOT, timeout=900, env=c.original.qualification_environment())
        package = c.original.original.unique_json((output / "package/manifest.json").read_bytes())
        c.require(package["schema"] == c.PACKAGE_SCHEMA
                  and package["profile"] == transform.PROFILE_VALUE
                  and package["feature"] == transform.FEATURE
                  and set(package["archives"]) == set(package["scripts"]) == set(c.ROLES)
                  and package["native"]["status"] == "PASS", "Fresh composed package was not accepted")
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
        result["candidate_admission"] = c.effective_admission(candidate_root, "candidate")
        phases = {}
        for role, root in (("reference", reference_root), ("candidate", candidate_root)):
            phase_output = output / (role + "-worker")
            process = commands.run(role + "-complete-worker-phase", [sys.executable, "-B", "-m",
                "hia.platform.worker_ingress_consumer_v9.worker", "--output", phase_output,
                "--target-dir", target, "--role", role, "--native", native], cwd=root,
                env=c.original.qualification_environment(), timeout=3600,
                succeeds=False, keep_timeout=True)
            receipt = phase_output / "result.json"
            if receipt.is_file():
                phase = c.original.original.unique_json(receipt.read_bytes())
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
        if commands is not None:
            result["commands"] = commands.records
        c.save(output / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-dir", required=True, type=Path)
    args = parser.parse_args()
    result = qualify(args.output, args.target_dir)
    print(json.dumps({name: result[name] for name in ("schema", "status", "full_worker_accepted")}, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)
