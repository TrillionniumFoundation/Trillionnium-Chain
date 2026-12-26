"""Clocked local publisher, cache, selection and content-use experiment."""
import argparse
from contextlib import ExitStack
from importlib.util import spec_from_file_location, module_from_spec
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/"cell_window_selection"
sys.path.insert(0, str(BASE))
from binding import ROOT, WINDOW, V5, build, check, compact, h, old, sha
from exercise import decision, usage

spec = spec_from_file_location("selection_check", BASE/"verify.py")
reference = module_from_spec(spec)
spec.loader.exec_module(reference)
SOURCE = {"binding.py": "521b460ad71d939a6247ba0178d18dea461a444125ee85fc27015cfccee267b9",
          "exercise.py": "5985a32dffe4a2e37d07064657ae06e5a63a6bb517d66f861d5554e955ebdd9c",
          "selector.rs": "c9b5f443e5b58a36283f4b2526a15fe5ebee624bc47d848284c1c6801ed8860a",
          "verify.py": "4d2ce012800311f7e41ca9cb7f2f4ab42e0fe05bd0f11595941948bab691ab51"}
ORDER = [(1, "early"), (1, "late"), (2, "late"), (2, "early"), (3, "early"), (3, "late")]
HOLDS = (121, 124, 125, 130, 136, 140)


def code():
    check({name: sha(BASE/name) for name in SOURCE} == SOURCE, "window helpers")
    rust = (BASE/"selector.rs").read_text()
    adapter = (V5/"adapter.rs").read_text()
    support = adapter[adapter.index("fn wire("):adapter.index("struct Release")]
    support += adapter[adapter.index("fn serve("):adapter.index("fn receive(")]
    # The new example retains the prior catalog, fetch, policy and integer reader.
    # Only the catalog entry point is dispatched through operate().
    return {"support.rs": support.encode(), "windows.rs": rust[rust.index("use serde_json"):rust.index("fn main()")].encode()}


def assemble(work, cached, pins):
    if cached is None:
        old.compile_libs(ROOT, work)
        cached = work
    libs = old.libraries(cached)
    digests = {k: sha(v) for k, v in libs.items()}
    helpers = code()
    helpers["pins.json"] = compact(pins)
    for name, data in helpers.items():
        (work/name).write_bytes(data)
    binary = work/"authority"
    shutil.copyfile(HERE/"authority.rs", work/"authority.rs")
    cmd = ["rustc", "--edition", "2021", "-C", "opt-level=2", "-C", "codegen-units=1",
           "-C", "overflow-checks=yes", "-L", f"dependency={cached/'target/release/deps'}"]
    for name in old.LIBS:
        cmd.extend(["--extern", f"{name}={libs[name]}"])
    subprocess.run(cmd+[str(work/"authority.rs"), "-o", str(binary)], check=True)
    check(digests == {k: sha(v) for k, v in libs.items()}, "linked inputs unchanged")
    return binary, digests, {k: h(v).hex() for k, v in helpers.items()}


