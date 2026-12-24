"""Qualify static Selfhost on ordinary Worker builds in the tracked checkout."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

from hia.platform.auth_delta_candidate.run_signed_h1 import check_cargo_context, toolchain
from hia.tests.check_worker_task_state_advance_cli import (
    SOURCE_SHA, native_object, precedence_and_inode, held_lock_refusal,
    concurrency_and_cold, run_scenarios, scenarios,
)
from hia.tests.check_worker_workflow_display_cli import bound

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT / "trillionnium"
CRATE = WORKSPACE / "crates/trnm-worker-task-state-boundary"
ARCHIVE = CRATE / "native/selfhost.hex"
SOURCE = ROOT / "hia/src/worker_agent/task_state_advance.hepta"
FEATURE = "worker-task-state-candidate"
PROFILE = "TRNM_WORKER_TASK_STATE_PROFILE"
SYMBOL = b"trnm_worker_task_state_hia_v1"
OBJECT_SHA = "e9f711abf2585175039f4f90fed593e591adbb8ffcc4889e725899d3317211da"
TEXT_SHA = "a36a57ea6f09a9bcec4dd5e25d4e41045f3b5b9ab55e547d0fca6cf14ab38578"
FROZEN_TRANSCRIPT_SHA = "f2bb47b3c70ffdbe31a46f115d168f04aee0929ebbee631d732342e2a2429120"
ARCHIVE_SHA = "35032eac69ec1de97556e53bbbfd2821f3cd7e8581308b91eba9d3eb91b15786"


def digest(data):
    return sha256(data).hexdigest()


def run(command, **options):
    return subprocess.run(command, capture_output=True, timeout=240, check=False, **options)


def command_ok(command, **options):
    result = run(command, **options)
    bound(result.returncode == 0, f"Command failed ({command[0]}): {result.stderr[-4000:]!r}")
    return result.stdout


def prove_archive(root, env):
    root.mkdir()
    original, pristine_sha = native_object(root, "selfhost", env)
    obj, archive = root / "task_state.o", root / "libtrnm_worker_task_state_hia.a"
    command_ok(["objcopy", "--redefine-sym", "f0=" + SYMBOL.decode(), original, obj], env=env)
    bound(len(obj.read_bytes()) == 4840 and digest(obj.read_bytes()) == OBJECT_SHA,
          "Renamed object differs")
    for i, path in enumerate((original, obj)):
        text = root / f"text-{i}"
        command_ok(["objcopy", "--dump-section", f".text={text}", path, root / f"copy-{i}.o"], env=env)
        bound(digest(text.read_bytes()) == TEXT_SHA, "Code section differs")
    symbols = command_ok(["nm", "-g", obj], env=env).splitlines()
    bound(len(symbols) == 1 and symbols[0].split()[1:] == [b"T", SYMBOL],
          "Unexpected native symbol or import")
    command_ok(["ar", "crsD", archive.name, obj.name], cwd=root, env=env)
    encoded = bytes.fromhex(ARCHIVE.read_text())
    content = archive.read_bytes()
    bound(content == encoded and len(content) == 5006 and digest(content) == ARCHIVE_SHA,
          "Bundled archive is not reproducible")
    return {"pristine_object": pristine_sha, "renamed_object": OBJECT_SHA,
            "text": TEXT_SHA, "archive": ARCHIVE_SHA,
            "objcopy": command_ok(["objcopy", "--version"], env=env).splitlines()[0].decode()}


def argv(cargo, target, has_feature):
    args = [cargo, "build", "--locked", "--offline", "--manifest-path", WORKSPACE / "Cargo.toml",
            "-p", "trnm-worker-agent", "--bin", "trnm-worker-agent",
            "--target-dir", target, "--message-format=json"]
    return args + (["--features", FEATURE] if has_feature else [])


def build(cargo, target, env, expected):
    check_cargo_context(WORKSPACE, env)
    result = run(argv(cargo, target, expected != "default"), cwd=WORKSPACE, env=env)
    events = [json.loads(line) for line in result.stdout.splitlines()]
    bound(result.returncode == 0, str(events[-4:])[-3200:] + str(result.stderr[-3000:]))
    check_cargo_context(WORKSPACE, env)
    binaries = [e for e in events if e.get("reason") == "compiler-artifact"
                and e["target"]["name"] == "trnm-worker-agent"
                and e["target"]["kind"] == ["bin"]]
    [entry] = binaries
    binary = Path(entry["executable"])
    bound(events[-1] == {"reason": "build-finished", "success": True}
          and not entry["profile"]["test"] and entry["features"] == ([] if expected == "default" else [FEATURE])
          and entry["target"]["src_path"] == str(WORKSPACE / "crates/trnm-worker-agent/src/main.rs")
          and binary.resolve(strict=True).is_relative_to(target), "Wrong tracked Worker binary")
    lines = command_ok(["nm", "--defined-only", binary], env=env).splitlines()
    linked = sum(line.split()[-1:] == [SYMBOL] for line in lines)
    bound(linked == (expected == "native"), "Opt-in/native link symbol evidence differs")
    scripts = [Path(name) for e in events if e.get("reason") == "compiler-artifact"
               and e["manifest_path"] == str(CRATE / "Cargo.toml") and e["target"]["kind"] == ["custom-build"]
               for name in e["filenames"] if Path(name).name == "build-script-build"]
    bound(all(path.is_file() and path.resolve(strict=True).is_relative_to(target) for path in scripts),
          "Wrong tracked bridge build-script artifact")
    return binary, scripts


def cases(binary, profile, runtime):
    profile.mkdir(mode=0o700)
    return (scenarios(binary, profile, runtime),
            run_scenarios(binary, profile / "run-once", runtime),
            concurrency_and_cold(binary, profile / "parallel", runtime),
            precedence_and_inode(binary, profile, runtime),
            held_lock_refusal(binary, profile / "held-lock", runtime))


def negative_controls(cargo, target, env, script, root):
    out = root / "reject-out"
    out.mkdir()
    fake = root / "isolated"
    fake_crate = fake / CRATE.relative_to(ROOT)
    fake_archive = fake / ARCHIVE.relative_to(ROOT)
    fake_source = fake / SOURCE.relative_to(ROOT)
    fake_archive.parent.mkdir(parents=True)
    fake_source.parent.mkdir(parents=True)
    enc = ARCHIVE.read_text()
    src = SOURCE.read_bytes()
    fake_archive.write_text(enc)
    fake_source.write_bytes(src)
    base = dict(env, OUT_DIR=str(out), **{PROFILE: "selfhost"}, CARGO_CFG_TARGET_OS="linux",
                CARGO_CFG_TARGET_ARCH="x86_64", CARGO_CFG_TARGET_ENDIAN="little",
                CARGO_CFG_TARGET_POINTER_WIDTH="64")

    def refuse(scope, call, error):
        bound(call.returncode != 0 and error in call.stderr, f"{scope}: expected {error!r}: {call.stderr!r}")

    # Both Cargo-level checks exercise the tracked actual Worker feature wiring.
    refuse("no Worker feature", run(argv(cargo, target, False), cwd=WORKSPACE,
                                   env=dict(env, **{PROFILE: "selfhost"})),
           b"requires --features worker-task-state-candidate")
    refuse("unknown Worker profile", run(argv(cargo, target, True), cwd=WORKSPACE,
                                         env=dict(env, **{PROFILE: "other"})),
           b"unsupported Worker task-state build profile")
    # These execute the same Cargo-built boundary build-script executable only;
    # no ARM64 toolchain or forged native object is run.
    refuse("unsupported target", run([script], cwd=fake_crate,
                                     env=dict(base, CARGO_CFG_TARGET_ARCH="aarch64")),
           b"requires little-endian Linux x86_64")
    fake_source.write_bytes(src + b"\n")
    refuse("wrong source", run([script], cwd=fake_crate, env=base), b"HIA source identity differs")
    fake_source.write_bytes(src)
    fake_archive.write_text(("0" if enc[0] != "0" else "1") + enc[1:])
    refuse("wrong static archive", run([script], cwd=fake_crate, env=base), b"static archive identity differs")
    bound(not any(out.iterdir()), "Rejected profile wrote instead of refusing")
    return {"cargo_feature_required": True, "unknown_profile": True, "build_script_unsupported_target": True,
            "build_script_bad_source": True, "build_script_forged_archive": True}


def main():
    cargo, env, runtime = toolchain()
    env.pop(PROFILE, None)
    runtime = {k: v for k, v in runtime.items() if not k.startswith("TRNM_")}
    runtime["PATH"] = ""
    bound(digest(SOURCE.read_bytes()) == SOURCE_SHA, "Wrong tracked HIA owner")
    with tempfile.TemporaryDirectory(prefix="trnm-worker-normal-state-") as td:
        root = Path(td)
        artifact = prove_archive(root / "reproduce", env)
        results, expected = {}, None
        target = root / "target"
        script = None
        for mode in ("default", "feature-unselected", "native"):
            selected = dict(env, **{PROFILE: "selfhost"}) if mode == "native" else env
            binary, scripts = build(cargo, target, selected, mode)
            if mode == "native":
                [script] = scripts
            digest_before = digest(binary.read_bytes())
            rows = cases(binary, root / mode, runtime)
            bound(digest(binary.read_bytes()) == digest_before, "Worker image changed")
            if expected is None:
                expected = rows
            bound(rows == expected, "Tracked default and native Worker transcripts differ")
            transcript_sha = digest(json.dumps(rows).encode())
            bound(transcript_sha == FROZEN_TRANSCRIPT_SHA, "Tracked Worker differs from frozen Rust replay")
            results[mode] = {"binary_sha256": digest_before, "processes": 25,
                             "transcript_sha256": transcript_sha}
        bound(script is not None and digest(SOURCE.read_bytes()) == SOURCE_SHA, "Source or build broke its pin")
        controls = negative_controls(cargo, target, env, script, root)
        print(json.dumps({"profiles": results, "native_artifact": artifact, "negative_controls": controls,
                          "production": False, "submission": False}, sort_keys=True))


if __name__ == "__main__":
    main()
