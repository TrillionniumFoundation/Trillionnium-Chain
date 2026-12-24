"""Compile the standalone boundary and a real frozen Worker owner without tracked Rust edits."""
from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess
import tempfile

from hia.platform.auth_delta_candidate.run_signed_h1 import check_cargo_context, toolchain
from hia.tests.check_worker_task_state_advance_cli import (
    ANCHOR, CANDIDATE_BINDING, JOURNAL, PARSE_BINDING, SOURCE_SHA, concurrency_and_cold,
    frozen, held_lock_refusal, native_object, precedence_and_inode, prepare, run_scenarios, scenarios,
)
from hia.tests.check_worker_workflow_display_cli import bound, compile_binary

MODULE = Path(__file__).resolve().parent
ROOT = MODULE.parents[2]
ARCHIVE = MODULE / "native/selfhost.hex"
SOURCE = ROOT / "hia/src/worker_agent/task_state_advance.hepta"
PROFILE = "TRNM_WORKER_TASK_STATE_PROFILE"
SYMBOL = b"trnm_worker_task_state_hia_v1"
OBJECT_SHA = "e9f711abf2585175039f4f90fed593e591adbb8ffcc4889e725899d3317211da"
TEXT_SHA = "a36a57ea6f09a9bcec4dd5e25d4e41045f3b5b9ab55e547d0fca6cf14ab38578"
ARCHIVE_SHA = "35032eac69ec1de97556e53bbbfd2821f3cd7e8581308b91eba9d3eb91b15786"
ORIGINAL_TRANSCRIPT = "f2bb47b3c70ffdbe31a46f115d168f04aee0929ebbee631d732342e2a2429120"

STATIC = b"""    use trnm_worker_task_state_static::AdvanceError;
    let advanced = trnm_worker_task_state_static::advance(state.last_task_id)
        .ok_or_else(|| anyhow!("native worker task state profile unavailable"))?
        .map_err(|error| match error {
            AdvanceError::Exhausted => anyhow!("worker task identity exhausted"),
            AdvanceError::InvalidResponse => anyhow!("invalid native worker task state output"),
        })?;
    atomic_write(path, advanced.json())?;
    Ok(advanced.identity())"""


def digest(data):
    return sha256(data).hexdigest()


def run(command, **options):
    return subprocess.run(command, capture_output=True, timeout=240, check=False, **options)


def checked(command, **options):
    result = run(command, **options)
    bound(result.returncode == 0, f"{command[0]}: {result.stderr[-5000:]!r} {result.stdout[-5000:]!r}")
    return result.stdout


def artifact(root, env):
    root.mkdir()
    pristine, pristine_sha = native_object(root, "selfhost", env)
    obj, archive = root / "task_state.o", root / "libtrnm_worker_task_state_hia.a"
    checked(["objcopy", "--redefine-sym", "f0=" + SYMBOL.decode(), pristine, obj], env=env)
    bound(len(obj.read_bytes()) == 4840 and digest(obj.read_bytes()) == OBJECT_SHA,
          "Renamed object differs")
    for i, path in enumerate((pristine, obj)):
        text = root / f"text-{i}"
        checked(["objcopy", "--dump-section", f".text={text}", path, root / f"copy-{i}.o"], env=env)
        bound(digest(text.read_bytes()) == TEXT_SHA, "Native text changed")
    symbols = checked(["nm", "-g", obj], env=env).splitlines()
    bound(len(symbols) == 1 and symbols[0].split()[1:] == [b"T", SYMBOL],
          "Unexpected native symbol or import")
    checked(["ar", "crsD", archive.name, obj.name], cwd=root, env=env)
    content = archive.read_bytes()
    bound(content == bytes.fromhex(ARCHIVE.read_text()) and len(content) == 5006
          and digest(content) == ARCHIVE_SHA, "Bundled archive is not reproducible")
    return {"pristine_object": pristine_sha, "renamed_object": OBJECT_SHA,
            "text": TEXT_SHA, "archive": ARCHIVE_SHA,
            "objcopy": checked(["objcopy", "--version"], env=env).splitlines()[0].decode()}


