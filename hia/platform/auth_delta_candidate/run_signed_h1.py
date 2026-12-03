"""Opt-in, source-bound four-profile run of the normal signed-h1 Node example."""
import hashlib
import json
import mmap
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from .bind_prepared_node import ROSTER, bind_receipt
from .build import PARTS, ROOT, STOCKS, binding, clean, need, read
from .prepare_node import BASE
from .qualify_signed_h1 import NODE, TARGET
from .verify_dual_source import expected, physical

RUST = "59807616e1fa2540724bfbac14d7976d7e4a3860"
MODES = ("original", "candidate-default", *STOCKS)
EXAMPLE = "auth_delta_candidate_signed_h1"
SIGNED_SPLICES = frozenset(map(str, (TARGET, NODE / "src/store/qualify_auth_signed_h1.rs",
                                       NODE / "src/store.rs", NODE / "src/lib.rs",
                                       NODE / "src/store/native_authenticated.rs")))


def call(argv, *, data=None, env=None, timeout=240, cwd=ROOT):
    p = subprocess.run(argv, cwd=cwd, input=data, capture_output=True, env=env, timeout=timeout)
    if p.returncode:
        source = [line for line in p.stdout.splitlines() if b'"reason":"compiler-message"' in line]
        diagnostic = b"\n".join(source[-3:]) + b"\n" + p.stderr[-4500:]
        raise ValueError(f"fixed qualification command failed ({argv[0]}, {p.returncode}): {diagnostic[-10000:]!r}")
    return p


def sha(b):
    return hashlib.sha256(b).hexdigest()


def verify_build_source(tree, frozen, prep_changes, signed_changes, *, candidate):
    """Check the physical build tree against frozen blobs and the fixed splices."""
    need(tree.is_absolute() and tree.resolve(strict=True) == tree and tree.is_dir(),
         "expected a canonical physical build tree")
    need(set(signed_changes) == SIGNED_SPLICES
         and set(prep_changes) == ({str(p) for p in ROSTER} if candidate else set()),
         "wrong exact build source splice roster")
    need({p.name for p in tree.iterdir()} == {"trillionnium", "config"}
         and (tree / "config").is_dir() and not (tree / "config").is_symlink()
         and {p.name for p in (tree / "config").iterdir()} == {"pon"},
         "unexpected build source root entries")
    inventory = dict(frozen)
    for name, digest in {**prep_changes, **signed_changes}.items():
        raw = read(tree / name, 1024 * 1024)
        need(sha(raw) == digest, "authored build source drift: " + name)
        mode = frozen[name][0] if name in frozen else "100644"
        header = b"blob " + str(len(raw)).encode() + b"\0"
        inventory[name] = (mode, hashlib.sha1(header + raw, usedforsecurity=False).hexdigest())
    physical(tree, inventory)
    return sha(json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode())


def check_cargo_context(cwd, env):
    """Refuse ambient Cargo config, Rust flag and wrapper overrides for this probe."""
    need(cwd.is_absolute() and cwd.resolve(strict=True) == cwd and cwd.is_dir(),
         "noncanonical isolated Cargo workdir")
    home = Path(env["CARGO_HOME"]) if env.get("CARGO_HOME") else Path(env["HOME"]) / ".cargo"
    need(home.is_absolute() and home.resolve() == home, "noncanonical Cargo home")
    for root in (home, *(path / ".cargo" for path in (cwd, *cwd.parents))):
        need(not root.is_symlink(), "linked Cargo configuration directory")
        for name in ("config", "config.toml"):
            path = root / name
            need(not (path.exists() or path.is_symlink()), "ambient Cargo configuration is not qualified")
    overrides = {
        "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
        "CARGO_BUILD_RUSTC", "CARGO_BUILD_RUSTC_WRAPPER", "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER",
        "CARGO_BUILD_RUSTFLAGS", "CARGO_BUILD_TARGET",
    }
    for key, value in env.items():
        targeted = key.startswith("CARGO_TARGET_") and key.endswith(("_RUSTFLAGS", "_LINKER", "_RUNNER"))
        profile = key.startswith("CARGO_PROFILE_") and key != "CARGO_PROFILE_DEV_DEBUG"
        need(not (value and (key in overrides or targeted or profile)), "unqualified Cargo override: " + key)


def preset(stock, toolchain_env):
    raw = call([sys.executable, "-B", "-m", "hia.platform.auth_delta_candidate.prepare_node", stock],
               env=toolchain_env).stdout
    prep = json.loads(raw)
    need(prep["preset"] == stock and prep["production"] is False, "wrong generated preset")
    bind_receipt(stock, prep)
    splices = json.loads(call(
        [sys.executable, "-B", "-m", "hia.platform.auth_delta_candidate.qualify_signed_h1"],
        data=raw, env=toolchain_env,
    ).stdout)
    need(set(splices) == {"original", "candidate"}, "wrong standalone splice roles")
    return prep, splices


