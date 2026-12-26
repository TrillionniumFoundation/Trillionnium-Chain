"""Check retained native tests on a disposable copy of the experimental M09 tree."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from build import ROOT, OPTS, LIB, TARGETS, rustc, changes
from study import CRATE, source, require, sha

TESTS = [
    "shared_chunk_members_reuse_verified_bytes_after_prior_completion",
    "cache_complete_and_empty_batches_finish_once_without_new_transport",
    "shared_endpoint_serializes_and_idle_work_reaches_permanent_completion",
    "complete_strong_nine_real_tcp_members_keep_one_owner_and_full_readback",
    "complete_strong_missing_environment_failed_retry_keeps_full_charge_then_refuses_before_io",
    "complete_strong_readback_byte_refusal_preserves_pre_io_attempt_semantics",
    "complete_strong_all_cached_members_still_exhaust_finite_attempts_without_network",
    "complete_strong_cached_byte_allowance_is_shared_across_members_and_failures",
    "complete_strong_cancellation_after_actual_checked_bytes_is_latched_across_retry",
    "complete_strong_original_deadline_expires_after_actual_progress_without_renewal",
]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("candidate", "work", "deps", "testing"):
        p.add_argument("--"+key, type=Path, required=True)
    args = p.parse_args()
    root, work, deps, tree = (getattr(args, key).resolve() for key in
                              ("candidate", "work", "deps", "testing"))
    subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=root, check=True)
    metadata = json.loads((work/"build.json").read_bytes())
    require(source(root) == metadata["source"], "original source")
    require(changes(root, work/"experimental") == (ROOT/"entry.patch").read_bytes(),
            "patch correspondence")
    tree.mkdir(mode=0o700)
    shutil.copytree(work/"experimental"/"trillionnium", tree/"trillionnium")
    vectors = set()
    files = sorted((tree/CRATE/"src").rglob("*.rs"))
    for path in files:
        name = str(path.relative_to(tree))
        if name in TARGETS:
            require(sha(path.read_bytes()) == metadata["variants"]["experimental"]["sources"][name],
                    name)
        else:
            require(path.read_bytes() == (root/name).read_bytes(), name)
        vectors.update(re.findall(r'"/\.\./\.\./\.\./([^"]+\.json)"', path.read_text()))
    require(len(vectors) == 8, "eight test vectors")
    fixtures = {}
    for name in sorted(vectors):
        data = (root/name).read_bytes()
        obj = b"blob %d\0" % len(data)+data
        import hashlib
        target = subprocess.check_output(["git", "rev-parse", "HEAD:"+name], cwd=root, text=True)
        require(hashlib.sha1(obj).hexdigest() == target.strip(), "pinned vector")
        out = tree/name
        out.parent.mkdir(exist_ok=True, parents=True)
        out.write_bytes(data)
        fixtures[name] = sha(data)
    direct = {}
    for n, digest in metadata["rlibs"].items():
        require(sha((deps/n).read_bytes()) == digest, "unchanged dependencies")
        name = n.split("-")[0][3:]
        if name != LIB:
            direct[name] = deps/n
    ml = []
    for file in deps.glob("libml_dsa-*.rlib"):
        tag = file.stem.split("-")[-1]
        meta = deps.parent/".fingerprint"/f"ml-dsa-{tag}"/"lib-ml_dsa.json"
        if json.loads(json.loads(meta.read_text())["features"]) == ["alloc", "zeroize"]:
            ml.append(file)
    require(len(ml) == 1, "dev dependency")
    direct["ml_dsa"] = ml[0]
    compiler = subprocess.check_output(["rustc", "--version"], text=True).strip()
    require(compiler == metadata["rustc"], "rustc")
    flags = [*OPTS, CRATE+"/src/lib.rs"]
    env = dict(os.environ, CARGO_MANIFEST_DIR=str(tree/CRATE), CARGO_PKG_NAME="trnm-data-availability",
               CARGO_CRATE_NAME=LIB, CARGO_PKG_VERSION="0.1.0")
    cmd = ["clippy-driver", *flags, "--emit=metadata", "-Dwarnings", "-L", f"dependency={deps}"]
    for name, path in sorted(direct.items()):
        if name not in ("tempfile", "hex", "ml_dsa"):
            cmd.extend(["--extern", f"{name}={path}"])
    lint = subprocess.run(cmd, cwd=tree, env=env, capture_output=True, text=True)
    print("clippy library exit", lint.returncode, lint.stderr[:440], flush=True)
    rustc(tree, deps, [*flags, "--test", "-o", "unit"], direct)
    listed = subprocess.check_output([tree/"unit", "--list"], cwd=tree, text=True)
    tests = [s.removesuffix(": test") for s in listed.splitlines() if s.endswith(": test")]
    chosen = [name for name in tests if name.split("::")[-1] in TESTS]
    require(sorted(n.split("::")[-1] for n in chosen) == sorted(TESTS), "retained test selection")
    result = subprocess.run([tree/"unit", "--test-threads=1", "--exact", *chosen], cwd=tree,
                            capture_output=True, text=True)
    lines = [line for line in result.stdout.splitlines() if line.startswith("test ")]
    report = dict(sources=metadata["variants"]["experimental"]["sources"], fixtures=fixtures,
                  selected=chosen, rustc=compiler, unit_binary=sha((tree/"unit").read_bytes()),
                  lint_exit=lint.returncode, test_exit=result.returncode,
                  clippy=subprocess.check_output(["clippy-driver", "--version"], text=True).strip(),
                  script=sha((ROOT/"native.py").read_bytes()), ml_dsa=sha(ml[0].read_bytes()),
                  rust_files=len(files), log=lines)
    (tree/"native.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
    print(result.returncode, lines[-1], flush=True)
    result.check_returncode()
    lint.check_returncode()


if __name__ == "__main__":
    main()