def build_standalone(cargo, target, env):
    check_cargo_context(MODULE, env)
    fixed = ["--manifest-path", MODULE / "Cargo.toml", "--offline", "--locked", "--target-dir", target]
    checks = {}
    for key, profile in (("disabled", env), ("selfhost", dict(env, **{PROFILE: "selfhost"}))):
        output = checked([cargo, "test", *fixed], cwd=MODULE, env=profile)
        bound(b"test default_disabled_or_fixed_selfhost_selected ... ok" in output,
              "Standalone ABI test not executed")
        checks[key] = True
    selected = dict(env, **{PROFILE: "selfhost"})
    raw = checked([cargo, "build", *fixed, "--message-format=json"], cwd=MODULE, env=selected)
    events = [json.loads(line) for line in raw.splitlines()]
    bound(events[-1] == {"reason": "build-finished", "success": True}, "Standalone build did not resolve")
    files = [Path(name) for e in events if e.get("reason") == "compiler-artifact"
             and e["manifest_path"] == str(MODULE / "Cargo.toml")
             for name in e["filenames"]]
    [script] = [p for p in files if p.name == "build-script-build"]
    [rlib] = [p for p in files if p.suffix == ".rlib"]
    bound(all(p.is_file() and p.resolve(strict=True).is_relative_to(target) for p in (script, rlib)),
          "Standalone build artifact escaped")
    check_cargo_context(MODULE, env)
    return rlib, script, checks


def prepare_worker(root, archive, inventory):
    footprint = prepare(root, archive, inventory, "original")
    path = root / JOURNAL
    raw = path.read_bytes()
    bound(raw.count(PARSE_BINDING) == 1 and raw.count(ANCHOR) == 1 and STATIC not in raw,
          "Wrong frozen Worker journal seam")
    edited = raw.replace(PARSE_BINDING, CANDIDATE_BINDING).replace(ANCHOR, STATIC)
    bound(edited.replace(STATIC, ANCHOR).replace(CANDIDATE_BINDING, PARSE_BINDING) == raw,
          "Non-journal Worker source change")
    path.write_bytes(edited)
    footprint = {**footprint, JOURNAL: (footprint[JOURNAL][0],
                 sha1(f"blob {len(edited)}\0".encode() + edited, usedforsecurity=False).hexdigest())}
    frozen.physical(root, footprint)
    return footprint


def static_worker(cargo, env, directory, target, rlib):
    workspace = directory / "trillionnium"
    check_cargo_context(workspace, env)
    original = workspace / "crates/trnm-worker-agent/src/main.rs"
    raw = checked([cargo, "rustc", "--offline", "--locked", "-p", "trnm-worker-agent",
                   "--bin", "trnm-worker-agent", "--manifest-path", workspace / "Cargo.toml",
                   "--target-dir", target, "--message-format=json", "--",
                   "--extern", f"trnm_worker_task_state_static={rlib}",
                   "-L", f"dependency={rlib.parent / 'deps'}"], cwd=workspace, env=env)
    events = [json.loads(line) for line in raw.splitlines()]
    bound(events[-1] == {"reason": "build-finished", "success": True}, "Worker build failed")
    [entry] = [e for e in events if e.get("reason") == "compiler-artifact"
               and e["target"]["kind"] == ["bin"] and e["target"]["name"] == "trnm-worker-agent"]
    binary = Path(entry["executable"])
    bound(not entry["fresh"] and not entry["features"] and not entry["profile"]["test"]
          and entry["target"]["src_path"] == str(original)
          and binary.resolve(strict=True).is_relative_to(target), "Wrong ordinary Worker image")
    check_cargo_context(workspace, env)
    return binary


