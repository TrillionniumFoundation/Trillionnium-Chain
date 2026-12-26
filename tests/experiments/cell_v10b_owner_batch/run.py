"""Run paired V3 controls and the local batch patch. No upstream writes."""
import argparse
import base64
import json
import os
from pathlib import Path
import sys
import zlib

from build import ROOT, FLAGS, LIB, rustc
from study import libraries, observe, require, sha, short

ARMS = (("original", "v3"), ("experimental", "v3"),
        ("experimental", "tail"), ("experimental", "all"))


def cases(round_index):
    if round_index == 4:
        for delay in (0, 20):
            for tree, how in (*ARMS[:2], ("experimental", "one")):
                yield tree, f"norules-{how}-live", delay
        for tree in ("original", "experimental"):
            yield tree, "control", 0
    else:
        for delay in ([0, 20] if round_index % 2 == 0 else [20, 0]):
            owners = ["paired", "independent"]
            if (round_index+delay//20) % 2:
                owners.reverse()
            for layout in owners:
                for j in (0, 1, 3, 2):
                    tree, how = ARMS[(round_index+j) % 4]
                    yield tree, f"{layout}-{how}-live", delay


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("work", "out", "deps"):
        p.add_argument("--"+arg, type=Path, required=True)
    p.add_argument("--cargo", type=Path)
    p.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    p.add_argument("--smoke", action="store_true")
    args = p.parse_args()
    require(sys.platform == "linux" and sys.version_info >= (3, 11), "Linux 3.11+")
    work, out, deps = args.work.resolve(), args.out.resolve(), args.deps.resolve()
    meta = json.loads((work/"build.json").read_bytes())
    require(meta["patch"] == sha((ROOT/"entry.patch").read_bytes()) and
            meta["build"] == sha((ROOT/"build.py").read_bytes()), "exact local build")
    out.mkdir(mode=0o700)
    paths = libraries(deps, args.cargo)
    for p in paths.values():
        require(meta["rlibs"][p.name] == sha(p.read_bytes()), p.name)
    for name in meta["support"]:
        require(meta["support"][name] == sha((work/name).read_bytes()), name)
    meta.update(smoke=args.smoke, python=sys.version.split()[0], nice=os.nice(0),
                tmpfs_requested=args.temp.resolve() == Path("/dev/shm"), files={},
                experiment={n: sha((ROOT/n).read_bytes()) for n in ("run.py", "overlap.rs", "controls.rs")})
    for name in ("overlap.rs", "controls.rs"):
        (work/name).write_bytes((ROOT/name).read_bytes())
    for tag, variant in meta["variants"].items():
        rlib = work/tag/f"lib{LIB}.rlib"
        require(variant["library"] == sha(rlib.read_bytes()), tag)
        variant["cfg"] = ["--cfg", "owner_batch"] if tag == "experimental" else []
        exe = out/tag
        rustc(work, deps, [*FLAGS, *variant["cfg"], "overlap.rs", "-o", str(exe)],
              paths | {LIB: rlib})
        variant["binary"] = sha(exe.read_bytes())
    for k in range(1 if args.smoke else 5):
        sample = [("original", "control", 0), ("experimental", "control", 0),
                  ("experimental", "norules-one-live", 0),
                  ("experimental", "independent-all-live", 20)] if args.smoke else cases(k)
        rows = []
        for tree, mode, delay in sample:
            row = observe(out/tree, args.temp.resolve(), mode, delay)
            rows.append(dict(row, tree=tree))
            r = row.get("record", {})
            print(k, tree, mode, delay, row["exit"], r.get("complete_ns"), r.get("failure"), flush=True)
        raw = base64.b64encode(zlib.compress(short(rows).encode(), 9))+b"\n"
        filename = f"trial-{k}.txt"
        (out/filename).write_bytes(raw)
        meta["files"][filename] = sha(raw)
    (out/"metadata.json").write_text(json.dumps(meta, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    main()
