"""Build the offline probe outside the repository. Never modifies the checked-in lock."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess

from public_consumer import CHAIN, HERE, LOCKS, git_bytes, require


OLD_LOCK = "994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87"
WITNESS = "c2951d602d504cb319be5367a8245b6e44a91f0a4f2ebf57f86599b289d1a2e1"


def compatible(current, historical):
    require(sha256(current).hexdigest() == LOCKS["original"]
            and sha256(historical).hexdigest() == OLD_LOCK, "unregistered lock input")
    packages = current.split(b"[[package]]")
    old = historical.split(b"[[package]]")
    for name in ("serde", "serde_core", "serde_derive", "serde_json"):
        key = ('\nname = "'+name+'"\n').encode()
        [replacement] = [part for part in old if part.startswith(key)]
        [index] = [i for i, part in enumerate(packages) if part.startswith(key)]
        packages[index] = replacement
    lock = b"[[package]]".join(packages)
    require(sha256(lock).hexdigest() == LOCKS["compatibility"], "unexpected graph")
    return lock


def stage(destination, old_lock):
    root = destination.resolve()
    require(not root.is_relative_to(CHAIN), "use a new directory outside this repository")
    workspace = root/"trillionnium"
    root.mkdir(mode=0o700)
    workspace.mkdir()
    shutil.copytree(CHAIN/"trillionnium/crates", workspace/"crates")
    shutil.copy(CHAIN/"trillionnium/Cargo.toml", workspace)
    (root/"config").symlink_to(CHAIN/"config", target_is_directory=True)
    witness = "trillionnium/crates/trnm-sqlite-io-boundary/unix_layout_witness.c"
    raw = git_bytes(CHAIN, "HEAD", witness)
    require(sha256(raw).hexdigest() == WITNESS, "changed SQLite witness")
    (root/witness).write_bytes(raw)
    lock = (CHAIN/"trillionnium/Cargo.lock").read_bytes()
    require(sha256(lock).hexdigest() == LOCKS["original"], "unexpected workspace lock")
    if old_lock is not None:
        lock = compatible(lock, old_lock.read_bytes())
    (workspace/"Cargo.lock").write_bytes(lock)
    return root


def build(root):
    sysroot = Path(subprocess.check_output(["rustc", "--print", "sysroot"], text=True).strip())
    rustc = sysroot/"bin"/"rustc"
    target = root/"target"
    env = dict(os.environ, CARGO_TARGET_DIR=str(target), CARGO_PROFILE_DEV_DEBUG="0",
               CARGO_INCREMENTAL="0", RUSTC=str(rustc), LD_LIBRARY_PATH=str(sysroot/"lib"))
    subprocess.run([sysroot/"bin"/"cargo", "build", "--locked", "--manifest-path", "trillionnium/Cargo.toml",
                    "-p", "trnm-pon-node", "-p", "trnm-research-protocol", "--lib", "--jobs", "3"],
                   cwd=root, env=env, check=True)
    [witness] = (target/"debug/build").glob("trnm-sqlite-io-boundary-*/output")
    require("cargo:rustc-cfg=trnm_sqlite_layout_witness" in witness.read_text(), "SQLite layout unqualified")
    deps = target/"debug/deps"
    args = [rustc, "--edition", "2021", "-Dwarnings", "-L", "dependency="+str(deps)]
    for package in ("serde_json", "trnm_data_availability", "trnm_research_protocol"):
        [lib] = deps.glob(f"lib{package}-*.rlib")
        args += ["--extern", package+"="+str(lib)]
    args += ["--extern", "trnm_pon_node="+str(target/"debug/libtrnm_pon_node.rlib")]
    subprocess.run([*args, "-o", root/"probe", "public_consumer_probe.rs"], cwd=HERE, env=env, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_directory", type=Path)
    parser.add_argument("--compatibility-basis", type=Path, help="explicit offline compatibility only")
    options = parser.parse_args()
    build(stage(options.new_directory, options.compatibility_basis))
