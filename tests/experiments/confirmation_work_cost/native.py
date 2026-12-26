"""Collect ordinary native development confirmations. Linux, Python 3.11+, Cargo offline."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SUPPORT = HERE.parent / "confirmation_native_schedule"
HELPER = "9545927c737801c2735f391bfddf07f462854221ae4f2640774f35afa63a90eb"
CLOCKS = ("even", "pulse", "graded")
OWNERS = ("legacy", "authenticated_v1")
ORDER = [(OWNERS[o ^ (r % 2)], CLOCKS[(i+r) % 3], r)
         for r in range(8) for i in range(3) for o in range(2)]


def collect(root, here, support, out):
    if hashlib.sha256((support / "run.py").read_bytes()).hexdigest() != HELPER:
        raise ValueError("check build helper")
    sys.path.insert(0, str(support))
    from run import PINS, build, digest, dump, require, sha
    pins = {k: v for k, v in PINS.items() if not k.endswith("schedule.py")}

    def check():
        require(all(sha(root / name) == value for name, value in pins.items()), "source inputs")
        return dict(pins=pins, build_helper=sha(support / "run.py"),
                    caller=sha(here / "observer.rs"), driver=sha(here / "native.py"))

    before = check()
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="trnm-credit-") as td:
        work = Path(td)
        exe, meta = build(root, here, work)
        meta.update(inputs=before, runs=[])
        reports = []
        for i, (owner, clock, rotation) in enumerate(ORDER):
            require(sha(exe) == meta["binary_sha256"], "caller changed")
            with tempfile.TemporaryDirectory(dir=work) as db:
                proc = subprocess.run([exe, owner, clock, str(rotation)], cwd=db, timeout=600, capture_output=True,
                                      stdin=subprocess.DEVNULL,
                                      env={"TMPDIR": db, "RAYON_NUM_THREADS": "1", "LANG": "C"})
            if proc.returncode or proc.stderr:
                raise RuntimeError(proc.stderr.decode()[-600:])
            tips, *rows = json.loads(proc.stdout)
            require(len(tips) == 80 and len(rows) == 4, "complete run")
            reports.append([owner, clock, rotation, digest(dump(tips).encode()), rows])
            meta["runs"].append(dict(exit=0, stdout=digest(proc.stdout)))
            print(i, owner, clock, rotation, [v[4] for v in rows], flush=True)
            if i % 6 == 5:
                (out / f"trial-{rotation}.json").write_text(json.dumps(reports)+"\n")
                reports = []
        require(check() == before, "changed inputs")
        (out / "receipts.json").write_text(dump(meta))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    collect(ROOT, HERE, SUPPORT, parser.parse_args().out.resolve())
