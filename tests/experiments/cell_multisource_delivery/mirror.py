"""Run the exact opposite candidate order using the original runner and original probes."""
import argparse
import itertools
import json
from pathlib import Path
import subprocess
import tempfile

import run as benchmark


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cached-target", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="cell-mirror-") as tmp:
        tree = Path(tmp)
        peer, binary, libraries = benchmark.build(tree, args.cached_target)
        digest, peers = benchmark.digest, benchmark.peers
        meta = dict(source=peers.MAIN, lock=digest(peers.ROOT / peers.LOCK), libraries=libraries,
                    probe={f: digest(benchmark.HERE / f) for f in ("run.py", "materials.py", "probe.rs")},
                    previous={f: digest(benchmark.BASE / f) for f in ("run.py", "fixture.py", "retrieve.rs")},
                    native={f: digest(peers.ROOT / peers.CRATE / "src/cell" / f)
                            for f in benchmark.SOURCES},
                    rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                    peer=digest(peer), receiver=digest(binary), records={},
                    mirror=digest(Path(__file__)))
        old = benchmark.release(2)
        new = benchmark.release(3, bytes.fromhex(old[1]["root"]))
        cases = list(itertools.permutations(benchmark.MODES))
        for i in reversed(range(len(cases))):
            with tempfile.TemporaryDirectory(dir=tree) as where:
                # Group positions 0 and 2 exchange places. Advancing the order flag flips each pair.
                block = benchmark.cycle(peer, binary, Path(where), old, new, cases[i][::-1], i+1)
            out = args.out / f"cycle-{i+1}.json"
            with out.open("xb") as handle:
                handle.write(benchmark.compact(block)+b"\n")
            meta["records"][out.name] = digest(out)
        benchmark.check(digest(peer) == meta["peer"] and digest(binary) == meta["receiver"],
                        "probe changed")
        with (args.out / "metadata.json").open("x", encoding="ascii") as f:
            print(json.dumps(meta, indent=2, sort_keys=True), file=f)


if __name__ == "__main__":
    main()
