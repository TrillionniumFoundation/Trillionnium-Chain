"""Execute one actual original or jointly selected Worker without filtered tests.

This additive phase retains the original build, registry, runtime and deadline
controls. The current graph and the genuine frozen HIA donor have distinct source
admission; all 68 selected Worker regressions and original suites stay unchanged.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import traceback

from hia.tests import check_worker_task_lock_consumer as retained
from hia.tests.test_worker_commitment_hash import registry_inputs
from hia.platform.worker_private_main_split_v2.commands import Commands
from . import contract as c
from hia.platform.worker_ingress_consumer_v9 import transform

WORKSPACE = c.ROOT / "trillionnium"
AGENT = WORKSPACE / "crates/trnm-worker-agent"


def cargo_arguments(cargo, target, role, *, tests=False):
    result = [cargo, "test" if tests else "build", "--locked", "--offline",
              "--manifest-path", WORKSPACE / "Cargo.toml", "-p", "trnm-worker-agent",
              "--target-dir", target, "--message-format=json"]
    result += ["--no-run"] if tests else ["--bin", "trnm-worker-agent"]
    if role == "candidate":
        result += ["--features", transform.FEATURE]
    return result


def built_artifacts(commands, cargo, target, env, role, *, tests=False):
    retained.rust_tools.check_cargo_context(WORKSPACE, env)
    process = commands.run("complete-tests-build" if tests else "ordinary-worker-build",
                           cargo_arguments(cargo, target, role, tests=tests),
                           env=env, cwd=WORKSPACE, timeout=240)
    retained.rust_tools.check_cargo_context(WORKSPACE, env)
    events = [json.loads(line) for line in process.stdout.splitlines()]
    c.require(events and events[-1] == {"reason": "build-finished", "success": True},
              "Actual Cargo build did not finish successfully")
    outputs, observations = {}, {}
    for event in events:
        if event.get("reason") != "compiler-artifact" or not event.get("executable"):
            continue
        if event["manifest_path"] != str(AGENT / "Cargo.toml") or event["profile"]["test"] != tests:
            continue
        name = event["target"]["name"]
        binary = Path(event["executable"])
        source = AGENT / ("src/main.rs" if name == "trnm-worker-agent" else "tests/" + name + ".rs")
        c.require(name in c.SUITES and name not in outputs
                  and event["target"]["src_path"] == str(source)
                  and event["target"]["kind"] == (["bin"] if name == "trnm-worker-agent" else ["test"])
                  and event["features"] == ([transform.FEATURE] if role == "candidate" else [])
                  and not event["fresh"] and binary.resolve(strict=True).is_relative_to(target),
                  "Unexpected or non-fresh actual Worker artifact")
        outputs[name], observations[name] = binary, event
    c.require(set(outputs) == (set(c.SUITES) if tests else {"trnm-worker-agent"}),
              "Complete ordinary Worker executable/test inventory changed")
    c.save(commands.output / ("test-artifacts.json" if tests else "worker-artifact.json"), observations)
    return outputs


def inspect(binary, native, data, *, selected, donor, commands):
    del data
    manifest = json.loads((native / "composition.json").read_bytes())
    roster = c.native_roster(manifest)
    if selected:
        result = c.inspect_donor_consumer(binary, native, donor, commands)
        c.require(set(c.ROLES) <= set(result)
                  and result["native_object_count"] == roster["native_objects"]
                  and result["defined_globals"] == manifest["defined_globals"]
                  and len(result["defined_globals"]) == roster["native_globals"]
                  and result["public"] == manifest["public"]
                  and result["same_final_executable_inspected"],
                  "Actual Worker does not contain the eight retained owners and measured persisted-value kernels")
        return result
    result = retained.inspect_image(binary, None, False)
    _, _, symbols, _ = retained.elf(binary.read_bytes())
    defined = {row["name"] for row in symbols(".symtab") if row["section"]}
    c.require(not set(manifest["defined_globals"]) & defined,
              "Original Worker unexpectedly contains a composed native owner")
    result.update(composed_native_globals=[], composed_native_selected=False)
    return result


def command_gate(commands, name, argv, *, env, timeout):
    retained.rust_tools.check_cargo_context(WORKSPACE, env)
    process = commands.run(name, argv, env=env, cwd=WORKSPACE, timeout=timeout,
                           succeeds=False, keep_timeout=True)
    row = commands.records[-1]
    return {"status": "PASS" if process.returncode == 0 and not row["timed_out"] else "FAIL",
            "exit_code": process.returncode, "timed_out": row["timed_out"],
            "command_directory": row["directory"]}


def qualify(output, target, role, native, donor):
    c.require(Path.cwd().resolve() == c.ROOT == retained.ROOT,
              "Execute the Worker phase in its real checkout; no ROOT override is admitted")
    output, target, native = (Path(value).resolve() for value in (output, target, native))
    c.require(not output.exists() and not output.is_relative_to(c.ROOT)
              and not target.is_relative_to(c.ROOT) and not native.is_relative_to(c.ROOT),
              "Use separate actual Worker evidence, target and native reproduction directories")
    output.mkdir(parents=True)
    target.mkdir(parents=True, exist_ok=True)
    before = c.capture(c.ROOT, role)
    commands = Commands(output / "commands", c.ROOT, before["sources"])
    result = {"schema": c.SCHEMA, "status": "FAIL", "role": role,
              "actual_context": before["context"], "native_selection": role == "candidate",
              "qualifier_sources": before["qualifier_sources"], "production_activation": False,
              "ptrace_invoked": False, "runtime_failure_relabelled_as_pass": False}
    phase_metadata = None
    try:
        data = c.original.manifest(c.ROOT)
        result["source_admission"] = c.effective_admission(c.ROOT, role, donor)
        if role == "reference":
            result["complete_original_worker_binding"] = c.original.bind_original_worker(c.ROOT)
        cargo, env, runtime = retained.fixed_toolchain(commands)
        env, runtime = c.original.qualification_environment(env), c.original.qualification_environment(runtime)
        env = {key: value for key, value in env.items()
               if not (key.startswith("TRNM_") and key.endswith("_PROFILE"))}
        env.update(RUSTDOC=str(cargo.parent / "rustdoc"), CARGO_NET_OFFLINE="true",
                   CARGO_TARGET_DIR=str(target), PATH=str(cargo.parent) + ":/usr/bin:/bin")
        if role == "candidate":
            env[transform.PROFILE] = transform.PROFILE_VALUE
        selected_profiles = {key: value for key, value in env.items()
                             if key.startswith("TRNM_") and key.endswith("_PROFILE")}
        c.require(selected_profiles == ({transform.PROFILE: transform.PROFILE_VALUE} if role == "candidate" else {}),
                  "Actual Worker selected an unqualified profile")
        temporary = output / "tmp"
        temporary.mkdir()
        runtime["TMPDIR"] = str(temporary)
        environment_keys = ("PATH", "CARGO_HOME", "CARGO_NET_OFFLINE", "CARGO_BUILD_JOBS",
                            "CARGO_INCREMENTAL", "CARGO_PROFILE_DEV_DEBUG", "CARGO_TARGET_DIR",
                            "RUSTC", "RUSTDOC", "LD_LIBRARY_PATH", "LC_ALL", "LANG", "LANGUAGE", transform.PROFILE)
        c.save(output / "build-environment.json", {key: env[key] for key in environment_keys if key in env})
        c.save(output / "runtime-locale.json", {key: runtime[key] for key in ("LC_ALL", "LANG", "LANGUAGE")})
        lock = c.read_source(c.ROOT, "trillionnium/Cargo.lock")
        metadata_argv = [cargo, "metadata", "--locked", "--offline", "--format-version=1",
                         "--manifest-path", WORKSPACE / "Cargo.toml"]
        if role == "candidate":
            metadata_argv += ["--features", "trnm-worker-agent/" + transform.FEATURE]
        retained.rust_tools.check_cargo_context(WORKSPACE, env)
        raw = commands.run("locked-workspace-metadata", metadata_argv,
                           env=env, cwd=WORKSPACE, timeout=60).stdout
        metadata = json.loads(raw)
        phase_metadata = c.current_metadata(c.ROOT, role, result["source_admission"],
                                            metadata, cargo, env, commands)
        result["current_v42_metadata"] = phase_metadata
        registry = output / "registry"
        registry.mkdir()
        registry_before = registry_inputs(metadata, lock, registry)
        c.save(output / "registry-before.json", registry_before)
        artifacts = output / "artifacts"
        artifacts.mkdir()
        worker = built_artifacts(commands, cargo, target, env, role)["trnm-worker-agent"]
        shutil.copyfile(worker, artifacts / "worker-dev")
        result["worker_dev"] = inspect(worker, native, data, selected=role == "candidate",
                                       donor=donor, commands=commands)
        tests = built_artifacts(commands, cargo, target, env, role, tests=True)
        shutil.copyfile(worker, artifacts / "worker-test-profile")
        result["worker_test_profile"] = inspect(worker, native, data, selected=role == "candidate",
                                                donor=donor, commands=commands)
        worker_before = c.identity(worker.read_bytes())
        suites = {}
        for name in c.SUITES:
            binary = tests[name]
            binary_before = c.identity(binary.read_bytes())
            shutil.copyfile(binary, artifacts / name)
            inspected = (inspect(binary, native, data, selected=role == "candidate",
                                 donor=donor, commands=commands)
                         if name == "trnm-worker-agent" else {
                             "artifact": binary_before,
                             "role": "ordinary integration harness spawning the actual Worker",
                         })
            roster = retained.test_roster(commands, role + "-" + name, binary, runtime)
            c.require(len(roster) == c.COUNTS[role][name], "Complete Worker test roster changed: " + name)
            observed = commands.run(name + "-complete-suite", [binary, "--test-threads=1",
                "--format=pretty", "--show-output"], env=runtime, cwd=AGENT,
                timeout=c.DEADLINES[name], succeeds=False, keep_timeout=True)
            execution = retained.suite_observation(observed.stdout, roster, observed.returncode,
                                                   commands.records[-1]["timed_out"])
            c.require(c.identity(binary.read_bytes()) == binary_before
                      and c.identity(worker.read_bytes()) == worker_before,
                      "Actual executed Worker/test binary changed during the complete suite")
            suites[name] = {"roster": roster, "execution": execution, "inspection": inspected,
                            "timeout_seconds": c.DEADLINES[name], "filtered": False}
            c.save(output / "suites.json", suites)
        result["suites"] = suites
        result["all_rosters_executed"] = all(row["execution"]["complete_roster_executed"]
                                             for row in suites.values())
        result["fmt"] = command_gate(commands, "workspace-rustfmt",
            [cargo, "fmt", "--manifest-path", WORKSPACE / "Cargo.toml", "--all", "--", "--check"],
            env=env, timeout=60)
        clippy = [cargo, "clippy", "--locked", "--offline", "--manifest-path", WORKSPACE / "Cargo.toml",
                  "-p", "trnm-worker-agent", "--target-dir", target, "--all-targets"]
        if role == "candidate":
            clippy += ["--features", transform.FEATURE]
        result["strict_clippy"] = command_gate(commands, "strict-worker-clippy",
            [*clippy, "--", "-D", "warnings"], env=env, timeout=240)
        registry_after = registry_inputs(metadata, lock, registry)
        c.save(output / "registry-after.json", registry_after)
        c.require(registry_before == registry_after
                  and c.read_source(c.ROOT, "trillionnium/Cargo.lock") == lock,
                  "Actual locked dependency sources changed")
        result.update(locked_registry_count=len(registry_before), registry_sources_unchanged=True,
                      workspace_packages=phase_metadata["workspace_members"], locked_graph="PASS")
        checks = [row["execution"]["status"] for row in suites.values()]
        checks += [result["fmt"]["status"], result["strict_clippy"]["status"]]
        result["status"] = "PASS" if all(value == "PASS" for value in checks) else "FAIL"
        if result["status"] != "PASS":
            result["failure"] = "An unchanged complete suite or ordinary build gate failed; failure is retained."
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        try:
            after = c.capture(c.ROOT, role)
            c.save(output / "source-after.json", after)
            result["source_unchanged"] = before == after
            c.require(before == after, "Actual Worker source domain changed during execution")
            c.require(result["source_admission"] == c.effective_admission(c.ROOT, role, donor),
                      "The effective composed source admission changed during execution")
            if phase_metadata is not None:
                result["current_v42_metadata"] = c.close_metadata(c.ROOT, role, phase_metadata)
        except Exception as error:
            result.update(status="FAIL", source_failure=repr(error))
        result["commands"] = commands.records
        c.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-dir", required=True, type=Path)
    parser.add_argument("--native", required=True, type=Path)
    parser.add_argument("--donor", required=True, type=Path)
    parser.add_argument("--role", required=True, choices=tuple(c.COUNTS))
    args = parser.parse_args()
    result = qualify(args.output, args.target_dir, args.role, args.native, args.donor)
    print(json.dumps({key: result[key] for key in ("schema", "status", "role", "actual_context")}, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
