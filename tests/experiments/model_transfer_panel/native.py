"""Link the original development Node, reusing the earlier observation helper."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def order(data):
    arms = data["eligible"]
    return [("legacy", arm) for arm in arms] + [("authenticated_v1", arm) for arm in reversed(arms)]


def execute(root, here, support, data, raw, out):
    sys.path.insert(0, str(support))
    from run import inputs, sha, require, build, digest, dump
    bound = inputs(root, support)
    require(bound["observer.rs"] == "c4344546858df145c7dbf40cd5216226e250c5105ce93942c321018432dabb88"
            and bound["run.py"] == "5577928af5f37c7da4a790d7545e130a3e2895be97d4a873624d6ada4f6a054a",
            "public observation helper revision")
    require(digest(raw) == data["sha256"], "manifest hash")
    out.mkdir(exist_ok=False, parents=True)
    with tempfile.TemporaryDirectory(prefix="trnm-two-windows-") as td:
        work = Path(td)
        common = (support / "observer.rs").read_text()
        prefix = common[:common.index("const KEYS:")] + common[common.index("fn open("):common.index("fn main()")]
        source = "#![allow(dead_code)]\n" + prefix + (here / "window.rs").read_text()
        src = work / "source"
        src.mkdir()
        (src / "observer.rs").write_text(source)
        (work / "plan.json").write_text(dump(data))
        (work / "window.json").write_bytes(raw)
        exe, meta = build(root, src, work)
        meta.update(helper=bound, rust_source=sha(src / "observer.rs"), plan=sha(work / "plan.json"),
                    driver=sha(here / "native.py"), runs=[])
        for i, (owner, arm) in enumerate(order(data)):
            require(sha(exe) == meta["binary_sha256"], "executable changed")
            with tempfile.TemporaryDirectory(dir=work) as storage:
                start = time.monotonic_ns()
                obs = subprocess.run([exe, owner, arm], cwd=storage, timeout=700,
                                     env={"LANG": "C", "TMPDIR": storage, "RAYON_NUM_THREADS": "1"},
                                     stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                duration = time.monotonic_ns() - start
                if obs.returncode or obs.stderr:
                    (out / f"failed-{i}.log").write_bytes(obs.stderr)
                    raise RuntimeError("native trial failed")
            value = json.loads(obs.stdout)
            require(value["producer"] == owner and value["strategy"] == arm, "trial order")
            (out / f"trial-{i}.json").write_bytes(obs.stdout)
            meta["runs"].append(dict(exit=0, stdout=digest(obs.stdout), process_ns=duration))
            print(i, arm, owner, round(duration / 1e9, 3), value["rounds"][1]["artifact"], flush=True)
        require(inputs(root, support) == bound, "inputs changed")
        (out / "receipts.json").write_text(dump(meta))


if __name__ == "__main__":
    import argparse
    from fit import make, manifest, project, dump
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    data = make()
    if dump(project(data)) != (HERE / "training.json").read_text():
        raise ValueError("frozen training")
    execute(ROOT, HERE, HERE.parent / "model_chain_replay", data, manifest()[0], args.out.resolve())
