"""Draft exact normal Worker payload/state bridge acceptance. Not yet executed."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile

from hia.platform.auth_delta_candidate.run_signed_h1 import check_cargo_context, toolchain
from hia.tests.check_worker_task_state_normal_cli import FEATURE, PROFILE, ROOT, SYMBOL, WORKSPACE
from hia.tests.check_worker_workflow_display_cli import bound
from hia.tests.test_worker_execute_payload_digest import normal_flow

BASE = "bbebe00d39b6849f7f5fc15ff3000c68420f1f94"
BASE_RUST = "dd865d47329c373014d08546d835251bc1e52b5f"
DIGEST_PROFILE = "TRNM_WORKER_PAYLOAD_DIGEST_PROFILE"
DIGEST_SYMBOL = b"trnm_worker_payload_digest_hia_v1"
AGENT = "trillionnium/crates/trnm-worker-agent/"
BRIDGE = "trillionnium/crates/trnm-worker-task-state-boundary/"
HEX = BRIDGE + "native/payload_selfhost.hex"
EXPECTED_RUST_DIFF = {
    AGENT + "build.rs", AGENT + "src/main.rs", AGENT + "src/workflow_ops.rs",
    BRIDGE + "build.rs", BRIDGE + "src/lib.rs", HEX,
}
EXTRA_PACKAGING = "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"
MODES = {
    "default": (False, False, False),
    "feature-unselected": (True, False, False),
    "state-only": (True, True, False),
    "digest-only": (True, False, True),
    "both": (True, True, True),
}
OLD_SALT = b"""    let result_hash = hex::encode(h.finalize());
    // The old salt was the public task ID."""
SHARED_SALT = b"""    let result_hash = hex::encode(h.finalize());
    result_with_fresh_salt(result_hash)
}

pub(crate) fn result_with_fresh_salt(result_hash: String) -> Result<(String, String)> {
    // The old salt was the public task ID."""
OLD_WORKFLOW = b"""    use crate::execute_payload;
    execute_payload(payload, task_id)
"""
NATIVE_WORKFLOW = b"""    #[cfg(worker_payload_digest_hia)]
    {
        let _ = task_id;
        let digest = trnm_worker_task_state_boundary::payload_digest(payload.as_bytes())
            .ok_or_else(|| anyhow::anyhow!("native Worker payload digest profile unavailable"))?
            .map_err(|_| anyhow::anyhow!("invalid native Worker payload digest output"))?;
        let result_hash = String::from(std::str::from_utf8(&digest)?);
        crate::result_with_fresh_salt(result_hash)
    }
    #[cfg(not(worker_payload_digest_hia))]
    {
        crate::execute_payload(payload, task_id)
    }
"""


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT, timeout=30)


def digest(data):
    return sha256(data).hexdigest()


def source_guard(expected_archive):
    bound(git("rev-parse", BASE + ":trillionnium").decode().strip() == BASE_RUST,
          "Historical baseline Rust identity differs")
    tracked = git("diff", BASE, "--name-only", "-z", "--", "trillionnium")
    untracked = git("ls-files", "--others", "--exclude-standard", "-z", "--", "trillionnium")
    delta = {name.decode() for name in (tracked + untracked).split(b"\0") if name}
    bound(delta in (EXPECTED_RUST_DIFF, EXPECTED_RUST_DIFF | {EXTRA_PACKAGING}),
          "Candidate Rust source delta includes unreviewed paths")
    for path in (AGENT + "src/assigned.rs", AGENT + "src/commit_salt.rs",
                 AGENT + "src/command_runtime_exec.rs", AGENT + "src/workflow.rs",
                 AGENT + "src/tests_commit_salt_security.rs", "trillionnium/Cargo.lock"):
        bound((ROOT / path).read_bytes() == git("show", BASE + ":" + path),
              "Original assigned/entropy/effect route or locked graph drifted")
    main = git("show", BASE + ":" + AGENT + "src/main.rs")
    workflow = git("show", BASE + ":" + AGENT + "src/workflow_ops.rs")
    bound(main.count(OLD_SALT) == 1 and workflow.count(OLD_WORKFLOW) == 1,
          "Reviewed original seam or shared OS CSPRNG tail no longer anchored")
    bound((ROOT / AGENT / "src/main.rs").read_bytes() == main.replace(OLD_SALT, SHARED_SALT)
          and (ROOT / AGENT / "src/workflow_ops.rs").read_bytes() == workflow.replace(OLD_WORKFLOW, NATIVE_WORKFLOW),
          "Projected diff no longer isolates workflow caller from assigned Rust SHA and old salt/error order")
    assigned = (ROOT / AGENT / "src/assigned.rs").read_bytes()
    limits = (ROOT / AGENT / "src/command_runtime_exec.rs").read_bytes()
    bound(b"execute_payload(&payload, rec.task_id)?" in assigned
          and b"MAX_OUTPUT_BYTES: usize = 8 * 1024 * 1024" in limits,
          "Unchanged real assigned entry or capture bound not found")
    artifact = ROOT / HEX
    bound(not artifact.is_symlink() and digest(bytes.fromhex(artifact.read_text())) == expected_archive,
          "Wrong out-of-band pinned installed digest archive")
    return {path: digest((ROOT / path).read_bytes()) for path in sorted(delta)}


def invoke(args, env, timeout=240):
    proc = subprocess.run(args, cwd=WORKSPACE, env=env, capture_output=True, timeout=timeout)
    bound(proc.returncode == 0,
          f"Worker build/test error: {proc.stderr[-4096:]!r} {proc.stdout[-2048:]!r}")
    return proc.stdout


