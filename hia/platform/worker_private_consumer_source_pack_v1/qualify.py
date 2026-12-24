"""Compile the selected ordinary Worker from the verified non-Git source carrier."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import traceback

from . import contract as c, pack


def qualify(carrier, output, target, *, manifest_sha256, reference_head, candidate_head):
    from hia.platform.worker_private_consumer_v3_qualification import contract as q
    from hia.platform.worker_private_main_split_v2.commands import Commands
    from hia.platform.worker_private_submission_static_v6 import build as static, package
    from hia.tests import check_worker_task_lock_consumer as retained
    from hia.tests.test_worker_commitment_hash import registry_inputs

    carrier, output, target = (Path(path).resolve() for path in (carrier, output, target))
    c.require(Path.cwd().resolve() == c.ROOT == q.ROOT == retained.ROOT,
              "Qualify from the actual committed reference producer")
    c.require(not output.exists() and not target.exists()
              and not any(path.is_relative_to(c.ROOT) or path.is_relative_to(carrier)
                          for path in (output, target)),
              "Use fresh output and target directories outside the producer and carrier")
    output.mkdir(parents=True)
    target.mkdir(parents=True)
    expected = dict(manifest_sha256=manifest_sha256, reference_head=reference_head, candidate_head=candidate_head)
    before = commands = None
    result = {"schema": c.SCHEMA + ".build-qualification", "status": "FAIL",
              "worker_runtime_executed": False, "all_retained_worker_tests_executed": False,
              "worker_runtime_accepted": False, "production_activation": False}
    try:
        before = q.capture(c.ROOT, "reference")
        c.require(before["context"]["head"] == reference_head, "Wrong actual reference producer commit")
        verified = pack.verify_directory(carrier, **expected)
        for name in pack.TOOLS:
            c.require(c.read(c.ROOT, name) == c.read(carrier / "tools", name),
                      "Executing carrier qualification source differs from delivered program")

        class CarrierCommands(Commands):
            def fence(self):
                pack.verify_directory(carrier, **expected)
                return super().fence()

        commands = CarrierCommands(output / "commands", c.ROOT, before["sources"])
        c.save(output / "source-before.json", before)
        cargo, env, runtime = retained.fixed_toolchain(commands)
        del runtime
        env = {key: value for key, value in env.items()
               if not (key.startswith("TRNM_") and key.endswith("_PROFILE"))}
        env.update(LC_ALL="C", LANG="C", LANGUAGE="C", RUSTDOC=str(cargo.parent / "rustdoc"),
                   CARGO_NET_OFFLINE="true", CARGO_TARGET_DIR=str(target),
                   PATH=str(cargo.parent) + ":/usr/bin:/bin")
        native_env = c.snapshot.environment()
        native_env.update(LC_ALL="C", LANG="C", LANGUAGE="C")
        native = output / "native"
        commands.run("fresh-original-nineteen-object-owner",
            [sys.executable, "-B", "-m", "hia.platform.worker_private_submission_static_v6.build",
             "--output", native], env=native_env, timeout=240)
        native_manifest = c.common.unique_json((native / "static-owner.json").read_bytes())
        delivered = c.common.unique_json(c.read(carrier / "selected", c.MANIFEST))
        c.require(package.static_binding(native, native_manifest) == delivered["static_owner"]
                  and (native / "owner.a").read_bytes()
                  == bytes.fromhex(c.read(carrier / "selected", c.BOUNDARY + "private_submission_v6_selfhost.hex").decode()),
                  "Delivered native owner differs from fresh exact r4 reproduction")
        workspace = carrier / "selected/trillionnium"
        agent = workspace / "crates/trnm-worker-agent"
        selected = dict(env, **{q.PROFILE: q.PROFILE_VALUE})
        profiles = {key: value for key, value in selected.items()
                    if key.startswith("TRNM_") and key.endswith("_PROFILE")}
        c.require(profiles == {q.PROFILE: q.PROFILE_VALUE}, "Unexpected delivered Worker profile")
        environment_keys = ("PATH", "CARGO_HOME", "CARGO_NET_OFFLINE", "CARGO_BUILD_JOBS",
                            "CARGO_INCREMENTAL", "CARGO_PROFILE_DEV_DEBUG", "CARGO_TARGET_DIR",
                            "RUSTC", "RUSTDOC", "LC_ALL", "LANG", "LANGUAGE", q.PROFILE)
        c.save(output / "build-environment.json",
               {key: selected[key] for key in environment_keys if key in selected})
        retained.rust_tools.check_cargo_context(workspace, selected)
        metadata_run = commands.run("selected-pack-locked-metadata",
            [cargo, "metadata", "--locked", "--offline", "--format-version=1",
             "--manifest-path", workspace / "Cargo.toml", "--features", "trnm-worker-agent/" + q.FEATURE],
            env=selected, cwd=workspace, timeout=60)
        metadata = json.loads(metadata_run.stdout)
        c.require(metadata["workspace_root"] == str(workspace) and len(metadata["workspace_members"]) == 28,
                  "Delivered selected workspace graph differs")
        lock = c.read(carrier / "selected", "trillionnium/Cargo.lock")
        registry = output / "registry"
        registry.mkdir()
        registry_before = registry_inputs(metadata, lock, registry)
        c.save(output / "registry-before.json", registry_before)
        built = commands.run("selected-worker-from-carrier",
            [cargo, "build", "--locked", "--offline", "--manifest-path", workspace / "Cargo.toml",
             "--target-dir", target, "-p", "trnm-worker-agent", "--bin", "trnm-worker-agent",
             "--features", q.FEATURE, "--message-format=json"], env=selected, cwd=workspace, timeout=240)
        events = [json.loads(line) for line in built.stdout.splitlines()]
        c.require(events and events[-1] == {"reason": "build-finished", "success": True},
                  "Delivered selected Worker build did not finish")
        found = [row for row in events if row.get("reason") == "compiler-artifact"
                 and row.get("manifest_path") == str(agent / "Cargo.toml") and row.get("executable")]
        c.require(len(found) == 1 and found[0]["target"]["name"] == "trnm-worker-agent"
                  and found[0]["target"]["kind"] == ["bin"] and found[0]["features"] == [q.FEATURE]
                  and found[0]["target"]["src_path"] == str(agent / "src/main.rs")
                  and not found[0]["profile"]["test"] and not found[0]["fresh"],
                  "Delivered build produced an unexpected or cached Worker")
        binary = Path(found[0]["executable"]).resolve(strict=True)
        c.require(binary.is_relative_to(target), "Delivered Worker escaped the owned Cargo target")
        artifact = output / "selected-worker-from-carrier"
        shutil.copyfile(binary, artifact)
        inspected = static.inspect_consumer(artifact, native, expected_needed=q.RUST_NEEDED,
                                            expected_runpaths=())
        c.require(len(inspected["genuine_hia_text"]) == 11 and len(inspected["public"]) == 23,
                  "Delivered Worker does not contain the complete selected HIA owner")
        c.save(output / "final-worker.json", inspected)
        commands.run("selected-pack-workspace-fmt",
            [cargo, "fmt", "--manifest-path", workspace / "Cargo.toml", "--all", "--", "--check"],
            env=selected, cwd=workspace, timeout=60)
        commands.run("selected-pack-strict-clippy",
            [cargo, "clippy", "--locked", "--offline", "--manifest-path", workspace / "Cargo.toml",
             "--target-dir", target, "-p", "trnm-worker-agent", "--features", q.FEATURE,
             "--all-targets", "--", "-D", "warnings"], env=selected, cwd=workspace, timeout=240)
        registry_after = registry_inputs(metadata, lock, registry)
        c.save(output / "registry-after.json", registry_after)
        c.require(registry_before == registry_after, "Delivered Worker locked registry bytes changed")
        c.require(pack.verify_directory(carrier, **expected) == verified, "Source carrier changed during build")
        result.update(status="PASS", selected_worker_built=True, final_worker=inspected,
                      complete_native_globals=43, genuine_hia_texts=11, public_native_entries=23,
                      qualification_sources={name: before["sources"][name] for name in c.OWN},
                      source_carrier=verified, registry_sources_unchanged=True,
                      selected_source_pack_build_accepted=True, git_metadata_present_in_payload=False)
    except Exception as error:
        result.update(status="FAIL", failure=repr(error), selected_source_pack_build_accepted=False)
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        try:
            if before is not None:
                after = q.capture(c.ROOT, "reference")
                c.save(output / "source-after.json", after)
                c.require(before == after, "Actual producer changed during delivered Worker build")
                pack.verify_directory(carrier, **expected)
        except Exception as error:
            result.update(status="FAIL", source_failure=repr(error), selected_source_pack_build_accepted=False)
        if commands is not None:
            result["commands"] = commands.records
        c.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--carrier", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-dir", required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--reference-head", required=True)
    parser.add_argument("--candidate-head", required=True)
    args = parser.parse_args()
    result = qualify(args.carrier, args.output, args.target_dir,
                     manifest_sha256=args.manifest_sha256, reference_head=args.reference_head,
                     candidate_head=args.candidate_head)
    print(json.dumps({key: result[key] for key in ("schema", "status", "selected_source_pack_build_accepted",
                                                  "worker_runtime_accepted", "failure") if key in result},
                     sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
