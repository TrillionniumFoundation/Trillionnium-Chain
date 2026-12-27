"""Exercise the original qualified owner API on ordinary synthetic data."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from pair_engine import HERE, ORDER, audit_streams, check, compact, fs, space, vp


def run(work):
    space(work)
    check(fs(work) == "tmpfs", "same medium")
    source = HERE / "owner.rs"
    profile = audit_streams(work)
    record = dict(source=vp.digest(source.read_bytes()), runs={})
    for arm in ORDER["smoke"]:
        cargo = work / f"build-{arm}.jsonl"
        items = [json.loads(s) for s in cargo.read_bytes().splitlines()]
        deps = work / ("target-" + arm) / "debug/deps"
        rust = ["rustc", "--edition=2021", "-C", "opt-level=1",
                "-C", "debug-assertions=yes", "-C", "overflow-checks=yes",
                "-L", "dependency=" + str(deps)]
        hashes = {}
        for name in ("rusqlite", "trnm_sqlite_io_boundary", "libsqlite3_sys"):
            choices = [Path(f) for item in items if item["reason"] == "compiler-artifact" and
                       item["target"]["name"] == name and not item["profile"]["test"]
                       for f in item["filenames"] if f.endswith(".rlib")]
            check(len(choices) == 1 and choices[0].parent == deps, "exact Cargo library")
            hashes[name] = vp.digest(choices[0].read_bytes())
            rust.extend(["--extern", name + "=" + str(choices[0])])
        check(hashes["libsqlite3_sys"] == profile["native"][arm]["rlib"], "qualified native library")
        with tempfile.TemporaryDirectory(dir=work) as scratch:
            exe = Path(scratch) / "owner"
            env = dict(os.environ, TMPDIR=scratch, RUSTUP_TOOLCHAIN="1.95.0")
            subprocess.run([*rust, source, "-o", exe], env=env, cwd=scratch, check=True)
            p = subprocess.run([exe], capture_output=True, cwd=scratch, env=env, timeout=30)
            check(p.returncode == 0 and not p.stderr, "complete fresh owner")
            record["runs"][arm] = dict(build=profile["streams"][arm], libraries=hashes,
                binary=vp.digest(exe.read_bytes()), exit=p.returncode, stdout=p.stdout.decode())
    with (HERE / "owner.json").open("xb") as out:
        out.write(compact(record))
    space(work)


def verify(data, inv):
    check(data["source"] == vp.digest((HERE / "owner.rs").read_bytes()), "owner source")
    for arm in ORDER["smoke"]:
        info = data["runs"][arm]
        check(info["exit"] == 0 and info["build"] == inv["streams"][arm] and
              info["libraries"]["libsqlite3_sys"] == inv["native"][arm]["rlib"] and
              all(vp.a.previous.valid(x) for x in [*info["libraries"].values(), info["binary"]]),
              "same qualified build")
        check(json.loads(info["stdout"]) == [[i, 1, (i+1)*11, 2] for i in range(7)],
              "seven commits and rollbacks followed by complete reopen")
    check(data["runs"]["base"]["stdout"] == data["runs"]["opt"]["stdout"], "identical results")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("work", type=Path)
    run(cli.parse_args().work.resolve())