def checked_build(cargo, target, env, mode):
    feature, state, payload = MODES[mode]
    args = [cargo, "build", "--locked", "--offline", "--manifest-path", WORKSPACE / "Cargo.toml",
            "-p", "trnm-worker-agent", "--bin", "trnm-worker-agent",
            "--target-dir", target, "--message-format=json"]
    if feature:
        args += ["--features", FEATURE]
    check_cargo_context(WORKSPACE, env)
    events = [json.loads(item) for item in invoke(args, env).splitlines()]
    [entry] = [e for e in events if e.get("reason") == "compiler-artifact"
               and e["target"]["kind"] == ["bin"] and e["target"]["name"] == "trnm-worker-agent"]
    image = Path(entry["executable"])
    bound(events[-1] == {"reason": "build-finished", "success": True}
          and not entry["profile"]["test"] and entry["features"] == ([FEATURE] if feature else [])
          and entry["target"]["src_path"] == str(WORKSPACE / "crates/trnm-worker-agent/src/main.rs")
          and image.resolve(strict=True).is_relative_to(target), "Wrong ordinary image")
    symbols = invoke(["nm", "--defined-only", image], env).splitlines()
    bound(not any(line.split()[-1:] == [b"f0"] for line in symbols), "Unnamespaced native entry leaked")
    counts = tuple(sum(line.split()[-1:] == [name] for line in symbols)
                   for name in (SYMBOL, DIGEST_SYMBOL))
    bound(counts == (int(state), int(payload)), f"{mode}: wrong independently read link symbol roster")
    check_cargo_context(WORKSPACE, env)
    return image, counts


def selected_env(env, state, payload):
    selected = dict(env)
    if state:
        selected[PROFILE] = "selfhost"
    if payload:
        selected[DIGEST_PROFILE] = "selfhost"
    return selected


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--frozen-transcript-sha256", required=True)
    args = parser.parse_args()
    bound(all(re.fullmatch("[0-9a-f]{64}", value)
              for value in (args.archive_sha256, args.frozen_transcript_sha256)),
          "Supplied exact reviewed publication/archive digests required")
    source = source_guard(args.archive_sha256)
    cargo, env, runtime = toolchain()
    env.pop(PROFILE, None)
    env.pop(DIGEST_PROFILE, None)
    runtime = {k: v for k, v in runtime.items() if not k.startswith("TRNM_")}
    runtime["PATH"] = ""
    profiles, expected, salts = {}, None, set()
    with tempfile.TemporaryDirectory(prefix="trnm-worker-payload-normal-") as td:
        root = Path(td)
        target = root / "target"
        for mode, (_, state, payload) in MODES.items():
            desired = selected_env(env, state, payload)
            previous, symbols = checked_build(cargo, target, desired, mode)
            # Copy actual verified newly built image bytes into a unique
            # private file; subsequent work cannot reuse Cargo's mutable name.
            image = root / f"verified-{mode}"
            raw = previous.read_bytes()
            with image.open("xb") as file:
                file.write(raw)
            image.chmod(0o500)
            pinned = digest(raw)
            bound(digest(previous.read_bytes()) == pinned and digest(image.read_bytes()) == pinned,
                  "Selected binary changed before ordinary operations")
            output, rows, maximum = normal_flow(image, root / f"effects-{mode}", runtime, salts)
            observed = (output, rows, maximum)
            transcript = digest(json.dumps(observed).encode())
            bound(transcript == args.frozen_transcript_sha256 and len(output) == len(rows) == 21,
                  "Ordinary CLI differs from published original/Direct/Selfhost replay")
            if expected is None:
                expected = observed
            bound(observed == expected and digest(image.read_bytes()) == pinned
                  and digest(previous.read_bytes()) == pinned, "Candidate CLI/source profile mismatch")
            profiles[mode] = {"worker_sha256": pinned, "state_symbols": symbols[0],
                              "payload_digest_symbols": symbols[1], "actual_execute": len(output),
                              "actual_run_once": len(rows), "max_cli_payload_bytes": maximum,
                              "max_plus_one_exec_e2big": True, "transcript_sha256": transcript}

        # Not an assigned process/network replay: this existing unchanged
        # Rust test suite calls actual main::execute_payload and local-only
        # salt journal code under the digest-selected build.
        legacy = invoke([cargo, "test", "--locked", "--offline", "--manifest-path", WORKSPACE / "Cargo.toml",
                         "-p", "trnm-worker-agent", "--bin", "trnm-worker-agent",
                         "--features", FEATURE, "--target-dir", target, "tests_commit_salt_security::"],
                        selected_env(env, False, True))
        tested = re.search(rb"test result: ok\. ([0-9]+) passed; 0 failed; 0 ignored", legacy)
        bound(tested and int(tested[1]) > 0 and b"equal_public_task_identity_does_not_predict_unrevealed_commit_salts" in legacy,
              "Original Rust entry/entropy test suite did not actually run")
    bound(len(salts) == 210 and source_guard(args.archive_sha256) == source,
          "Profile salts or exact reviewed source roster changed")
    print(json.dumps({"source_base": BASE, "profiles": profiles, "rust_delta_sha256": source,
                      "archive_sha256": args.archive_sha256, "distinct_actual_os_salts": len(salts),
                      "assigned_entry_and_rust_hash_source_fence": True,
                      "legacy_entry_tests_under_digest_profile": int(tested[1]),
                      "assigned_adapter_replay": False, "assigned_8mib_runtime_accepted": False,
                      "production": False, "submission": False, "templates_executed": False}, sort_keys=True))


if __name__ == "__main__":
    main()
