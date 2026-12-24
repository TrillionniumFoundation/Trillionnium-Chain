"""Qualify the safe Rust private-owner boundary without selecting the Worker."""
from pathlib import Path
import argparse
import json
import os
import shutil
import sys
from unittest.mock import patch
from hia.tests import check_worker_task_lock_consumer as retained
from hia.platform.worker_private_owner_bridge import package, image

ROOT, BOUNDARY = package.ROOT, package.BOUNDARY
WORKSPACE = ROOT / "trillionnium"
PROFILE = "TRNM_WORKER_PRIVATE_OWNER_BRIDGE_PROFILE"
identity, save, require = package.identity, package.save, package.require
TESTS = {"private_owner::tests::" + name for name in (
    "request_preserves_full_width_and_arbitrary_utf8",
    "native_raw_and_typed_reuse_one_private_journal",
    "native_automatic_retains_original_salt_across_all_three_apis",
    "native_owned_diagnostic_survives_replacement_and_move",
    "native_diagnostic_drop_releases_during_rust_unwind",
    "native_admission_failures_do_not_create_paths",
    "native_shared_owner_serializes_mixed_threads",
    "invalid_owned_metadata_is_rejected_without_dereference_or_release",
)}


def inventory():
    result = package.sources()
    for name in package.FILES:
        result[(BOUNDARY / "native" / name).relative_to(ROOT).as_posix()] = identity(BOUNDARY / "native" / name)
    return dict(sorted(result.items()))


class Commands(retained.Commands):
    def __init__(self, output):
        with patch.object(retained, "inventory", inventory):
            super().__init__(output)
    def run(self, name, argv, **kwargs):
        with patch.object(retained, "inventory", inventory):
            return super().run(name, argv, **kwargs)


def cargo_command(cargo, target, action, *, package_name="trnm-worker-task-state-boundary", extra=()):
    return [cargo, action, "--locked", "--offline", "--manifest-path", WORKSPACE / "Cargo.toml",
            "-p", package_name, "--target-dir", target, *extra]


def test_binary(commands, cargo, target, env, name):
    argv = cargo_command(cargo, target, "test", extra=("--no-run", "--message-format=json"))
    result = commands.run(name + "-build", argv, env=env, cwd=WORKSPACE)
    events = [json.loads(line) for line in result.stdout.splitlines()]
    require(events[-1] == {"reason": "build-finished", "success": True}, "Rust bridge build did not complete")
    binaries = [Path(row["executable"]) for row in events if row.get("reason") == "compiler-artifact"
                and row.get("manifest_path") == str(BOUNDARY / "Cargo.toml")
                and row.get("executable") and row["profile"]["test"]]
    require(len(binaries) == 1 and binaries[0].resolve().is_relative_to(target),
            "Rust bridge test image is ambiguous")
    binary = binaries[0]
    listing = commands.run(name + "-list", [binary, "--list", "--format=terse"], env=env, cwd=BOUNDARY).stdout
    lines = listing.decode().splitlines()
    require(all(line.endswith(": test") for line in lines), "Unexpected Rust bridge roster")
    scripts = [Path(path) for row in events if row.get("reason") == "compiler-artifact"
               and row.get("manifest_path") == str(BOUNDARY / "Cargo.toml")
               and row["target"]["kind"] == ["custom-build"]
               for path in row["filenames"] if Path(path).name == "build-script-build"]
    require(len(scripts) == 1, "Source-bound boundary build script is ambiguous")
    return binary, [line[:-6] for line in lines], scripts[0]


def stale_source_control(commands, env, script):
    root = commands.output / "stale-source-copy"
    for name in package.sources():
        target = root / name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    crate = root / BOUNDARY.relative_to(ROOT)
    for name in package.FILES:
        target = crate / "native" / name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BOUNDARY / "native" / name, target)
    source = crate / "src/private_owner.rs"
    raw = source.read_bytes(); source.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
    before = identity(source)
    output = root / "out"; output.mkdir()
    selected = dict(env, CARGO_MANIFEST_DIR=str(crate), OUT_DIR=str(output),
                    HOST="x86_64-unknown-linux-gnu", TARGET="x86_64-unknown-linux-gnu")
    result = commands.run("stale-safe-source-refused", [script], env=selected, cwd=crate, succeeds=False)
    require(result.returncode != 0 and b"native private-owner bridge input identity differs" in result.stderr
            and identity(source) == before and not any(output.iterdir()),
            "Changed safe bridge input was not refused before archive staging")
    return {"status": "REJECTED", "copy_mutation": before, "staged_outputs": []}


