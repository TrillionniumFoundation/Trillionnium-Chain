"""Compile and execute the real default Worker in one actual source domain."""
import argparse
import json
import os
from pathlib import Path
import shutil
import traceback

from hia.tests import check_worker_task_lock_consumer as retained
from hia.tests.test_worker_commitment_hash import registry_inputs
from hia.platform.worker_private_automatic_submission_v2.static_owner import PUBLIC
from . import contract as c
from .commands import Commands

COUNTS = {"trnm-worker-agent": 390, "flush_bounded_runtime": 5, "private_submit_stdio": 5}


def inspect(binary):
    result = retained.inspect_image(binary, None, False)
    _, _, symbols, _ = retained.elf(binary.read_bytes())
    defined = {row["name"] for row in symbols(".symtab") if row["section"]}
    c.require(not set(PUBLIC) & defined, "Default Worker unexpectedly links the private native owner")
    result["private_owner_exports"] = []
    return result


def qualify(output, target, role):
    c.require(Path.cwd().resolve() == c.ROOT == retained.ROOT,
              "Run the Worker phase in its actual checkout; no ROOT override is admitted")
    output, target = Path(output).resolve(), Path(target).resolve()
    c.require(not output.exists() and not output.is_relative_to(c.ROOT)
              and not target.is_relative_to(c.ROOT), "Use separate actual Worker evidence and target paths")
    output.mkdir(parents=True)
    target.mkdir(parents=True, exist_ok=True)
    before = c.capture(c.ROOT, role)
    commands = Commands(output / "commands", c.ROOT, before["sources"])
    result = {"schema": "trnm.worker-private-split-default-worker.v2", "status": "FAIL",
              "role": role, "actual_context": before["context"], "native_selection": False,
              "runtime_error_poisoning_equivalence": False, "ptrace_invoked": False}
    metadata = registry_before = None
    try:
        cargo, env, runtime = retained.fixed_toolchain(commands)
        env = {key: value for key, value in env.items()
               if not (key.startswith("TRNM_") and key.endswith("_PROFILE"))}
        c.require(not any(key.startswith("TRNM_") and key.endswith("_PROFILE") for key in env),
                  "Default Worker unexpectedly selected a native profile")
        temporary = output / "tmp"
        temporary.mkdir()
        runtime["TMPDIR"] = str(temporary)
        if role == "reference":
            result["original_source_binding"] = retained.original_sources(commands)
            c.original.historical(c.ROOT)
        else:
            result["inverse"] = c.inverse(c.read_source(c.ROOT, c.MAIN), c.read_source(c.ROOT, c.ENTRY),
                                           c.read_source(c.ROOT, c.original.RETAINED))
        lock = (retained.WORKSPACE / "Cargo.lock").read_bytes()
        raw = commands.run("locked-workspace-metadata", [cargo, "metadata", "--locked", "--offline",
            "--format-version=1", "--manifest-path", retained.WORKSPACE / "Cargo.toml"],
            env=env, cwd=retained.WORKSPACE).stdout
        metadata = json.loads(raw)
        c.require(metadata["workspace_root"] == str(retained.WORKSPACE)
                  and len(metadata["workspace_members"]) == 28, "Actual locked workspace graph differs")
        registry = output / "registry"
        registry.mkdir()
        registry_before = registry_inputs(metadata, lock, registry)
        c.save(output / "registry-before.json", registry_before)
        bins, _ = retained.built_artifacts(commands, cargo, target, env, "default")
        worker = bins["trnm-worker-agent"]
        artifacts = output / "artifacts"
        artifacts.mkdir()
        dev = inspect(worker)
        shutil.copyfile(worker, artifacts / "worker-dev")
        tests, _ = retained.built_artifacts(commands, cargo, target, env, "default", tests=True)
        worker_before = retained.identity(worker)
        test_cli = inspect(worker)
        shutil.copyfile(worker, artifacts / "worker-test-profile")
        suites = {}
        for name in retained.SUITES:
            binary = tests[name]
            binary_before = retained.identity(binary)
            inspected = inspect(binary)
            roster = retained.test_roster(commands, role + "-" + name, binary, runtime)
            c.require(len(roster) == COUNTS[name], "The complete default Worker roster changed: " + name)
            execution = retained.execute_suite(commands, role + "-" + name, binary, runtime, roster)
            c.require(retained.identity(binary) == binary_before and retained.identity(worker) == worker_before,
                      "Actual Worker executable changed during its complete test execution")
            shutil.copyfile(binary, artifacts / name)
            suites[name] = {"roster": roster, "execution": execution, "inspection": inspected}
            c.save(output / "suites.json", suites)
        result.update({"worker_dev": dev, "worker_test_profile": test_cli, "suites": suites,
                       "all_rosters_executed": all(row["execution"]["complete_roster_executed"]
                                                   for row in suites.values())})
        suites_passed = all(row["execution"]["status"] == "PASS" for row in suites.values())
        commands.run("workspace-rustfmt", [cargo, "fmt", "--all", "--check"], env=env, cwd=retained.WORKSPACE)
        commands.run("strict-default-worker-clippy", [cargo, "clippy", "--locked", "--offline",
            "--manifest-path", retained.WORKSPACE / "Cargo.toml", "-p", "trnm-worker-agent",
            "--all-targets", "--target-dir", target, "--", "-D", "warnings"], env=env, cwd=retained.WORKSPACE)
        if role == "candidate":
            selected = dict(env, **{retained.PROFILE: "selfhost"})
            refused = commands.run("unchanged-native-profile-refuses-actual-split",
                retained.cargo_argv(cargo, target, "selfhost"), env=selected,
                cwd=retained.WORKSPACE, succeeds=False)
            c.require(refused.returncode == 101 and
                      b"native Worker task-lock byte count differs" in refused.stderr and
                      ("left: " + str(c.CANDIDATE_MAIN["bytes"])).encode() in refused.stderr and
                      ("right: " + str(c.original.MAIN_IDENTITY["bytes"])).encode() in refused.stderr,
                      "The old selected native profile did not refuse the actual changed source")
            result["unchanged_native_profile_refuses_candidate"] = True
            result["unchanged_native_profile_refusal"] = {
                "exit_code": refused.returncode, "diagnostic": "native Worker task-lock byte count differs",
                "actual_candidate_bytes": c.CANDIDATE_MAIN["bytes"],
                "original_required_bytes": c.original.MAIN_IDENTITY["bytes"],
                "raw_stderr": c.identity(refused.stderr)}
        registry_after = registry_inputs(metadata, lock, registry)
        c.save(output / "registry-after.json", registry_after)
        c.require(registry_before == registry_after, "Actual locked crate sources changed")
        result.update(status="PASS" if suites_passed else "FAIL", locked_registry_count=len(registry_before),
                      registry_sources_unchanged=True)
        if not suites_passed:
            result["failure"] = "A complete actual Worker suite failed; preserve the original failure"
    except Exception as error:
        result["failure"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        try:
            after = c.capture(c.ROOT, role)
            c.save(output / "source-after.json", after)
            result["source_unchanged"] = before == after
            c.require(before == after, "Actual Worker source domain changed during execution")
        except Exception as error:
            result.update(status="FAIL", source_failure=repr(error))
        result["commands"] = commands.records
        c.save(output / "result.json", result)
    c.require(result["status"] == "PASS", "Actual Worker source/execution qualification failed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-dir", required=True, type=Path)
    parser.add_argument("--role", required=True, choices=("reference", "candidate"))
    args = parser.parse_args()
    result = qualify(args.output, args.target_dir, args.role)
    print(json.dumps({key: result[key] for key in ("schema", "status", "role", "actual_context")}, sort_keys=True))


if __name__ == "__main__":
    main()
