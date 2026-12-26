"""Run real native Cargo hook selection and integrity refusals in owned views."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import traceback

from . import static_build as native

ROOT = native.ROOT
BOUNDARY = native.BOUNDARY
HARNESS = "hia/tests/rust_worker_shell_leaf_aarch64_build.rs"
PUBLICATION = ("shell_leaf_manifest.json", "shell_leaf_binding.rs", "shell_leaf_archive.hex")
need, read, identity, put, jb = native.need, native.read, native.identity, native.put, native.jb


def qualify(output, publication, vendor, cargo):
    need(platform.system() == "Linux" and platform.machine() == "aarch64",
         "actual native Linux AArch64 build-hook execution required")
    output, publication, vendor = (Path(p).absolute() for p in (output, publication, vendor))
    need(output.resolve() == output and not output.exists() and not output.is_relative_to(ROOT),
         "fresh external qualification output required")
    output.mkdir(parents=True, mode=0o700)
    commands = native.support.Commands(output)
    result = {"schema": "trnm.worker-shell-leaf-aarch64.hook-qualification.v1", "status": "FAIL"}
    rows = []
    try:
        manifest = json.loads(read(publication / "shell_leaf_manifest.json")[0])
        need(manifest["schema"] == "trnm.worker-shell-leaf-aarch64.static.v1"
             and manifest["sources"] == native.sources(), "exact current native publication required")
        original = {name: read(ROOT / name) for name in manifest["sources"]}
        view = output / "source"
        for name, (raw, pin) in original.items():
            put(view / name, raw, pin["mode"])
        native_dir = view / BOUNDARY / "native/shell_leaf_aarch64_v1"
        for name in PUBLICATION:
            put(native_dir / name, read(publication / name)[0])
        harness = output / "harness"
        put(harness / "Cargo.toml", (
            '[package]\nname="trnm-worker-leaf-hook-qualification"\nversion="0.0.0"\nedition="2021"\n'
            '[workspace]\n[[bin]]\nname="leaf-hook"\npath=' + json.dumps(str(view / HARNESS)) + '\n'
            '[dependencies]\nhex="=0.4.3"\nsha2="=0.10.9"\n').encode())
        config = output / "cargo-config.toml"
        put(config, ('[source.crates-io]\nreplace-with="vendored-sources"\n'
                     '[source.vendored-sources]\ndirectory=' + json.dumps(str(vendor)) + '\n').encode())
        commands.run([str(cargo), "build", "--offline", "--manifest-path", harness / "Cargo.toml",
                      "--config", config, "--target-dir", output / "target"], harness)
        executable = output / "target/debug/leaf-hook"
        clean = {k: v for k, v in os.environ.items()
                 if not k.startswith(("TRNM_WORKER_", "CARGO_FEATURE_", "CARGO_CFG_TARGET_",
                                      "LEAF_HARNESS_")) and k not in ("HOST", "TARGET", "OUT_DIR")}
        selected = {"TRNM_WORKER_DECISIONS_PROFILE": "aarch64-direct",
                    "TRNM_WORKER_CLOCK_PROFILE": "aarch64-direct",
                    "CARGO_FEATURE_CLOCK_CANDIDATE": "1", "CARGO_FEATURE_DECISIONS_CANDIDATE": "1",
                    "CARGO_MANIFEST_DIR": str(view / BOUNDARY), "HOST": native.TARGET, "TARGET": native.TARGET,
                    "CARGO_CFG_TARGET_ARCH": "aarch64", "CARGO_CFG_TARGET_OS": "linux",
                    "CARGO_CFG_TARGET_ENV": "gnu", "CARGO_CFG_TARGET_ENDIAN": "little",
                    "CARGO_CFG_TARGET_POINTER_WIDTH": "64"}
        source = view / native.semantic.SOURCE

        def run_case(name, overrides=None, *, reject=None, change=None, after_prepare=None, existing=False):
            out = output / "cases" / name
            out.mkdir(parents=True)
            env = dict(clean, **selected, OUT_DIR=str(out))
            for key, value in (overrides or {}).items():
                if value is None:
                    env.pop(key, None)
                else:
                    env[key] = value
            if after_prepare is not None:
                env["LEAF_HARNESS_CHANGE_AFTER_PREPARE"] = str(after_prepare)
            changed_path = change[0] if change is not None else after_prepare
            saved = read(changed_path) if changed_path is not None else None
            if change is not None:
                path, kind = change
                if kind == "mode":
                    path.chmod(0o600)
                else:
                    raw = bytearray(saved[0]); raw[-1] ^= 1; path.write_bytes(raw)
            if existing:
                archive = bytes.fromhex(read(publication / "shell_leaf_archive.hex")[0].decode())
                target = out / ("libtrnm_worker_shell_leaf_aarch64_" + identity(archive)["sha256"][:16] + ".a")
                put(target, archive[:-1] + bytes([archive[-1] ^ 1]))
            try:
                completed = commands.logged([executable], cwd=view, env=env, capture_output=True, timeout=60)
                if reject is not None:
                    need(completed.returncode != 0 and reject.encode() in completed.stderr,
                         "required refusal did not occur: " + name)
                    need(b"cargo::metadata=worker_shell_leaf=" not in completed.stdout
                         and b"cargo::rustc-link-lib=" not in completed.stdout,
                         "rejected hook published link metadata: " + name)
                    if not existing:
                        need(not list(out.glob("*.a")), "refused hook staged an archive: " + name)
                else:
                    need(completed.returncode == 0, "hook selection failed: " + name)
                rows.append({"case": name, "returncode": completed.returncode, "refusal": reject,
                             "stdout": identity(completed.stdout), "stderr": identity(completed.stderr)})
                return completed
            finally:
                if saved is not None:
                    changed_path.write_bytes(saved[0]); changed_path.chmod(saved[1]["mode"])

        dormant = run_case("feature_without_profile", {"TRNM_WORKER_DECISIONS_PROFILE": None})
        need(b"cargo::rustc-link-lib=" not in dormant.stdout, "unselected leaf linked")
        delegated = run_case("selfhost_delegated", {"TRNM_WORKER_DECISIONS_PROFILE": "selfhost"})
        need(b"cargo::rustc-link-lib=" not in delegated.stdout, "selfhost linked an ARM leaf")
        active = run_case("selected_native")
        need(b"cargo::metadata=worker_shell_leaf=aarch64-direct" in active.stdout
             and b"cargo::rustc-link-lib=static=trnm_worker_shell_leaf_aarch64_" in active.stdout,
             "native leaf metadata or library is missing")
        run_case("clock_mode_missing", {"TRNM_WORKER_CLOCK_PROFILE": None}, reject="explicit direct clock owner")
        run_case("clock_feature_missing", {"CARGO_FEATURE_CLOCK_CANDIDATE": None}, reject="clock-candidate")
        run_case("decisions_feature_missing", {"CARGO_FEATURE_DECISIONS_CANDIDATE": None}, reject="decisions-candidate")
        run_case("wrong_host", {"HOST": "x86_64-unknown-linux-gnu"}, reject="host and target")
        run_case("wrong_target", {"TARGET": "aarch64-apple-darwin"}, reject="host and target")
        run_case("wrong_endian", {"CARGO_CFG_TARGET_ENDIAN": "big"}, reject="target properties differ")
        run_case("stale_hia_source", reject="digest differs", change=(source, "bytes"))
        run_case("source_mode", reject="source mode differs", change=(source, "mode"))
        run_case("manifest_bytes", reject="digest differs", change=(native_dir / PUBLICATION[0], "bytes"))
        run_case("archive_bytes", reject="digest differs", change=(native_dir / PUBLICATION[2], "bytes"))
        run_case("source_changed_after_prepare", reject="digest differs", after_prepare=source)
        run_case("archive_changed_after_prepare", reject="digest differs", after_prepare=native_dir / PUBLICATION[2])
        run_case("stale_staged_archive", reject="digest differs", existing=True)
        need(all(read(ROOT / name) == value for name, value in original.items()),
             "actual product sources changed during private qualification")
        result.update(status="NATIVE_BUILD_HOOK_SELECTION_AND_REFUSALS_PASSED", cases=rows,
                      native_host={"system": platform.system(), "machine": platform.machine()},
                      publication=identity(read(publication / "shell_leaf_manifest.json")[0]),
                      product_source_unchanged=True, historical_guards_modified=False,
                      whole_worker_qualified=False)
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        result["cases"] = rows
        raise
    finally:
        result["commands"] = commands.rows
        put(output / "result.json", jb(result), 0o600)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--publication", required=True, type=Path)
    parser.add_argument("--vendor", required=True, type=Path)
    parser.add_argument("--cargo", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(qualify(args.output, args.publication, args.vendor, args.cargo), sort_keys=True))