def compile_controls(commands, cargo, target, env):
    built = commands.run("selected-library-build",
        cargo_command(cargo, target, "build", extra=("--lib", "--message-format=json")), env=env, cwd=WORKSPACE)
    events = [json.loads(line) for line in built.stdout.splitlines()]
    libraries = [Path(path) for row in events if row.get("reason") == "compiler-artifact"
                 and row.get("manifest_path") == str(BOUNDARY / "Cargo.toml") and not row["profile"]["test"]
                 for path in row["filenames"] if path.endswith(".rlib")]
    require(len(libraries) == 1, "Safe bridge Rust library is ambiguous")
    library = libraries[0]
    rustc = Path(os.environ["TRNM_HIA_RUSTC"]).resolve(strict=True)
    fixtures = {
        "no-clone": ("fn check(x: AutomaticOutcome) { let _ = x.clone(); }", "E0599"),
        "no-copy": ("fn check(x: AutomaticOutcome) { let _moved = x; let _again = x; }", "E0382"),
        "no-forged-owner": ("fn check() { let _ = AutomaticOutcome { words: [0; 40], owned: false }; }", "E0451"),
        "no-release-while-borrowed": ("fn check(mut x: AutomaticOutcome) { let d = x.diagnostic().unwrap(); "
            "x.try_release().unwrap(); std::hint::black_box(d.bytes()); }", "E0502"),
    }
    folder = commands.output / "compile-controls"; folder.mkdir()
    proof = {}
    for name, (body, reason) in fixtures.items():
        source = folder / (name + ".rs")
        source.write_text("use trnm_worker_task_state_boundary::private_owner::AutomaticOutcome;\n" + body + "\n")
        argv = [rustc, "--edition=2021", "--crate-type=lib", "--crate-name", name.replace("-", "_"),
                "--emit=metadata", source, "--extern", "trnm_worker_task_state_boundary=" + str(library),
                "-L", "dependency=" + str(target / "debug/deps"), "-o", folder / (name + ".rmeta")]
        result = commands.run(name, argv, env=env, succeeds=False)
        require(result.returncode != 0 and reason.encode() in result.stderr, "Ownership compile control was not rejected: " + name)
        proof[name] = {"expected_rust_error": reason, "source": identity(source), "status": "REJECTED"}
    return proof


