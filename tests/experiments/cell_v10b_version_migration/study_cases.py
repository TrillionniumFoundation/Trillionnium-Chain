"""Process-isolated native V10b delivery of a parent, one child and their retained history."""
import argparse
import base64
import json
import os
from pathlib import Path
import selectors
import shutil
import subprocess
import sys
import tempfile
import time
import zlib

from cases import HERE, BASE, TYPES, cases
from study import FLAGS, helpers, libraries, require, sha, short, source
from whole import foundation


def replace(blob, key, value):
    require(blob.count(key) == 1, key)
    return blob.replace(key, value)


def support(root):
    # Only the application fixture and expected values in the example change.
    # No library code is copied, patched or compiled here.
    files = helpers(root)
    f = files["fixture.rs"].decode()
    f = replace(f, "create(payload_bytes: usize)", "create(payload_bytes: usize, kind:&str, parent:Option<[u8;32]>)")
    f = replace(f, "&(index as f32)", "&(value_for(index as u64,kind) as f32)")
    f = replace(f, "let model_context = context(environment.id());",
                "let mut model_context = context(environment.id()); if let Some(id)=parent{model_context.parent=id;}")
    f = replace(f, "new(model_context, 2,", "new(model_context, if parent.is_some(){3}else{2},")
    f = replace(f, "CellModelReleaseRootV1::new(model, vec![])", "CellModelReleaseRootV1::new(model, parent.into_iter().collect())")
    files["fixture.rs"] = f.encode()
    helpers_text = files["helpers.rs"].decode()
    helpers_text = replace(helpers_text, "cancelled: &AtomicBool,", "cancelled: &AtomicBool,kind:&str,")
    helpers_text = replace(helpers_text, "check(value.to_bits() == (index as f32)",
                           "let weight=value_for(index,kind); check(value.to_bits() == (weight as f32)")
    helpers_text = replace(helpers_text, "expected_integer = 2 * index + 1", "expected_integer = 2 * weight + 1")
    helpers_text = replace(helpers_text, "input=float32(i)", "input=float32(weight)")
    helpers_text = replace(helpers_text, "expected=float32(2*i+1)", "expected=float32(2*weight+1)")
    files["helpers.rs"] = helpers_text.encode()
    files["foundation.rs"] = foundation()
    before = (HERE.parent/"cell_v10b_dependency_delivery"/"dependencies.rs").read_text()
    require(sha(before.encode()) == "6e412bfa50ad08b876f3a41716956d0897c620efdad5befe0a2d6c129a277026",
            "source helper")
    common = before[before.index("type Job"):before.index("const OP")]
    common += before[before.index("fn budget"):before.index("enum Reader")]
    common += before[before.index("fn receipt"):before.index("fn acquire")]
    files["shared.rs"] = common.encode()
    prior = (HERE.parent/"cell_v10b_batch_lifecycle"/"lifecycle.rs").read_text()
    require(sha(prior.encode()) == "4919e634a1afe81f9e33a9542d32ed57d640b7240de17c807ada9b132f926e7c",
            "version reconstruction helper")
    common = prior[prior.index("fn allowance"):prior.index("fn init")]
    common += prior[prior.index("fn load_context"):prior.index("fn paused")]
    common = replace(common, "let f = fixture::Fixture {",
                     'let index=pins["index"].as_u64().ok_or("member index")? as usize; let f = fixture::Fixture {')
    common = replace(common, "bindings()[0]", "bindings()[index]")
    common = replace(common, "member_index: 0", "member_index: index")
    common = replace(common, "assert_eq!(f.member_index, 0);",
                     "assert_eq!(f.binding.manifest().size(),SIZE as u64);")
    files["restore.rs"] = common.encode()
    files["migrate.rs"] = (HERE/"migrate.rs").read_bytes()
    return files


def build(args, work):
    root, deps = args.candidate.resolve(), args.deps.resolve()
    subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=root, check=True)
    origin = source(root)
    paths = libraries(deps, args.cargo)
    rustc = subprocess.check_output(["rustc", "--version"], text=True).strip()
    require(rustc.startswith("rustc 1.95.0 "), "compiler")
    work.mkdir(mode=0o700)
    data = support(root)
    for name, raw in data.items():
        (work/name).write_bytes(raw)
    cmd = ["rustc", *FLAGS, "migrate.rs", "-L", f"dependency={deps}", "-o", "migrate"]
    for name, path in sorted(paths.items()):
        cmd += ["--extern", f"{name}={path}"]
    subprocess.run(cmd, cwd=work, check=True)
    return {"source": origin, "libs": {p.name: sha(p.read_bytes()) for p in paths.values()},
            "scripts": {p: sha((HERE/p).read_bytes()) for p in ("cases.py", "study_cases.py", "migrate.rs")},
            "helpers": {p: sha(b) for p, b in data.items()}, "rustc": rustc, "flags": FLAGS,
            "binary": sha((work/"migrate").read_bytes()), "python": sys.version.split()[0],
            "smoke": args.smoke, "nice": os.nice(0), "files": {}}


