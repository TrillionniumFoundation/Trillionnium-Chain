"""Pinned warm updates via intact, sparse and split TCQ3 providers plus unchanged direct BEP52."""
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
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MODES = ("direct", "intact", "sparse", "split")


def support(path):
    spec = spec_from_file_location("shared", path/"run.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(s, root, work, cached):
    files = s.source_files(root)
    source = hashlib.sha256(s.compact(files)).hexdigest()
    if cached is None:
        tree = work/"build"
        for path, expected in files.items():
            out = tree/path
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root/path, out)
            s.check(s.digest(out) == expected, path)
        scope = tree/s.peers.CRATE/"examples/piece_sources"
    else:
        scope = work/"probe"
    scope.mkdir(parents=True, exist_ok=True)
    (scope/"main.rs").write_text("mod task;\nfn main() { task::piece_route(); }\n")
    (scope/"task.rs").write_bytes((s.PREVIOUS/"probe.rs").read_bytes()
                                 + b'\ninclude!("shared.rs");\ninclude!("piece.rs");\n')
    shutil.copyfile(s.HERE/"shared.rs", scope/"shared.rs")
    shutil.copyfile(HERE/"piece.rs", scope/"piece.rs")
    if cached is None:
        subprocess.run(["cargo", "build", "--release", "--locked", "--offline", "-j", "1",
                        "--target-dir", str(work/"target"), "-p", "trnm-data-availability",
                        "--example", "piece_sources"], cwd=tree/"trillionnium", check=True)
        return work/"target/release/examples/piece_sources", source, None
    for path, expected in files.items():
        s.check(s.digest(cached/"build"/path) == expected, path)
    deps = cached/"target/release/deps"
    paths = {}
    for name in ("serde_json", "hex", "zeroize", "trnm_crypto_primitives", "trnm_protocol",
                 "rustix", "trnm_data_availability"):
        (paths[name],) = deps.glob(f"lib{name}-*.rlib")
    for name, version in (("sha2", "0.10.9"), ("getrandom", "0.2.17")):
        (paths[name],) = [p for p in deps.glob(f"lib{name}-*.rlib")
                          if f"{name}-{version}/" in (deps/(p.stem[3:]+".d")).read_text()]
    hashes = {name: s.digest(p) for name, p in paths.items()}
    args = ["rustc", "--edition", "2021", "-C", "opt-level=3", "-C", "codegen-units=1",
            "-L", f"dependency={deps}"]
    for name, path in paths.items():
        args.extend(["--extern", f"{name}={path}"])
    binary = work/"piece_sources"
    subprocess.run(args+[str(scope/"main.rs"), "-o", str(binary)], check=True)
    s.check(hashes == {name: s.digest(p) for name, p in paths.items()}, "library stability")
    return binary, source, hashes


def assignments(mode):
    for role in (1, 2):
        if mode == "split":
            yield role, range(8, 24, 2)
            yield role, range(9, 24, 2)
        else:
            yield role, range(33) if mode == "intact" else range(8, 24)
    yield 4, (0,)


def start_seed(s, binary, stack, folder, files, role, indices):
    directory = folder/"source"
    directory.mkdir(parents=True)
    packet = s.compact(dict(role=role, manifests=[files[i]["wire"].hex() for i in (1, 2, 4)],
                            pieces=[[i, files[role]["data"][16384*i:16384*(i+1)].hex()]
                                    for i in indices]))
    p = subprocess.Popen([binary, "piece-source"], cwd=directory, stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE)
    stack.callback(s.peers.stop, p)
    with p.stdin:
        s.check(p.stdin.write(packet) == len(packet), "seed input")
    s.check(select.select([p.stdout], [], [], 10)[0], "seed startup")
    ready = json.loads(p.stdout.readline())
    s.check(ready["role"] == role and ready["id"] == files[role]["key"].hex()
            and ready["mask"] == sum(1 << i for i in indices), "seed coverage")
    return p, dict(input=len(packet), ready=ready)


