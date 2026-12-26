"""Reproduce shared, isolated and hybrid Cell writes with an explicit serial recovery phase."""
import argparse
from contextlib import ExitStack
import hashlib
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import secrets
import select
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SNAP = "984ab6ad177ad2cdf275f7890b427a0ae957b1a1"
PREVIOUS = HERE.parent / "cell_multisource_delivery"
sys.path.insert(0, str(PREVIOUS))
spec = spec_from_file_location("delivery", PREVIOUS / "run.py")
ref = module_from_spec(spec)
spec.loader.exec_module(ref)
peers, digest, compact, check = ref.peers, ref.digest, ref.compact, ref.check


def source_files(root):
    paths = ("trillionnium/crates", "trillionnium/Cargo.lock", "trillionnium/Cargo.toml",
             "config/pon/work-profile-v1.json")
    rows = subprocess.check_output(["git", "ls-tree", "-r", SNAP, *paths], cwd=root,
                                   env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))
    files = {}
    for row in rows.decode().splitlines():
        info, path = row.split("\t")
        mode, kind, expected = info.split()
        check(mode in ("100644", "100755") and kind == "blob", "tracked file")
        source = root / path
        check(source.is_file() and not source.is_symlink(), f"required source {path}")
        data = source.read_bytes()
        check(hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest() == expected, path)
        files[path] = hashlib.sha256(data).hexdigest()
    check(len(files) > 1600, "source inventory")
    return files


def build(tree, target):
    files = source_files(ROOT)
    for path, expected in files.items():
        destination = tree/path
        destination.parent.mkdir(exist_ok=True, parents=True)
        with destination.open("xb") as output:
            output.write((ROOT/path).read_bytes())
        check(digest(destination) == expected, path)
    extra = tree / ref.peers.CRATE / "examples/shared_cell"
    extra.mkdir(parents=True)
    (extra/"main.rs").write_text("mod task;\nfn main() { task::route(); }\n")
    (extra/"task.rs").write_bytes((PREVIOUS/"probe.rs").read_bytes()+b'\ninclude!("shared.rs");\n')
    shutil.copyfile(HERE/"shared.rs", extra/"shared.rs")
    subprocess.run(["cargo", "build", "--release", "--locked", "--offline", "-j", "2",
                    "--target-dir", str(target), "-p", "trnm-data-availability",
                    "--example", "shared_cell"], cwd=tree/"trillionnium", check=True)
    check(all(digest(tree/p) == value for p, value in files.items()), "source stability")
    return target/"release/examples/shared_cell", hashlib.sha256(compact(files)).hexdigest()


def seed(stack, binary, directory, file):
    directory.mkdir()
    proc = subprocess.Popen([binary, "supply"], cwd=directory, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE)
    stack.callback(proc.stdin.close)
    stack.callback(peers.stop, proc)
    data = compact(dict(manifest=file["wire"].hex(), payload=file["data"].hex()))+b"\n"
    check(proc.stdin.write(data) == len(data), "seed input")
    proc.stdin.flush()
    check(select.select([proc.stdout], [], [], 10)[0], "seed startup")
    ready = json.loads(proc.stdout.readline())
    check(ready["id"] == file["key"].hex() and ready["magnet"] == file["magnet"], "seed")
    return proc, ready, len(data)