def directory_bytes(home):
    return sum(f.stat().st_size for f in home.rglob("*") if f.is_file())


def cycle(binary, temp, table, kind, reverse):
    require(shutil.disk_usage(temp).free >= 384 << 20, "temporary file space")
    with tempfile.TemporaryDirectory(dir=temp) as home:
        root = Path(home)
        (root/"meta").mkdir()
        (root/"seeds").mkdir()
        env = dict(os.environ, TMPDIR=home)

        def start(role, target, **args):
            if role != "lineage":
                args["pins"] = table[target]["pins"]
            return subprocess.Popen([binary, role, target, short(args)], cwd=home, env=env,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        def finish(child):
            text, err = child.communicate(timeout=80)
            if child.returncode:
                print(child.args[1:3], child.returncode, err[:280], flush=True)
                raise RuntimeError("worker returned an error")
            return json.loads(text)

        def transfer(target, peers, operation):
            started = time.perf_counter_ns()
            ports, entered = [None]*5, []
            for p in peers:
                worker = start("provider", target, peer=p)
                entered.append(worker)
                with selectors.DefaultSelector() as sel:
                    sel.register(worker.stdout, selectors.EVENT_READ)
                    require(sel.select(timeout=10), "listener ready")
                ports[p] = int(worker.stdout.readline())
                require(0 < ports[p] <= 65535, "own loopback port")
            request = finish(start("get", target, ports=ports, op=operation))
            seeds = [finish(worker) for worker in entered]
            return {"name": target, "client": request, "sources": seeds,
                    "wall_ns": time.perf_counter_ns()-started, "files": directory_bytes(root),
                    "seeds_present": (root/"seeds").exists()}

        def ancestry():
            return finish(start("lineage", kind, parent=table["parent"]["pins"],
                                child=table[kind]["pins"], proof=table[kind]["proof"]))

        begin = time.perf_counter_ns()
        initial = [finish(start("init", name, parent=table["parent"]["pins"])) for name in ("parent", kind)]
        sequence = [kind, "parent"] if reverse else ["parent", kind]
        one, two = sequence
        # Offline fixture scheduler supplies only holders of absent storage pieces.
        need = [j for j, key in enumerate(table[two]["keys"]) if key not in table[one]["keys"]]
        first = transfer(one, list(range(5)), 211)
        incomplete = ancestry()
        second = transfer(two, sorted({j % 2 for j in need}), 212)
        shutil.rmtree(root/"seeds")
        complete = ancestry()
        rollback = transfer(one, [], 213)
        replay = transfer(two, [], 214)
        print(kind, reverse, need, incomplete["lineage"], complete["lineage"],
              second["client"]["final"]["wire"], complete["cas"], flush=True)
        return {"kind": kind, "reverse": reverse, "init": initial, "first": first, "missing": incomplete,
                "second": second, "complete": complete, "rollback": rollback, "replay": replay,
                "elapsed_ns": time.perf_counter_ns()-begin}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("candidate", "deps", "work", "out"):
        parser.add_argument("--"+key, type=Path, required=True)
    parser.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    parser.add_argument("--cargo", type=Path)
    parser.add_argument("--smoke", action="store_true")
    a = parser.parse_args()
    work, out = a.work.resolve(), a.out.resolve()
    require(not work.exists() and not out.exists(), "fresh work directories")
    meta = build(a, work)
    out.mkdir(mode=0o700)
    table = cases()
    for i in range(1 if a.smoke else 4):
        order = TYPES[i:]+TYPES[:i]
        rows = []
        for j, name in enumerate(order):
            for k in range(1 if a.smoke else 2):
                rows.append(cycle(work/"migrate", a.temp.resolve(), table, name, (j+k) % 2 == 1))
        raw = base64.b64encode(zlib.compress(short(rows).encode(), 9))+b"\n"
        filename = f"round-{i}.txt"
        (out/filename).write_bytes(raw)
        meta["files"][filename] = sha(raw)
    (out/"metadata.json").write_text(json.dumps(meta, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    main()
