"""Fresh candidate-only M09 member scheduling and known-absence receipts."""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import sys
import zlib

ROOT = Path(__file__).resolve().parent
PREVIOUS = ROOT.parent/"cell_v10b_three_modes"
sys.path.insert(0, str(PREVIOUS))
from study import FLAGS, build, libraries, observe, require, sha, short
from whole import foundation

LIVE = ("one", "tail", "all", "v3")
OMIT = ("stripe", "basecopies", "copies", "double", "short")


def cases(round_index):
    if round_index < 4:
        order = [LIVE[(round_index+j) % 4] for j in (0, 1, 3, 2)]
        for delay in ([0, 20] if round_index % 2 == 0 else [20, 0]):
            layouts = ["paired", "independent"]
            if (round_index+delay//20) % 2:
                layouts.reverse()
            for placement in layouts:
                for mode in order:
                    yield f"{placement}-{mode}-live", delay
    else:
        for placement in OMIT:
            for missing in range(3 if placement in ("double", "short") else 2):
                yield f"{placement}-v3-{missing}", (round_index-4)*20


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("candidate", "deps", "work", "out"):
        p.add_argument("--"+arg, type=Path, required=True)
    p.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    p.add_argument("--cargo", type=Path)
    p.add_argument("--smoke", action="store_true")
    args = p.parse_args()
    require(not args.out.exists() and not args.work.exists(), "fresh output directories")
    work, deps = args.work.resolve(), args.deps.resolve()
    meta = build(args)
    args.out.mkdir(mode=0o700)
    (work/"foundation.rs").write_bytes(foundation())
    (work/"dependencies.rs").write_bytes((ROOT/"dependencies.rs").read_bytes())
    cmd = ["rustc", *FLAGS, "dependencies.rs", "-L", f"dependency={deps}", "-o", "dependencies"]
    for name, path in sorted(libraries(deps, args.cargo).items()):
        cmd.extend(["--extern", f"{name}={path}"])
    subprocess.run(cmd, cwd=work, check=True)
    meta["experiment_binary"] = sha((work/"dependencies").read_bytes())
    meta["experiment_sources"] = {n: sha((ROOT/n).read_bytes()) for n in ("run.py", "dependencies.rs")}
    meta["foundation"] = sha(foundation())
    meta["support"] = sha((PREVIOUS/"whole.py").read_bytes())
    meta["smoke"] = args.smoke
    meta["files"] = {}
    for k in range(1 if args.smoke else 6):
        rows = []
        sample = [("paired-all-live", 0), ("independent-tail-live", 20),
                  ("stripe-v3-0", 0), ("copies-v3-1", 0), ("short-v3-1", 0),
                  ("double-v3-1", 0)] if args.smoke else cases(k)
        for mode, delay in sample:
            row = observe(work/"dependencies", args.temp.resolve(), mode, delay)
            rows.append(row)
            r = row.get("record", {})
            print(k, mode, delay, row["exit"], r.get("complete_ns"), r.get("failure"), flush=True)
        raw = base64.b64encode(zlib.compress(short(rows).encode(), 9))+b"\n"
        name = f"batch-{k}.txt"
        (args.out/name).write_bytes(raw)
        meta["files"][name] = sha(raw)
    (args.out/"metadata.json").write_text(json.dumps(meta, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    main()
