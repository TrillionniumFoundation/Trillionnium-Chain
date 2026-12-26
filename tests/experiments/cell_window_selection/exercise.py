"""Run two bounded interleavings, using one native CAS and decision store per run."""
import argparse
from contextlib import ExitStack
from hashlib import sha512
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from binding import ARMS, HERE, ROOT, V5, WINDOW, STEPS, build, check, compact, h, old, sha


def support():
    prior = (V5/"adapter.rs").read_text()
    def between(begin, end):
        i = prior.index(begin)
        return prior[i:prior.index(end, i)]
    return (between("fn wire(", "struct Release") +
            "impl Release {\n"+between("    fn issue(", "    fn load(")+"}\n" +
            between("fn serve(", "fn receive(")).encode()


def make_binary(work, cache, pins):
    if cache is None:
        old.compile_libs(ROOT, work)
        cache = work
    libs = old.libraries(cache)
    hashes = {name: sha(p) for name, p in libs.items()}
    (work/"support.rs").write_bytes(support())
    (work/"pins.json").write_bytes(compact(pins))
    shutil.copyfile(HERE/"selector.rs", work/"selector.rs")
    binary = work/"selector"
    cmd = ["rustc", "--edition", "2021", "-C", "opt-level=2", "-C", "codegen-units=1",
           "-C", "overflow-checks=yes", "-L", f"dependency={cache/'target/release/deps'}"]
    for name in old.LIBS:
        cmd.extend(["--extern", f"{name}={libs[name]}"])
    subprocess.run(cmd+[str(work/"selector.rs"), "-o", str(binary)], check=True)
    check(hashes == {name: sha(p) for name, p in libs.items()}, "library stability")
    return binary, hashes


def usage(directory):
    return sum(f.stat().st_size for f in directory.rglob("*") if f.is_file())


def invoke(binary, path, op, data):
    response = old.call(binary, path, op, data)
    return dict(response=response, input=len(compact(data)))


def stage(binary, path, index, item, seen):
    files = item["files"]
    request = dict(owner=item["owner"])
    issue = invoke(binary, path, "issue", request)
    check(issue["response"] == dict(issued=1 if not index else 2), "development issuance")
    auth = [path/f"owner/{ARMS[index]}.{ext}" for ext in ("cpk", "cpv")]
    credentials = [p.stat().st_size for p in auth]+[sha(p) for p in auth]
    sources, ports, procs = [], [], []
    with tempfile.TemporaryDirectory(dir=path) as temp, ExitStack() as stack:
        for j, f in enumerate(files):
            if h(f["data"]) in seen:
                continue
            proc, msg = old.provide(binary, Path(temp)/str(j), files, j, stack)
            procs.append(proc)
            sources.append(msg)
            ports.append(msg["ready"]["port"])
        check(len({p.pid for p in procs}) == len(ports) == len(set(ports)), "provider identities")
        receipt = invoke(binary, path, "fetch", dict(**request, ports=ports))
        for p, row in zip(procs, sources, strict=True):
            check(p.wait(timeout=18) == 0, "source exit")
            row["ledger"] = json.loads(p.stdout.read())
    seen.update(h(f["data"]) for f in files)
    return dict(index=index, grant=credentials, sources=sources, fetched=receipt,
                issue_input=issue["input"], cas_files=usage(path/"receiver"))


def decision(parent, target, rev, floor):
    pins = target["pins"]
    a = pins["anchor"]
    # Local owner review refers to the precise observed branch and expected content.
    body = compact(dict(snapshot=floor, revision=rev, release=a["release"], branch=a["observed"],
                        transaction=a["tx"], content=pins["tcv2"], evidence=a["observation"]))
    return dict(parent=parent, chosen=target, floor=floor, now=121+3*(rev-1),
                rollback=rev > 1 and a["n"] == 1, request=h(b"window-choice-v1\0"+body).hex(),
                review=sha512(b"window-review-v1\0"+body).hexdigest())


def cycle(binary, path, items, order):
    (path/"receiver").mkdir(mode=0o700)
    (path/"owner").mkdir(mode=0o700)
    seen = set()
    received = [stage(binary, path, i, obj, seen) for i, obj in enumerate(items)]
    check({p.name for p in path.iterdir()} == {"receiver", "owner"}, "no external stores")
    owners = [x["owner"] for x in items]
    catalog = invoke(binary, path, "catalog", dict(parent=owners[0], candidates=owners))
    floor = catalog["response"]["floor"]
    db = path/"adoption.db"
    catalog["store"] = db.stat().st_size
    actions = []
    for rev, target in enumerate(order, 1):
        msg = decision(owners[0], owners[target], rev, floor)
        applied = invoke(binary, path, "decide", msg)
        floor = applied["response"]["floor"]
        reads = [invoke(binary, path, "read", dict(parent=owners[0], chosen=owners[target],
                        floor=floor, now=msg["now"]+delta)) for delta in (1, 2)]
        check(all(x["response"]["revision"] == rev for x in reads), "persisted selection")
        actions.append(dict(target=target, decision=applied, reads=reads, store=db.stat().st_size,
                            cas_files=usage(path/"receiver"), grant_files=usage(path/"owner")))
    return dict(received=received, catalog=catalog, actions=actions)


def experiment(work, cache, out, window):
    source = old.source_id()
    packages, pins, _ = build(window)
    rust = subprocess.check_output(["rustc", "--version"], text=True).strip()
    check(rust.startswith("rustc 1.95.0 ") and os.nice(0) == 10, "Rust or process scheduling")
    binary, libs = make_binary(work, cache, pins)
    meta = dict(source=source, snapshot=old.SNAP, linked=libs, binary=sha(binary), rustc=rust,
                scripts={p: sha(HERE/p) for p in ("binding.py", "selector.rs", "exercise.py")},
                support=sha(work/"support.rs"), pins=sha(work/"pins.json"), jobs=1, nice=10,
                filesystem=subprocess.check_output(["findmnt", "-T", str(work), "-no", "FSTYPE"],
                                                   text=True).strip(), records={})
    out.mkdir(parents=True, exist_ok=False)
    for i, order in enumerate(STEPS, 1):
        begin = time.monotonic_ns()
        with tempfile.TemporaryDirectory(dir=work/"tmp") as temp:
            data = cycle(binary, Path(temp), packages, order)
        record = out/f"cycle-{i}.json"
        data["elapsed_ns"] = time.monotonic_ns()-begin
        record.write_bytes(compact(data)+b"\n")
        meta["records"][record.name] = sha(record)
        print(i, order, data["elapsed_ns"], flush=True)
    check(meta["binary"] == sha(binary), "same binary")
    (out/"metadata.json").write_bytes(compact(meta)+b"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--window", type=Path, default=WINDOW)
    parser.add_argument("--cached", type=Path, help="reuse completed M06 and M09 library build")
    args = parser.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    work = args.work.resolve()
    work.mkdir(mode=0o700, parents=True, exist_ok=True)
    (work/"tmp").mkdir(mode=0o700, exist_ok=True)
    os.environ.update(CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true", RUSTUP_TOOLCHAIN="1.95.0",
                      TMPDIR=str(work/"tmp"))
    experiment(work, args.cached.resolve() if args.cached else None, args.out.resolve(), args.window)
