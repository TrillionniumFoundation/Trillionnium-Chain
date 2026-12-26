"""Balanced local M09 delivery on ordinary storage and tmpfs with one CPU build job."""
import argparse
import hashlib
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SUPPORT = HERE.parent/"cell_shared_store"


def load(directory):
    spec = spec_from_file_location("shared", directory/"run.py")
    shared = module_from_spec(spec)
    spec.loader.exec_module(shared)
    return shared


def build(s, root, tree, target):
    files = s.source_files(root)
    for path, expected in files.items():
        destination = tree/path
        destination.parent.mkdir(exist_ok=True, parents=True)
        if not destination.exists():
            with destination.open("xb") as output:
                output.write((root/path).read_bytes())
        s.check(s.digest(destination) == expected, path)
    extra = tree / s.ref.peers.CRATE / "examples/shared_cell"
    extra.mkdir(parents=True, exist_ok=True)
    (extra/"main.rs").write_text("mod task;\nfn main() { task::route(); }\n")
    (extra/"task.rs").write_bytes((s.PREVIOUS/"probe.rs").read_bytes()+b'\ninclude!("shared.rs");\n')
    shutil.copyfile(s.HERE/"shared.rs", extra/"shared.rs")
    subprocess.run(["cargo", "build", "--release", "--locked", "--offline", "-j", "1",
                    "--target-dir", str(target), "-p", "trnm-data-availability",
                    "--example", "shared_cell"], cwd=tree/"trillionnium", check=True)
    s.check(all(s.digest(tree/p) == value for p, value in files.items()), "source stability")
    return target/"release/examples/shared_cell", hashlib.sha256(s.compact(files)).hexdigest()


def mount(path):
    return subprocess.check_output(["findmnt", "-T", str(path), "-no", "FSTYPE"], text=True).strip()


def plan(cycle):
    pairs = [("direct", False), ("hybrid", False), ("hybrid", True), ("direct", True)]
    # Balanced Latin orders. Each pair appears once at each position.
    return [pairs[(cycle+j) % 4] for j in (0, 1, 3, 2)]


def trial(s, binary, work, mode, warm, files, owner, parent=None, base=None):
    ready = []
    original = s.seed

    def timed_seed(stack, binary, folder, file):
        started = time.monotonic_ns()
        try:
            result = original(stack, binary, folder, file)
        except ValueError as error:
            if str(error) == "seed startup":
                ready.append([int(folder.name.split("-")[-1]), time.monotonic_ns()-started, False])
            raise
        ready.append([int(folder.name.split("-")[-1]), time.monotonic_ns()-started, True])
        return result

    s.seed = timed_seed
    try:
        record = s.collect(binary, work, mode, files, owner, parent, base if warm else None)
        s.check(record["report"]["cpv4"] is not None, "withheld candidate")
        return dict(ready=ready, record=record)
    except ValueError as error:
        if str(error) != "seed startup":
            raise
        return dict(ready=ready, timeout="seed startup", mode=mode, warm=warm)
    finally:
        s.seed = original


def cycle(s, binary, where, k, old, new):
    previous = where/"base"
    origin = trial(s, binary, previous, "direct", False, *old)
    tests = []
    base = None
    if "record" in origin:
        state = s.ref.call(binary, previous, "checkpoint", b"{}")
        s.check(state == origin["record"]["reopen"]["state"], "fresh checkpoint")
        base = previous/"receiver/cas.sqlite"
        wal = base.parent/"cas.sqlite-wal"
        s.check(not wal.exists() or wal.stat().st_size == 0, "WAL closed")
        pin = s.digest(base)
    for i, (mode, warm) in enumerate(plan(k)):
        if warm and base is None:
            tests.append(dict(skipped="no primer", mode=mode, warm=True))
            continue
        tests.append(trial(s, binary, where/f"case-{i}", mode, warm, *new, old[1], base))
        if base:
            s.check(s.digest(base) == pin, "warm image unmodified")
    return dict(primer=origin, tests=tests)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True, help="private build and persistent CAS parent")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--support", type=Path, default=SUPPORT)
    parser.add_argument("--ram", type=Path, default=Path("/dev/shm"))
    args = parser.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    os.environ.update(CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true", RUSTUP_TOOLCHAIN="1.95.0")
    s = load(args.support.resolve())
    work = args.work.resolve()
    work.mkdir(mode=0o700, parents=True, exist_ok=True)
    (work/"tmp").mkdir(mode=0o700, exist_ok=True)
    os.environ["TMPDIR"] = str(work/"tmp")
    args.out.mkdir(parents=True, exist_ok=False)
    tool = subprocess.check_output(["rustc", "--version"], text=True).strip()
    s.check(tool.startswith("rustc 1.95.0 ") and os.nice(0) == 10, "Rust and process niceness")
    parents = {"disk": work, "ram": args.ram.resolve()}
    kinds = {k: mount(p) for k, p in parents.items()}
    s.check(kinds["disk"] in ("ext4", "xfs", "btrfs") and kinds["ram"] == "tmpfs", "mount types")
    binary, sources = build(s, ROOT, work/"build", work/"target")
    metadata = dict(snapshot=s.SNAP, inputs=sources, binary=s.digest(binary), rustc=tool,
                    script=s.digest(HERE/"run.py"), filesystems=kinds, nice=os.nice(0), jobs=1,
                    shared={p: s.digest(s.HERE/p) for p in ("run.py", "shared.rs", "verify.py")},
                    fixture={p: s.digest(s.PREVIOUS/p) for p in
                             ("run.py", "materials.py", "probe.rs", "verify.py")},
                    previous={p: s.digest(s.ref.BASE/p) for p in ("fixture.py", "run.py")},
                    records={}, order=[])
    old = s.ref.release(2)
    new = s.ref.release(3, bytes.fromhex(old[1]["root"]))
    for k in range(4):
        for kind in (("disk", "ram") if k % 2 == 0 else ("ram", "disk")):
            name = f"{kind}-{k+1}.json"
            metadata["order"].append(name)
            with tempfile.TemporaryDirectory(prefix="m09-local-", dir=parents[kind]) as tmp:
                s.check(mount(tmp) == kinds[kind], "private data filesystem")
                row = cycle(s, binary, Path(tmp), k, old, new)
            metadata["records"][name] = s.save(args.out/name, row)
            print(name, [("ok" if "record" in r else "timeout" if "timeout" in r else "skipped")
                         for r in [row["primer"]]+row["tests"]], flush=True)
    s.check(s.digest(binary) == metadata["binary"], "unchanged binary")
    s.save(args.out/"metadata.json", metadata)


if __name__ == "__main__":
    main()