def toolchain():
    rustc = Path(os.environ["TRNM_HIA_RUSTC"])
    need(rustc.is_absolute() and rustc.is_file() and not rustc.is_symlink(), "select the pinned Rust compiler")
    rv = call([rustc, "-Vv"], timeout=10).stdout
    need(f"commit-hash: {RUST}\n".encode() in rv and b"host: x86_64-unknown-linux-gnu\n" in rv,
         "wrong compiler or host")
    sysroot = Path(call([rustc, "--print", "sysroot"], timeout=10).stdout.decode().strip())
    need(rustc == sysroot / "bin/rustc", "compiler does not belong to the pinned toolchain")
    cargo = sysroot / "bin/cargo"
    need(call([cargo,"--version"],timeout=10).stdout.startswith(b"cargo 1.95.0 "), "wrong paired Cargo")
    runtime = {k:v for k,v in os.environ.items() if k not in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")}
    compile_env = {**runtime, "RUSTC": str(rustc), "CARGO_BUILD_JOBS": "2", "CARGO_INCREMENTAL": "0",
                   "CARGO_PROFILE_DEV_DEBUG": "0", "LD_LIBRARY_PATH": str(sysroot / "lib")}
    return cargo, compile_env, runtime


def run():
    need(len(sys.argv) == 1, "the fixed standalone qualification takes no arguments")
    pin = binding()
    start = clean(pin)
    frozen = expected(BASE)
    cargo, build_env, runtime = toolchain()
    prepared = {stock: preset(stock, build_env) for stock in STOCKS}
    images = []
    for stock in STOCKS:
        prep, _ = prepared[stock]
        need((prep["package"]["head"], prep["package"]["tree"]) == start, "wrong packaged source")
        store = Path(prep["candidate"]) / "trillionnium/crates/trnm-pon-node/src/store"
        for part in PARTS:
            raw = (store / f"candidate-{part}.so").read_bytes()
            need(sha(raw) == pin["pieces"][part][stock]["sha256"], "embedded image drift")
            images.append(raw)
    evidence = {}
    baseline = None
    with tempfile.TemporaryDirectory(prefix="trnm-auth-signed-normal-target-", dir="/tmp") as tmp:
        target = Path(tmp)
        for mode in MODES:
            stock = mode if mode in STOCKS else "direct"
            prep, splices = prepared[stock]
            where = "original" if mode == "original" else "candidate"
            is_candidate = where == "candidate"
            tree = Path(prep[where])
            changes = prep["candidate_inputs"] if is_candidate else {}
            source_digest = verify_build_source(tree, frozen, changes, splices[where], candidate=is_candidate)
            manifest = tree / "trillionnium/Cargo.toml"
            opts = ["--features", "auth-delta-candidate"] if mode in STOCKS else []
            args = ["--offline", "--locked", "--manifest-path", manifest, "--target-dir", target, "-p", "trnm-pon-node"]
            # Manifest-path alone does not control Cargo config discovery.
            # Run both Cargo commands from the verified profile, not ROOT.
            cargo_cwd = manifest.parent
            check_cargo_context(cargo_cwd, build_env)
            call([cargo, "clean", *args], env=build_env, cwd=cargo_cwd)
            compiled = call([cargo, "build", *args, "--example", EXAMPLE,
                             "--message-format=json", *opts], env=build_env, cwd=cargo_cwd)
            check_cargo_context(cargo_cwd, build_env)
            events = [json.loads(line) for line in compiled.stdout.splitlines()]
            need(events[-1] == {"reason":"build-finished","success":True}, "incomplete normal Cargo build")
            [artifact] = [row for row in events if row.get("reason") == "compiler-artifact"
                          and row["target"]["kind"] == ["example"] and row["target"]["name"] == EXAMPLE]
            exe = Path(artifact["executable"])
            need(not artifact["fresh"] and not artifact["profile"]["test"] and
                 ("auth-delta-candidate" in artifact["features"]) == (mode in STOCKS) and
                 exe.resolve(strict=True).is_relative_to(target) and
                 Path(artifact["target"]["src_path"]) == manifest.parent / f"crates/trnm-pon-node/examples/{EXAMPLE}.rs",
                 "wrong fresh normal executable")
            with exe.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as view:
                embedded = [view.find(raw) >= 0 for raw in images]
                binary = sha(view)
            need(embedded == [mode=="direct"]*2 + [mode=="selfhost"]*2, "wrong actual embedded HIA bytes")
            got = call([exe], env=runtime, timeout=90)
            need(not got.stderr and sha(exe.read_bytes()) == binary, "changed executed image or noisy output")
            report = json.loads(got.stdout)
            need(report["wide_extent"] == 4752 and len(report["cold_table_digests"]) == 12 and
                 len(report["cancel_cold"]) == 2 and report["row_count"] > 0, "incomplete original typed transaction")
            if baseline is None:
                baseline = got.stdout
            need(got.stdout == baseline, "normal build diverged from immutable original runtime")
            need(verify_build_source(tree, frozen, changes, splices[where], candidate=is_candidate)
                 == source_digest, "isolated build source drift during execution")
            evidence[mode] = {"normal_executable_sha256":binary, "embedded_exact_images":embedded,
                              "source_inventory_sha256":source_digest, "stdout_sha256":sha(got.stdout)}
            print(mode + ": exact authenticated write, rollback and cold readback", file=sys.stderr, flush=True)
    need(clean(pin) == start, "release checkout drift during qualification")
    return {"schema":"trnm.auth-node-signed-h1-normal-run.v1","head":start[0],"tree":start[1],
            "original_rust":pin["rust_tree"],"profiles":evidence,"original_stdout":json.loads(baseline),
            "production":False,"main_activated":False}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
