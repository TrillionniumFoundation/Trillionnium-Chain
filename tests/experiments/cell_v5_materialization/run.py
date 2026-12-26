"""Run only after matching two exact, previously confirmed development observations."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import tempfile
import time

from publisher import (HERE, ROOT, VECTOR, HISTORY, LAYOUTS, STEPS, check, compact,
                       materials, sha, prediction)

SNAP = "984ab6ad177ad2cdf275f7890b427a0ae957b1a1"
LIBS = ("serde_json", "sha2", "zeroize", "hex", "trnm_protocol", "getrandom",
        "trnm_data_availability", "trnm_crypto_primitives", "trnm_mvcc_fee")


def source_id():
    roots = ["trillionnium/crates", "trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
             "config/pon", "formal/pon-nakamoto-v1/contract_wire.py",
             "formal/pon-nakamoto-v1/model_evolution_oracle.py", str(VECTOR.relative_to(ROOT)),
             "tests/experiments/cell_dht_pinned_retrieval/fixture.py"]
    rows = subprocess.check_output(["git", "ls-tree", "-r", SNAP, *roots], cwd=ROOT,
                                   env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))
    for row in rows.decode().splitlines():
        info, name = row.split("\t")
        mode, kind, expected = info.split()
        f = ROOT/name
        check(kind == "blob" and mode in ("100644", "100755") and not f.is_symlink(), name)
        raw = f.read_bytes()
        check(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() == expected, name)
    check(len(rows.splitlines()) > 1600, "source inventory")
    return dict(files=len(rows.splitlines()), sha256=hashlib.sha256(rows).hexdigest())


def compile_libs(root,work):
    target=work/"target"
    args=["cargo","build","--locked","--offline","--release","-j","1","--lib",
          "-p","trnm-data-availability","-p","trnm-mvcc-fee",
          "--target-dir",str(target),"--message-format=json-render-diagnostics"]
    with (work/"cargo.jsonl").open("xb") as output:
        subprocess.run(args,cwd=root/"trillionnium",stdout=output,check=True)

def libraries(work):
    paths = {}
    for row in (work/"cargo.jsonl").read_text().splitlines():
        item = json.loads(row)
        name = item.get("target", {}).get("name")
        if item["reason"] != "compiler-artifact" or name not in LIBS:
            continue
        if name == "sha2" and not item["package_id"].endswith("sha2@0.10.9"):
            continue
        (path,) = [Path(f) for f in item["filenames"] if f.endswith(".rlib")]
        check(name not in paths and path.is_relative_to(work/"target/release"), "single local build")
        paths[name] = path
    check(set(paths) == set(LIBS), "linked inputs")
    return paths


def build(work, pins, reuse):
    if not reuse:
        compile_libs(ROOT, work)
    libs = libraries(work)
    inputs = {name: sha(p) for name, p in libs.items()}
    (work/"pins.json").write_bytes(compact(pins))
    shutil.copyfile(HERE/"adapter.rs", work/"adapter.rs")
    binary = work/"adapter"
    cmd = ["rustc", "--edition", "2021", "-C", "opt-level=2", "-C", "codegen-units=1",
           "-C", "overflow-checks=yes", "-L", f"dependency={work/'target/release/deps'}"]
    for name in LIBS:
        cmd.extend(["--extern", f"{name}={libs[name]}"])
    subprocess.run(cmd+[str(work/"adapter.rs"), "-o", str(binary)], check=True)
    check(inputs == {name: sha(p) for name, p in libs.items()}, "linked library stability")
    return binary, inputs


def call(binary, path, name, obj):
    completed = subprocess.run([binary, name], input=compact(obj), cwd=path, timeout=24,
                               check=True, stdout=subprocess.PIPE)
    return json.loads(completed.stdout)


def close(p):
    if p.poll() is None:
        p.terminate()
        p.wait(timeout=5)


def source_input(files, slot):
    return dict(manifests=[f["wire"].hex() for f in files], slot=slot, piece=files[slot]["data"].hex())


def provide(binary, folder, files, slot, resources):
    folder.mkdir()
    message = compact(source_input(files, slot))
    p = subprocess.Popen([binary, "source"], cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    resources.callback(close, p)
    with p.stdin:
        check(p.stdin.write(message) == len(message), "source input")
    check(select.select([p.stdout], [], [], 10)[0], "source readiness")
    ready = json.loads(p.stdout.readline())
    check(ready["slot"] == slot and ready["id"] == files[slot]["key"].hex(), "slot")
    return p, dict(ready=ready, input=len(message))


def receive(binary, path, plan, n, warm):
    t = time.monotonic_ns()
    if not warm:
        path.mkdir()
        (path/"receiver").mkdir()
        (path/"owner").mkdir()
    prior = {f["data"] for f in plan[1]["files"]} if warm else set()
    owner, files = plan[n]["owner"], plan[n]["files"]
    check(call(binary, path, "issue", dict(owner=owner)) == dict(issued=n), "development issuer")
    auth = [path/f"owner/{n}.{ext}" for ext in ("cpk", "cpv")]
    credentials = [f.stat().st_size for f in auth]+[sha(f) for f in auth]
    children, sources, ports = [], [], []
    with tempfile.TemporaryDirectory(dir=path) as temp, ExitStack() as stack:
        for slot, f in enumerate(files):
            if f["data"] not in prior:
                p, ready = provide(binary, Path(temp)/str(slot), files, slot, stack)
                children.append(p)
                sources.append(ready)
                ports.append(ready["ready"]["port"])
        check(len(set(ports)) == len({p.pid for p in children}) == len(ports), "distinct providers")
        msg = dict(owner=owner, ports=ports)
        result = call(binary, path, "receive", msg)
        for proc, rec in zip(children, sources, strict=True):
            check(proc.wait(timeout=18) == 0, "source exited")
            rec["ledger"] = json.loads(proc.stdout.read())
    check({p.name for p in path.iterdir()} == {"receiver", "owner"}, "source cleanup")
    reads = []
    checks = [(n, 121)]
    if warm:
        # Historical read, followed by the still-current second observation.
        checks += [(1, 122), (2, 123)]
    for generation, now in checks:
        opened = call(binary, path, "read", dict(owner=plan[generation]["owner"], now=now))
        reads.append(opened)
        if generation == n:
            check(opened["loaded"]["result"] == result["loaded"]["result"], "consistent reopening")
    return dict(n=n, warm=warm, grant=credentials, input=len(compact(msg)), sources=sources,
                receipt=result, reads=reads, elapsed=time.monotonic_ns()-t)


def run(work, output, history, reuse):
    source = source_id()
    vector, layouts, pins = materials(history)
    rust = subprocess.check_output(["rustc", "--version"], text=True).strip()
    check(os.nice(0) == 10 and rust.startswith("rustc 1.95.0 "), "toolchain and niceness")
    binary, hashes = build(work, pins, reuse)
    metadata = dict(source=source, snapshot=SNAP, history=sha(history), vector=sha(VECTOR),
                    scripts={name: sha(HERE/name) for name in ("publisher.py", "run.py", "adapter.rs")},
                    rustc=rust, nice=os.nice(0), jobs=1, linked=hashes, binary=sha(binary),
                    pins=sha(work/"pins.json"), records={})
    output.mkdir(parents=True, exist_ok=False)
    # Neutral is evaluated directly in isolation, with no M09 or CPV4 setup.
    with tempfile.TemporaryDirectory(dir=work/"tmp") as tmp:
        control = call(binary, Path(tmp), "neutral-control", dict(model=vector["neutral"]["model"],
                       family=vector["context"]["family"]))
        check(not any(Path(tmp).iterdir()), "control never enters storage")
    check(control == prediction(vector, "neutral"), "control agreement")
    metadata["neutral"] = control
    for cycle, order in enumerate((LAYOUTS, LAYOUTS[::-1]), 1):
        rows = []
        for layout in order:
            with tempfile.TemporaryDirectory(dir=work/"tmp") as tmp:
                for n, warm in STEPS:
                    path = Path(tmp)/("later-cold" if n == 2 and not warm else "retained")
                    row = receive(binary, path, layouts[layout], n, warm)
                    rows.append(dict(layout=layout, **row))
                    print(cycle, layout, n, warm, row["receipt"]["transport"], flush=True)
        path = output/f"cycle-{cycle}.json"
        path.write_bytes(compact(rows)+b"\n")
        metadata["records"][path.name] = sha(path)
    check(metadata["binary"] == sha(binary), "executable stability")
    (output/"metadata.json").write_bytes(compact(metadata)+b"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--history", type=Path, default=HISTORY)
    parser.add_argument("--reuse-libraries", action="store_true")
    args = parser.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    work = args.work.resolve()
    work.mkdir(parents=True, mode=0o700, exist_ok=True)
    (work/"tmp").mkdir(exist_ok=True)
    os.environ.update(CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true", RUSTUP_TOOLCHAIN="1.95.0",
                      TMPDIR=str(work/"tmp"))
    run(work, args.out.resolve(), args.history, args.reuse_libraries)
