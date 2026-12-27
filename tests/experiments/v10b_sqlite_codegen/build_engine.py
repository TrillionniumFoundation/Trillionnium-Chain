"""Build an isolated Node with one native package profile."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v10b_live_leases"))
import setup_lease as ps

PATCHED = "d70c08a0ef6395872a52cf2f13dad01932642afdde889df689e42ad07ffe72f2"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def space(work):
    work = work.parent
    check(work.parent == Path("/dev/shm"), "private tmpfs")
    check(shutil.disk_usage(work.parent).free > 4 * 2**30, "tmpfs space")
    if work.exists():
        check(work.stat().st_mode & 0o077 == 0, "exclusive directory")
        size = int(subprocess.check_output(["du", "-sk", str(work)]).split()[0])
        check(size < 3 * 2**20, "temporary limit")
        print("allocated KiB", size, flush=True)


def build(source, work, arm):
    check(not (source / ".git/commondir").exists(), "self-contained source checkout")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=source, check=True)
    check(ps.pins(source, False)[ps.PATH] == PATCHED, "pinned inputs")
    space(work)
    root = work / "chain"
    env = dict(os.environ)
    env.update(TMPDIR=str(work), RUSTUP_TOOLCHAIN="1.95.0", CARGO_NET_OFFLINE="true",
               CARGO_BUILD_JOBS="1", CARGO_INCREMENTAL="0", CARGO_PROFILE_TEST_DEBUG="0",
               CARGO_PROFILE_DEV_DEBUG="0", CARGO_TARGET_DIR=str(work / ("target-" + arm)),
               RAYON_NUM_THREADS="2", MALLOC_CONF="narenas:1,dirty_decay_ms:0,muzzy_decay_ms:0")
    if arm == "base":
        check(not work.exists(), "fresh workspace")
        check(int(subprocess.check_output(["du", "-sk", str(source)]).split()[0]) < 512 * 1024,
              "checkout size")
        work.mkdir(mode=0o700)
        shutil.copytree(source, root, symlinks=True)
        top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=root, env=env)
        check(Path(top.decode().strip()) == root, "isolated checkout")
        subprocess.run([sys.executable, "-B", ps.__file__, str(root), "--apply-to-copy"],
                       check=True, env=env)
    else:
        check((work / "build-base.jsonl").is_file(), "base first")
    check(ps.pins(root, True)[ps.PATH] == PATCHED, "pinned instrumentation")
    check(not Path(env["CARGO_TARGET_DIR"]).exists(), "fresh target")
    cmd = ["cargo", "build", "--profile", "test", "--lib", "-p", "trnm-pon-node",
           "--locked", "--offline", "--message-format=json"]
    if arm == "opt":
        cmd.extend(["--config", "profile.test.package.libsqlite3-sys.opt-level=2"])
    with (work / ("build-" + arm + ".jsonl")).open("x") as out, \
            (work / ("build-" + arm + ".log")).open("x") as log:
        subprocess.run(["/usr/bin/time", "-v", *cmd], cwd=root / "trillionnium",
                       stdin=subprocess.DEVNULL, stdout=out, stderr=log, env=env, check=True)
    check(len(list((Path(env["CARGO_TARGET_DIR"]) / "debug/build").glob(
              "*/out/libtrnm_sqlite_layout_witness.a"))) == 1, "required layout witness")
    space(work)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("arm", choices=("base", "opt"))
    args = p.parse_args()
    build(args.source.resolve(), args.work.resolve(), args.arm)