def collect(binary, work, mode, files, owner, parent=None, base=None, prior=None):
    began = time.monotonic_ns()
    n = owner["generation"]
    probe = compact(dict(owner=owner))
    if prior is None:
        work.mkdir(mode=0o700)
        (work/"receiver").mkdir(mode=0o700)
        if base is not None:
            shutil.copyfile(base, work/"receiver/cas.sqlite")
            check(digest(base) == digest(work/"receiver/cas.sqlite"), "warm input image")
        provided = [1, 2, 4] if base is not None else list(range(5))
    else:
        check(mode == "direct" and n == 3, "serial recovery")
        check(ref.call(binary, work, "inventory", probe) == prior, "retained state on second opening")
        provided = [i for i, (_, mask) in enumerate(prior["present"])
                    if mask != (1 << ((len(files[i]["data"])+16383)//16384))-1]
    (work/"owner").mkdir(mode=0o700)
    check(ref.call(binary, work, "issue", probe) == dict(issued=n), "new local development issuer")
    roster = work / f"owner/{n}.cpk"
    auth = work / f"owner/{n}.cpv"
    pins = [roster.stat().st_size, auth.stat().st_size, digest(roster), digest(auth)]
    ports, records, workers, exits, seed_input = [0]*5, [], [], [], []
    cpu_before = ref.cpu_us()
    with ExitStack() as stack:
        for i in provided:
            proc, ready, length = seed(stack, binary, work / f"seed-{i}", files[i])
            check(ready["port"] not in ports, "distinct endpoints")
            ports[i] = ready["port"]
            records.append([i, ready])
            workers.append(proc)
            seed_input.append(length)
        check(len({j.pid for j in workers}) == len(workers), "separate processes")
        request = dict(owner=owner, mode=mode, ports=ports,
                       operations=[secrets.token_hex(32) for _ in range(5)])
        if parent:
            raw = bytes.fromhex(parent["content"])
            request.update(parent=raw[8:8+int.from_bytes(raw[4:8], "big")].hex(),
                           parent_pin=parent["tcv1"])
        message = compact(request)
        report = ref.call(binary, work, "candidate", message)
        cpu_after_receiver = ref.cpu_us()
        for record, proc in zip(records, workers, strict=True):
            if not report["sessions"][record[0]]["tcp"][0]:
                proc.stdin.write(b"finished\n")
                proc.stdin.flush()
            check(proc.wait(timeout=10) == 0, "normal seed exit")
            done = json.loads(proc.stdout.read())
            record.append(done["ledger"])
            exits.append(done["status"])
    cpu_done = ref.cpu_us()
    for i in provided:
        shutil.rmtree(work / f"seed-{i}")
    for directory in work.glob("member-*"):
        shutil.rmtree(directory)
    check(set(p.name for p in work.iterdir()) == {"receiver", "owner"}, "source cleanup")
    complete = report["cpv4"] is not None
    reopened = ref.call(binary, work, "reopen" if complete else "inventory", probe)
    check(reopened["typed"] == report["typed"] and reopened["state"] == report["state"][1],
          "same observation after shutdown")
    if prior is not None:
        check(report["state"][0] == prior["state"], "prior CAS retained in place")
    shutil.rmtree(work/"owner")
    return dict(mode=mode, warm=base is not None, seeds=records, report=report, reopen=reopened,
                receiver_input=len(message), owner_files=pins, exits=exits, seed_input=seed_input,
                child_cpu_us=[cpu_after_receiver-cpu_before, cpu_done-cpu_after_receiver],
                elapsed_ns=time.monotonic_ns()-began)


def order(i):
    names = ("direct", "parallel", "shared", "hybrid")
    methods = [names[(k+i) % 4] for k in (0, 1, 3, 2)]
    sequence = [(mode, bool((i+j+k) % 2)) for j, mode in enumerate(methods) for k in range(2)]
    return sequence if i < 4 else sequence[::-1]


def save(path, data):
    with path.open("xb") as out:
        out.write(compact(data)+b"\n")
    return digest(path)


def cycle(binary, where, old, new, i, journal):
    previous = where / "old"
    origin = collect(binary, previous, "direct", *old)
    state = ref.call(binary, previous, "checkpoint", b"{}")
    check(state == origin["reopen"]["state"], "checkpoint inventory")
    base = previous / "receiver/cas.sqlite"
    wal = base.parent / "cas.sqlite-wal"
    check(not wal.exists() or wal.stat().st_size == 0, "clean origin checkpoint")
    baseline = digest(base)
    tests = []
    for index, (method, warm) in enumerate(order(i)):
        directory = where / "sample"
        args = [*new, old[1], base if warm else None]
        result = collect(binary, directory, method, *args)
        with journal.open("ab") as log:
            log.write(compact(dict(cycle=i, order=index, first=result))+b"\n")
        first_pass = result["report"]["cpv4"] is not None
        print(i+1, method, "warm" if warm else "cold", "complete" if first_pass else "withheld",
              flush=True)
        if not first_pass:
            check(method == "shared", "unexpected isolated failure")
            result["repair"] = collect(binary, directory, "direct", *args, prior=result["reopen"])
            check(result["repair"]["report"]["cpv4"] is not None, "one serial repair")
            print(i+1, "repair", "complete", flush=True)
        tests.append(result)
        shutil.rmtree(directory)
        check(digest(base) == baseline, "source image unchanged")
    return dict(origin=origin, tests=tests)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--target-dir", type=Path, help="dedicated Cargo artifact cache")
    parser.add_argument("--journal", type=Path, help="retain first attempts here before recovery")
    parser.add_argument("--cas-parent", type=Path, required=True,
                        help="existing parent for temporary private file stores, e.g. /dev/shm")
    args = parser.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="cell-share-") as tmp:
        tree = Path(tmp)
        journal = args.journal or tree/"observe.jsonl"
        journal.touch(exist_ok=False)
        target = args.target_dir.resolve() if args.target_dir else tree/"target"
        binary, files = build(tree, target)
        meta = dict(snapshot=SNAP, sources=files, shm=args.cas_parent.resolve() == Path("/dev/shm"), lock=digest(ROOT/peers.LOCK),
                    probe={f: digest(PREVIOUS/f) for f in ("run.py", "materials.py", "probe.rs",
                                                            "verify.py")},
                    previous={f: digest(ref.BASE/f) for f in ("run.py", "fixture.py")},
                    native={f: digest(ROOT/peers.CRATE/"src/cell"/f) for f in ref.SOURCES},
                    rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                    shared={f: digest(HERE/f) for f in ("run.py", "shared.rs")},
                    receiver=digest(binary), records={})
        old = ref.release(2)
        new = ref.release(3, bytes.fromhex(old[1]["root"]))
        for i in range(8):
            with tempfile.TemporaryDirectory(dir=args.cas_parent, prefix="m09-cas-") as where:
                block = cycle(binary, Path(where), old, new, i, journal)
            path = args.out / f"cycle-{i+1}.json"
            meta["records"][path.name] = save(path, block)
        check(digest(binary) == meta["receiver"], "binary changed")
        meta["first_pass_journal"] = digest(journal)
        with (args.out/"metadata.json").open("x", encoding="ascii") as file:
            print(json.dumps(meta, indent=2, sort_keys=True), file=file)


if __name__ == "__main__":
    main()
