"""Supplemental all-cold V3 trials. Use the same unmodified candidate rlibs."""
import argparse
import base64
import itertools
import json
from pathlib import Path
import subprocess
import zlib

from study import HERE, FLAGS, build, libraries, observe, sha, short

ORDERS = list(itertools.permutations(("parallel1", "parallel2", "stripe2")))


def foundation():
    text = (HERE/"driver.rs").read_text()
    return text[text.index("use serde_json"):text.index("fn serve(")].encode()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("candidate", "deps", "work", "out"):
        p.add_argument("--"+arg, type=Path, required=True)
    p.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    p.add_argument("--cargo", type=Path)
    args = p.parse_args()
    args.out.mkdir(mode=0o700)
    work, deps = args.work.resolve(), args.deps.resolve()
    meta = build(args)
    (work/"foundation.rs").write_bytes(foundation())
    (work/"whole.rs").write_bytes((HERE/"whole.rs").read_bytes())
    cmd = ["rustc", *FLAGS, "whole.rs", "-L", f"dependency={deps}", "-o", "whole"]
    for name, path in sorted(libraries(deps, args.cargo).items()):
        cmd.extend(["--extern", f"{name}={path}"])
    subprocess.run(cmd, cwd=work, check=True)
    meta["second_binary"] = sha((work/"whole").read_bytes())
    meta["additional"] = {n: sha((HERE/n).read_bytes()) for n in ("whole.py", "whole.rs")}
    meta["foundation"] = sha(foundation())
    meta["files"] = {}
    for k, modes in enumerate(ORDERS):
        rows = []
        for delay in ([0, 20] if k % 2 == 0 else [20, 0]):
            for mode in modes:
                row = observe(work/"whole", args.temp.resolve(), mode, delay)
                rows.append(row)
                print(k, mode, delay, row["exit"], row.get("record", {}).get("complete_ns"), flush=True)
        raw = base64.b64encode(zlib.compress(short(rows).encode(), 9))+b"\n"
        name = f"whole-{k}.txt"
        (args.out/name).write_bytes(raw)
        meta["files"][name] = sha(raw)
    (args.out/"metadata.json").write_text(json.dumps(meta, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    main()