def compare_workers(cargo, root, env, runtime, rlib):
    bound(frozen.git_oid(frozen.ORACLE + ":trillionnium") == frozen.RUST
          and frozen.git_oid(frozen.ORACLE + ":config/pon") == frozen.PON, "Wrong original Rust tree")
    inventory = frozen.expected(frozen.ORACLE)
    archive = frozen.git("archive", "--format=tar", frozen.ORACLE, *frozen.ROOTS)
    results, expected = {}, None
    target = root / "worker-target"
    for key in ("original", "static-selfhost"):
        profile = root / key
        profile.mkdir(mode=0o700)
        source = profile / "source"
        if key == "original":
            footprint = prepare(source, archive, inventory, "original")
            binary = compile_binary(cargo, env, source, target, None)
        else:
            footprint = prepare_worker(source, archive, inventory)
            binary = static_worker(cargo, env, source, target, rlib)
        defined = checked(["nm", "--defined-only", binary], env=env).splitlines()
        bound(sum(line.split()[-1:] == [SYMBOL] for line in defined) == (key != "original"),
              "Wrong original/native symbol provenance")
        binary_sha = digest(binary.read_bytes())
        rows = (scenarios(binary, profile, runtime),
                run_scenarios(binary, profile / "run-once", runtime),
                concurrency_and_cold(binary, profile / "parallel", runtime),
                precedence_and_inode(binary, profile, runtime),
                held_lock_refusal(binary, profile / "held-lock", runtime))
        frozen.physical(source, footprint)
        bound(digest(binary.read_bytes()) == binary_sha, "Worker binary changed")
        if expected is None:
            expected = rows
        transcript = digest(json.dumps(rows).encode())
        bound(rows == expected and transcript == ORIGINAL_TRANSCRIPT,
              "Frozen Rust and static Worker state transcripts differ")
        results[key] = {"binary_sha256": binary_sha, "journal_blob": footprint[JOURNAL][1],
                        "transcript_sha256": transcript, "processes": 25}
    return results


def reject_script(root, script, env):
    fake = root / "isolated"
    module = fake / MODULE.relative_to(ROOT)
    source = fake / SOURCE.relative_to(ROOT)
    archive = fake / ARCHIVE.relative_to(ROOT)
    source.parent.mkdir(parents=True)
    archive.parent.mkdir(parents=True)
    original = SOURCE.read_bytes()
    encoded = ARCHIVE.read_text()
    source.write_bytes(original)
    archive.write_text(encoded)
    output = root / "rejected"
    output.mkdir()
    base = dict(env, OUT_DIR=str(output), **{PROFILE: "selfhost"}, CARGO_CFG_TARGET_OS="linux",
                CARGO_CFG_TARGET_ARCH="x86_64", CARGO_CFG_TARGET_ENDIAN="little",
                CARGO_CFG_TARGET_POINTER_WIDTH="64")

    def reject(settings, message):
        result = run([script], cwd=module, env=settings)
        bound(result.returncode != 0 and message in result.stderr and not any(output.iterdir()),
              f"Missing controlled refusal: {result.stderr!r}")

    reject(dict(base, **{PROFILE: "other"}), b"unsupported Worker task-state build profile")
    reject(dict(base, CARGO_CFG_TARGET_ARCH="aarch64"), b"requires little-endian Linux x86_64")
    source.write_bytes(original + b"\n")
    reject(base, b"HIA source identity differs")
    source.write_bytes(original)
    archive.write_text(("0" if encoded[0] != "0" else "1") + encoded[1:])
    reject(base, b"static archive identity differs")
    return {"unknown_profile": True, "unsupported_target": True, "wrong_source": True,
            "forged_archive": True, "build_script_only": True}


def main():
    cargo, env, runtime = toolchain()
    env.pop(PROFILE, None)
    runtime = {k: v for k, v in runtime.items() if not k.startswith("TRNM_")}
    runtime["PATH"] = ""
    bound(digest(SOURCE.read_bytes()) == SOURCE_SHA, "Wrong HIA owner")
    with tempfile.TemporaryDirectory(prefix="trnm-worker-static-state-") as directory:
        root = Path(directory)
        provenance = artifact(root / "reproduce", env)
        rlib, script, standalone = build_standalone(cargo, root / "standalone-target", env)
        rlib_sha = digest(rlib.read_bytes())
        negatives = reject_script(root, script, env)
        profiles = compare_workers(cargo, root, env, runtime, rlib)
        bound(digest(rlib.read_bytes()) == rlib_sha and digest(SOURCE.read_bytes()) == SOURCE_SHA,
              "Selected archive or source changed")
        print(json.dumps({"frozen_original": frozen.ORACLE, "archive_provenance": provenance,
                          "standalone": standalone, "standalone_rlib_sha256": rlib_sha,
                          "profiles": profiles, "build_negative_controls": negatives,
                          "tracked_worker_changed": False, "production": False, "submission": False},
                         sort_keys=True))


if __name__ == "__main__":
    main()