def qualify(output, target):
    require(PROFILE not in os.environ, "Start the bridge gate without an ambient selected bridge profile")
    commands = Commands(output)
    result = {"schema": "trnm.worker-private-owner-rust-bridge-qualification.v1", "status": "FAIL",
              "worker_consumer_selected": False, "original_rust_error_equivalence": False,
              "allocator_panic_poisoning_clock_equivalence": False, "ptrace_invoked": False,
              "production_activation": False}
    try:
        commands.run("preflight", ["bash", "scripts/project-preflight.sh"])
        cargo, env, runtime = retained.fixed_toolchain(commands)
        env["LC_ALL"] = runtime["LC_ALL"] = "C"
        env.pop(PROFILE, None)
        retained.original_sources(commands)
        reproduced = output / "reproduced"
        commands.run("reproduce-complete-static-owner", [sys.executable, "-B", "-m",
            "hia.platform.worker_private_owner_bridge.package", "--output", reproduced],
            env=dict(os.environ, LC_ALL="C"))
        for name in package.FILES:
            require((reproduced / name).read_bytes() == (BOUNDARY / "native" / name).read_bytes(),
                    "Tracked Rust bridge package is not reproducible: " + name)
        per_run = json.loads((reproduced / "native/static-owner.json").read_bytes())
        tracked = json.loads((BOUNDARY / "native/private_owner_bridge_source.json").read_bytes())
        require(tracked["schema"] == "trnm.worker-private-owner-rust-bridge.v2"
                and package.static_binding(reproduced / "native", per_run) == tracked["static_owner"],
                "Portable private owner binding differs from actual reproduction")
        altered = dict(per_run, frozen_ack_partial_link={
            "bytes": per_run["frozen_ack_partial_link"]["bytes"], "sha256": "0" * 64})
        try:
            package.static_binding(reproduced / "native", altered)
        except ValueError as error:
            require("per-run partial-link artifact differs" in str(error),
                    "Partial-link refusal occurred at the wrong boundary")
        else:
            raise ValueError("Changed actual partial-link proof was accepted")
        default, roster, _ = test_binary(commands, cargo, target, env, "default")
        require(roster == [], "Unselected private bridge added tests or selected native code")
        default_raw = default.read_bytes()
        _, _, symbols, _ = package.owner.elf(default_raw)
        require(not any(row["name"] in package.owner.PUBLIC for row in symbols(".symtab")),
                "Unselected Rust bridge linked a native owner")
        dependencies = image.needed(default)
        saved = output / "artifacts"; saved.mkdir()
        shutil.copy2(default, saved / "default")
        selected = dict(env, **{PROFILE: "selfhost"})
        native, roster, script = test_binary(commands, cargo, target, selected, "selected")
        require(set(roster) == TESTS and len(roster) == len(TESTS), "Exact safe bridge test roster changed")
        inspection = image.inspect_consumer(native, reproduced / "native", dependencies)
        before = identity(native)
        execution = retained.execute_suite(commands, "selected-safe-bridge", native, runtime, sorted(TESTS))
        require(execution["status"] == "PASS" and identity(native) == before, "Safe Rust bridge tests failed")
        shutil.copy2(native, saved / "selected")
        controls = compile_controls(commands, cargo, target, selected)
        stale = stale_source_control(commands, selected, script)
        commands.run("strict-selected-clippy", cargo_command(cargo, target, "clippy",
            extra=("--all-targets", "--", "-D", "warnings")), env=selected, cwd=WORKSPACE)
        commands.run("ordinary-worker-unselected-build", cargo_command(cargo, target, "build",
            package_name="trnm-worker-agent", extra=("--bin", "trnm-worker-agent")), env=env, cwd=WORKSPACE)
        refused = commands.run("ordinary-worker-selection-refused", cargo_command(cargo, target, "build",
            package_name="trnm-worker-agent", extra=("--features", "worker-task-state-candidate",
            "--bin", "trnm-worker-agent")), env=selected, cwd=WORKSPACE, succeeds=False)
        require(refused.returncode != 0 and b"private-owner bridge does not select the ordinary Worker" in refused.stderr,
                "Unqualified ordinary Worker private selection was not refused")
        unknown = dict(env, **{PROFILE: "unknown"})
        refused = commands.run("unknown-profile-refused", cargo_command(cargo, target, "build",
            extra=("--lib",)), env=unknown, cwd=WORKSPACE, succeeds=False)
        require(refused.returncode != 0 and b"unsupported Worker private-owner bridge profile" in refused.stderr,
                "Unknown private owner bridge profile was accepted")
        result.update({"status": "PASS", "native_test_roster": sorted(TESTS), "execution": execution,
                       "rust_runtime_dependencies": dependencies, "final_image": inspection,
                       "ownership_compile_controls": controls, "stale_source_refusal": stale, "strict_clippy": True,
                       "ordinary_worker_default_built": True, "ordinary_worker_selection_refused": True,
                       "unknown_profile_refused": True, "all_original_worker_sources_retained": True,
                       "partial_link_receipt_refusal": True,
                       "per_run_partial_link": per_run["frozen_ack_partial_link"],
                       "archive": identity(reproduced / "libtrnm_worker_private_owner_bridge.a")})
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = inventory(); save(output / "source-after.json", after)
        result["source_unchanged"] = after == commands.expected
        result["command_count"] = len(commands.records)
        if not result["source_unchanged"]: result["status"] = "FAIL"
        save(output / "result.json", result)
    require(result["source_unchanged"] and result["status"] == "PASS", "Safe private owner bridge failed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--target-dir", type=Path, required=True)
    args = parser.parse_args()
    output, target = args.output.resolve(), args.target_dir.resolve()
    require(not output.is_relative_to(ROOT) and not target.is_relative_to(ROOT), "Use separate evidence and Cargo output")
    output.mkdir(parents=True, exist_ok=False); target.mkdir(parents=True, exist_ok=True)
    proof = qualify(output, target)
    print(json.dumps({"status": proof["status"], "tests": len(TESTS), "command_count": proof["command_count"],
                      "worker_consumer_selected": False, "ptrace_invoked": False}))


if __name__ == "__main__":
    main()
