"""Compile two isolated M09 trees with exactly the same pinned dependencies."""
import argparse
import difflib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PREV = ROOT.parent/"cell_v10b_dependency_delivery"
BASE = ROOT.parent/"cell_v10b_three_modes"
sys.path.insert(0, str(BASE))
from study import CRATE, FLAGS, helpers, libraries, require, sha, source
from whole import foundation

TARGETS = [CRATE+"/src/cell/"+f for f in (
    "bep52_peer/release/content_v3.rs", "bep52_peer/release/members.rs",
    "bep52_storage/peer/parallel/members.rs")]
LIB = "trnm_data_availability"
OPTS = ["--edition=2021", "--crate-type=rlib", "--crate-name", LIB,
        "--cfg", 'feature="default"', "-Copt-level=0", "-Cdebuginfo=0",
        "-Ccodegen-units=4", "-Cdebug-assertions=yes", "-Coverflow-checks=yes"]


def pinned_deps(deps, lib):
    """Resolve the dependency fingerprints from this M09 Cargo test build."""
    fingerprints = deps.parent/".fingerprint"
    suffix = lib.stem.split("-")[-1]
    data = json.loads((fingerprints/f"trnm-data-availability-{suffix}"/
                       f"lib-{LIB}.json").read_bytes())
    require(json.loads(data["features"]) == ["default"] and not data["rustflags"], "profile")
    result = {}
    for _, name, _, value in data["deps"]:
        candidates = []
        for file in fingerprints.glob(f"*/lib-{name}"):
            if int.from_bytes(bytes.fromhex(file.read_text().strip()), "little") != value:
                continue
            tag = file.parent.name.split("-")[-1]
            path = deps/f"lib{name}-{tag}.rlib"
            if path.is_file():
                candidates.append(path)
        require(len(candidates) == 1, f"exact dependency {name}")
        result[name] = candidates[0]
    require(len(result) == 13, "dependency count")
    return result


def inputs():
    code = (PREV/"dependencies.rs").read_text()
    require(sha(code.encode()) == "6e412bfa50ad08b876f3a41716956d0897c620efdad5befe0a2d6c129a277026", "public fixture driver")
    common = code[code.index("type Mask"):code.index("enum Reader")]
    common += code[code.index("fn receipt"):code.index("fn acquire")]
    return {"foundation.rs": foundation(), "shared.rs": common.encode()}


def changes(before, after):
    chunks = []
    for p in TARGETS:
        chunks.extend(difflib.unified_diff(
            (before/p).read_text().splitlines(True), (after/p).read_text().splitlines(True),
            fromfile="a/"+p, tofile="b/"+p, n=3))
    return "".join(chunks).encode()


def rustc(work, deps, cmd, libs):
    args = ["rustc", *cmd, "-L", f"dependency={deps}"]
    for name, path in sorted(libs.items()):
        args.extend(["--extern", f"{name}={path}"])
    env = os.environ.copy()
    if "--crate-type=rlib" in cmd:
        env.update(CARGO_MANIFEST_DIR=str(work/CRATE), CARGO_PKG_NAME="trnm-data-availability",
                   CARGO_CRATE_NAME=LIB, CARGO_PKG_VERSION="0.1.0")
    subprocess.run(args, cwd=work, check=True, env=env)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("candidate", "work", "deps"):
        p.add_argument("--"+arg, type=Path, required=True)
    p.add_argument("--cargo", type=Path)
    args = p.parse_args()
    root, work, deps = args.candidate.resolve(), args.work.resolve(), args.deps.resolve()
    subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=root, check=True)
    native = source(root)
    linked = libraries(deps, args.cargo)
    direct = pinned_deps(deps, linked[LIB])
    compiler = subprocess.check_output(["rustc", "--version"], text=True).strip()
    require(compiler.startswith("rustc 1.95.0 "), "toolchain")
    patch = (ROOT/"entry.patch").read_bytes()
    require([line[6:] for line in patch.decode().splitlines() if line.startswith("+++ b/")]
            == TARGETS, "only three targets")
    work.mkdir(mode=0o700)
    files = helpers(root) | inputs()
    for name, body in files.items():
        (work/name).write_bytes(body)
    meta = {
        "source": native, "rustc": compiler, "flags": OPTS, "driver_flags": FLAGS,
        "support": {name: sha(data) for name, data in files.items()},
        "build": sha((ROOT/"build.py").read_bytes()), "patch": sha(patch),
        "rlibs": {path.name: sha(path.read_bytes()) for path in set(direct.values()) | set(linked.values())},
        "variants": {},
    }
    for name in ("original", "experimental"):
        tree = work/name
        shutil.copytree(root/CRATE/"src", tree/CRATE/"src")
        for manifest in (CRATE+"/Cargo.toml", "trillionnium/Cargo.toml"):
            shutil.copyfile(root/manifest, tree/manifest)
        if name == "experimental":
            subprocess.run(["patch", "--batch", "--forward", "--fuzz=0", "-p1"],
                           cwd=tree, input=patch, check=True)
            require(changes(work/"original", tree) == patch, "exact patch")
            subprocess.run(["rustfmt", "--edition", "2021", "--config", "skip_children=true",
                            "--check", *TARGETS], cwd=tree, check=True)
        rlib = tree/f"lib{LIB}.rlib"
        rustc(tree, deps, [*OPTS, CRATE+"/src/lib.rs", "-o", str(rlib)], direct)
        meta["variants"][name] = {"library": sha(rlib.read_bytes()),
                                  "sources": {n: sha((tree/n).read_bytes()) for n in TARGETS}}
        print(name, meta["variants"][name]["library"], flush=True)
    require(source(root) == native, "unchanged inputs")
    (work/"build.json").write_text(json.dumps(meta, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    main()