def start(binary, path, name, resources):
    child = subprocess.Popen([binary, name], cwd=path, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    resources.callback(old.close, child)
    return child


def exchange(proc, message):
    data = compact(message)+b"\n"
    check(proc.stdin.write(data) == len(data), "message")
    proc.stdin.flush()
    check(select.select([proc.stdout], [], [], 12)[0], "timely local response")
    return json.loads(proc.stdout.readline())


def finish(proc):
    proc.stdin.close()
    check(proc.wait(timeout=8) == 0 and proc.stdout.read() == b"", "normal exit")


def stage(binary, path, pkg, slots):
    files = pkg["files"]
    sources, ports, procs = [], [], []
    with tempfile.TemporaryDirectory(dir=path) as temp, ExitStack() as stack:
        for j in slots:
            proc, msg = old.provide(binary, Path(temp)/str(j), files, j, stack)
            procs.append(proc)
            sources.append(msg)
            ports.append(msg["ready"]["port"])
        check(len({p.pid for p in procs}) == len(ports) == len(set(ports)), "independent providers")
        msg = dict(owner=pkg["owner"], ports=ports)
        receipt = old.call(binary, path, "fetch", msg)
        for p, row in zip(procs, sources, strict=True):
            check(p.wait(timeout=18) == 0, "source exit")
            row["ledger"] = json.loads(p.stdout.read())
    return dict(sources=sources, receipt=receipt, input=len(compact(msg)))


def schedule(mode):
    early = mode == "early"
    return {120: [(0, 129, False), (1, 126, False)],
            125 if early else 128: [(1, 140, False)],
            128 if early else 133: [(0, 137, False)],
            131: [(1, 140, True)], 138: [(0, 150, False)]}


def cycle(binary, path, packages, arm, mode, resources):
    started = time.monotonic_ns()
    owners = [packages[i]["owner"] for i in (0, arm)]
    (path/"receiver").mkdir(mode=0o700)
    (path/"owner").mkdir(mode=0o700)
    fetched = [stage(binary, path, packages[0], range(5)), stage(binary, path, packages[arm], [0])]
    check({f.name for f in path.iterdir()} == {"receiver", "owner"}, "no provider stores")
    cache = path/"receiver/cas.sqlite"
    original = sha(cache)
    issuers = [start(binary, path, "issuer", resources) for _ in owners]
    roster = [exchange(p, dict(owner=owner)) for p, owner in zip(issuers, owners, strict=True)]
    grants, actions, reads, held, outcomes, inputs = [[], []], [], [], [], {}, {}
    def request(slot, now, data):
        seq, _, _, _, _, digest = grants[slot][-1]
        return dict(data, sequence=seq, roster=roster[slot][1], statement=digest, now=now)

    def record(op, doc, newline=0):
        counts = inputs.setdefault(op, [0, 0])
        counts[0] += 1
        counts[1] += len(compact(doc))+newline

    floor, chosen, rev, observer = None, None, 0, None
    for now in range(120, 143):
        for i, end, withdraw in schedule(mode).get(now, []):
            doc = dict(now=now, until=end, withdrawn=withdraw)
            record("issue", doc, 1)
            result = exchange(issuers[i], doc)
            check(result[:4] == [1+len(grants[i]), now, end, withdraw], "publisher response")
            grants[i].append(result)
        if now == 120:
            doc = dict(parent=owners[0], candidates=owners)
            record("catalog", doc)
            catalog = old.call(binary, path, "catalog", doc)
            floor = catalog["floor"]
        if now == 131:
            # Always observe the signed withdrawal before asking to roll back.
            doc = request(1, now, dict(parent=owners[0], chosen=owners[1], floor=floor))
            record("withdrawal", doc)
            withdrawal = old.call(binary, path, "read", doc)
            check(withdrawal["status"] == "withdrawn", "current signed withdrawal")
        if now in (120, 122) or (now >= 131 and chosen == 1):
            slot = int(now == 122)
            local = decision(owners[0], owners[slot], rev+1, floor)
            doc = request(slot, now, local)
            record("decide", doc)
            result = old.call(binary, path, "decide", doc)
            actions.append([now, slot, result])
            if result["status"] == "current":
                chosen, rev = slot, rev+1
                floor = result["value"][0]
        if observer:
            child, slot, first = observer
            msg = dict(now=now, sequence=len(grants[slot]))
            record("held-end", msg, 1)
            later = exchange(child, msg)
            finish(child)
            held.append([slot, first, later])
            observer = None
        doc = request(chosen, now, dict(parent=owners[0], chosen=owners[chosen], floor=floor))
        record("read", doc)
        answer = old.call(binary, path, "read", doc)
        panel = answer.pop("value")
        panel_id = None
        if panel is not None:
            panel_id = h(compact(panel)).hex()
            check(outcomes.setdefault(panel_id, panel) == panel, "matching predictions")
        reads.append([now, chosen, doc["sequence"], answer["revision"], answer["status"],
                      answer["usage"], answer["cache"], panel_id])
        if now in HOLDS:
            process = start(binary, path, "held", resources)
            record("held-start", doc, 1)
            first = exchange(process, doc)
            check(first.get("ready") == now, "held observation")
            observer = process, chosen, first
        check(sha(cache) == original, "main CAS stable")
    for proc in issuers:
        finish(proc)
    check(observer is None and chosen == 0 and rev == 3, "terminal selection")
    return dict(arm=arm, mode=mode, fetched=fetched, roster=roster, grants=grants, catalog=catalog,
                actions=actions, reads=reads, held=held, withdrawal=withdrawal, panels=outcomes,
                inputs=inputs, cas_hash=original, cas_files=usage(path/"receiver"),
                documents=usage(path/"owner"), store=(path/"adoption.db").stat().st_size,
                elapsed_ns=time.monotonic_ns()-started)


def experiment(work, cache, out, window):
    packages, pins, _ = build(window)
    source = old.source_id()
    rust = subprocess.check_output(["rustc", "--version"], text=True).strip()
    check(rust.startswith("rustc 1.95.0 ") and os.nice(0) == 10, "host profile")
    binary, libs, helpers = assemble(work, cache, pins)
    meta = dict(source=source, snapshot=old.SNAP, linked=libs, binary=sha(binary), rustc=rust,
                scripts={p: sha(HERE/p) for p in ("authority.rs", "experiment.py")},
                support=helpers, jobs=1, nice=10, records={})
    out.mkdir(parents=True, exist_ok=False)
    for i, (arm, mode) in enumerate(ORDER):
        with tempfile.TemporaryDirectory(dir=work/"tmp") as temp, ExitStack() as stack:
            data = cycle(binary, Path(temp), packages, arm, mode, stack)
        record = out/f"cycle-{i}.json"
        record.write_bytes(compact(data)+b"\n")
        meta["records"][record.name] = sha(record)
        print(arm, mode, data["elapsed_ns"], sum(r[4] == "current" for r in data["reads"]), flush=True)
    check(meta["binary"] == sha(binary), "executable unchanged")
    (out/"metadata.json").write_bytes(compact(meta)+b"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--window", type=Path, default=WINDOW)
    p.add_argument("--cached", type=Path)
    args = p.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    work = args.work.resolve()
    work.mkdir(mode=0o700, parents=True, exist_ok=True)
    (work/"tmp").mkdir(mode=0o700, exist_ok=True)
    os.environ.update(CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true", RUSTUP_TOOLCHAIN="1.95.0",
                      TMPDIR=str(work/"tmp"))
    experiment(work, args.cached.resolve() if args.cached else None, args.out.resolve(), args.window)
