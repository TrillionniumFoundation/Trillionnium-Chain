"""Build and replay synthetic cross-version recovery through the native V10b provider API."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zlib

from fixture import HERE, arguments, cases
from study import FLAGS, libraries, require, sha, short, source

PRIOR = HERE.parent/"cell_v10b_version_migration"
sys.path.insert(0, str(PRIOR))
import study_cases


def support(root):
    files = study_cases.support(root)
    replace = study_cases.replace
    files["fixture.rs"] = replace(files["fixture.rs"], b"store.pack_file(&input, ctx, MAX_CHUNK_BYTES)",
                                  b"store.pack_file(&input, ctx, 16384)")
    files["foundation.rs"] = replace(files["foundation.rs"], b"const SIZE: usize = 16 << 20;",
                                     b"const SIZE: usize = 64 << 10;")
    src = files.pop("migrate.rs").decode()
    core = src[src.index('include!("foundation.rs")'):src.index("fn init(")]
    core += src[src.index("fn init("):src.index("let mut sources = Vec::new();")]
    core += "Ok(json!([cache(&store)?, hex::encode(plan.commitment())]))\n}\n"
    core += src[src.index("fn lineage("):src.index("fn main(")]
    files["baseline.rs"] = core.encode()
    files["shards.rs"] = (HERE/"shards.rs").read_bytes()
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
    cmd = ["rustc", *FLAGS, "shards.rs", "-L", f"dependency={deps}", "-o", "shards"]
    for name, path in sorted(paths.items()):
        cmd += ["--extern", f"{name}={path}"]
    subprocess.run(cmd, cwd=work, check=True)
    return {"source": origin, "libs": {p.name: sha(p.read_bytes()) for p in paths.values()},
            "scripts": {p: sha((HERE/p).read_bytes()) for p in ("fixture.py", "trial.py", "shards.rs")},
            "helpers": {p: sha(b) for p, b in data.items()}, "rustc": rustc, "flags": FLAGS,
            "binary": sha((work/"shards").read_bytes()), "python": sys.version.split()[0],
            "smoke": args.smoke, "nice": os.nice(0), "files": {}}


def directory_bytes(home):
    return sum(f.stat().st_size for f in home.rglob("*") if f.is_file())


def run(args):
    out, work = args.out.resolve(), args.work.resolve()
    out.mkdir(mode=0o700)
    receipt = build(args, work)
    temp = args.temp.resolve()
    require(shutil.disk_usage(temp).free >= 64 << 20, "temporary file space")
    receipt["capacity"] = []
    for pages in (8, 11, 12):
        with tempfile.TemporaryDirectory(dir=temp) as home:
            root = Path(home)
            for name in ("meta", "stores"):
                (root/name).mkdir()
            (root/"args.json").write_text(short(arguments(cases())))
            for action in ("start", "retain"):
                child = subprocess.run([work/"shards", action, "63", str(pages)], cwd=root,
                                       env=dict(os.environ, TMPDIR=home), timeout=80, capture_output=True)
                item = [pages, action, child.returncode, child.stderr.decode().strip()]
                if child.returncode == 0:
                    rows = json.loads(child.stdout)["added"]["published"]
                    item += [len(rows), sum(row[8] for row in rows)]
                else:
                    require(item[3] == 'Error: Invalid("retention capacity exhausted")', item[:4])
                receipt["capacity"].append(item)
                if child.returncode:
                    break

    with tempfile.TemporaryDirectory(dir=temp) as home:
        root = Path(home)
        observer = root/"receiver"
        for name in ("meta", "stores"):
            (root/name).mkdir()
        (root/"args.json").write_text(short(arguments(cases())))
        env = dict(os.environ, TMPDIR=home)

        def call(command, mask=63):
            began = time.monotonic_ns()
            child = subprocess.run([work/"shards", command, str(mask), "13"], cwd=root, env=env,
                                   timeout=80, check=True, stdout=subprocess.PIPE)
            return dict(command=command, mask=mask, elapsed=time.monotonic_ns()-began,
                        value=json.loads(child.stdout))

        for index, (count, action, selected) in enumerate(
                [(0, "start", 63), (4, "retain", 63), (5, "fill", 15), (6, "fill", 30)]):
            observer.mkdir()
            phase = call(action, selected)
            shutil.rmtree(observer)
            sizes = {str(i): directory_bytes(root/"stores"/f"s{i}") for i in range(6)}
            trace = dict(count=count, phase=phase, logical_files=sizes,
                         metadata=directory_bytes(root/"meta"), catalog=(root/"catalog.json").stat().st_size,
                         inputs=(root/"args.json").stat().st_size, requests=[])
            for live in ([63, 30, 60, 7, 0] if args.smoke else range(64)):
                observer.mkdir()
                fetch = call("load", live)
                reads = call("open", live)
                trace["requests"].append([fetch, reads])
                shutil.rmtree(observer)
            name = f"round-{index}.txt"
            data = base64.b64encode(zlib.compress(short(trace).encode(), 9))+b"\n"
            (out/name).write_bytes(data)
            receipt["files"][name] = sha(data)
            print(count, len(data), sum(r["value"]["both"]["lineage"] is True
                                       for _, r in trace["requests"]), flush=True)
    (out/"metadata.json").write_text(json.dumps(receipt, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("candidate", "deps", "work", "out"):
        parser.add_argument("--"+flag, type=Path, required=True)
    parser.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    parser.add_argument("--cargo", type=Path)
    parser.add_argument("--smoke", action="store_true")
    run(parser.parse_args())