def receive(s, binary, work, mode, files, owner, parent, base):
    began = time.monotonic_ns()
    work.mkdir(mode=0o700)
    (work/"receiver").mkdir()
    (work/"owner").mkdir()
    shutil.copyfile(base, work/"receiver/cas.sqlite")
    s.check(s.digest(base) == s.digest(work/"receiver/cas.sqlite"), "warm checkpoint")
    owner_input = s.compact(dict(owner=owner))
    s.check(s.ref.call(binary, work, "issue", owner_input) == dict(issued=3), "local development issuer")
    auth = [work/"owner/3.cpk", work/"owner/3.cpv"]
    credentials = [p.stat().st_size for p in auth]+[s.digest(p) for p in auth]
    records, children, ports = [], [], []
    before = s.ref.cpu_us()
    with ExitStack() as stack:
        for j, (role, indices) in enumerate(assignments(mode)):
            proc, event = start_seed(s, binary, stack, work/f"seed-{j}", files, role, indices)
            children.append(proc)
            records.append(event)
            ports.append(event["ready"]["port"])
        s.check(len(set(ports)) == len({p.pid for p in children}) == len(ports), "distinct processes")
        raw = bytes.fromhex(parent["content"])
        message = s.compact(dict(owner=owner, mode=mode, providers=ports,
                                 ports=[0]*5, operations=[secrets.token_hex(32) for _ in range(5)],
                                 parent=raw[8:8+int.from_bytes(raw[4:8], "big")].hex(),
                                 parent_pin=parent["tcv1"]))
        report = s.ref.call(binary, work, "piece-receiver", message)
        for event, proc in zip(records, children, strict=True):
            s.check(proc.wait(timeout=35) == 0, "provider exit")
            event["ledger"] = json.loads(proc.stdout.read())
    used = s.ref.cpu_us()-before
    for j in range(len(records)):
        shutil.rmtree(work/f"seed-{j}")
    s.check(set(p.name for p in work.iterdir()) == {"owner", "receiver"}, "providers removed")
    reopened = None
    if report.get("cpv4"):
        reopened = s.ref.call(binary, work, "reopen", owner_input)
        s.check(reopened["typed"] == report["typed"], "same typed result after reopening")
    return dict(mode=mode, owner_files=credentials, receiver_input=len(message), sources=records,
                report=report, reopen=reopened, child_cpu_us=used, elapsed_ns=time.monotonic_ns()-began)


def cycle(s, binary, work, i, old, new, journal):
    previous = work/"old"
    origin = s.collect(binary, previous, "direct", *old)
    state = s.ref.call(binary, previous, "checkpoint", b"{}")
    s.check(state == origin["reopen"]["state"], "primer checkpoint")
    base = previous/"receiver/cas.sqlite"
    wal = base.parent/"cas.sqlite-wal"
    s.check(not wal.exists() or wal.stat().st_size == 0, "closed checkpoint")
    pin = s.digest(base)
    tests = []
    for j in (0, 1, 3, 2):
        name = MODES[(i+j) % 4]
        dest = work/name
        fn = s.collect if name == "direct" else lambda *args: receive(s, *args)
        row = fn(binary, dest, name, *new, old[1], base)
        with journal.open("ab") as out:
            out.write(s.compact(dict(cycle=i, event=row))+b"\n")
        s.check(row["report"]["cpv4"] is not None and s.digest(base) == pin, "admission and source")
        tests.append(row)
        print(i+1, name, row["report"].get("transport", {}).get("rx"), flush=True)
    return dict(primer=origin, tests=tests)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--support", type=Path, default=HERE.parent/"cell_shared_store")
    parser.add_argument("--cached", type=Path, help="cell_store_disk work tree and locked artifacts")
    args = parser.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    os.environ.update(CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true", RUSTUP_TOOLCHAIN="1.95.0")
    work = args.work.resolve()
    work.mkdir(mode=0o700, exist_ok=True, parents=True)
    (work/"tmp").mkdir(mode=0o700, exist_ok=True)
    os.environ["TMPDIR"] = str(work/"tmp")
    args.out.mkdir(parents=True, exist_ok=False)
    s = support(args.support.resolve())
    tool = subprocess.check_output(["rustc", "--version"], text=True).strip()
    s.check(tool.startswith("rustc 1.95.0 ") and os.nice(0) == 10, "Rust and niceness")
    fs = subprocess.check_output(["findmnt", "-T", str(work), "-no", "FSTYPE"], text=True).strip()
    binary, sources, libraries = build(s, ROOT, work, args.cached.resolve() if args.cached else None)
    metadata = dict(snapshot=s.SNAP, inputs=sources, cached=libraries, binary=s.digest(binary),
                    filesystem=fs, nice=os.nice(0), jobs=1, rustc=tool, records={},
                    scripts={p: s.digest(HERE/p) for p in ("piece.rs", "run.py")},
                    shared={p: s.digest(s.HERE/p) for p in ("run.py", "shared.rs", "verify.py")},
                    fixture={p: s.digest(s.PREVIOUS/p) for p in
                             ("run.py", "materials.py", "probe.rs", "verify.py")},
                    previous={p: s.digest(s.ref.BASE/p) for p in ("fixture.py", "run.py")})
    old = s.ref.release(2)
    new = s.ref.release(3, bytes.fromhex(old[1]["root"]))
    journal = work/"observations.jsonl"
    journal.touch(exist_ok=False)
    for i in range(4):
        with tempfile.TemporaryDirectory(dir=work/"tmp", prefix="trial-") as directory:
            rows = cycle(s, binary, Path(directory), i, old, new, journal)
        path = args.out/f"cycle-{i+1}.json"
        metadata["records"][path.name] = s.save(path, rows)
    s.check(metadata["binary"] == s.digest(binary), "unchanged executable")
    metadata["journal"] = s.digest(journal)
    s.save(args.out/"metadata.json", metadata)


if __name__ == "__main__":
    main()
