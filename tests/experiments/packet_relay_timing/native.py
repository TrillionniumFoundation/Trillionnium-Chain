"""Measure a stop-and-wait service floor with unmodified native packet verification. Linux, Python 3.11+, Cargo offline."""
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
ORDER = tuple((rtt_ms, r) for r in range(6) for rtt_ms in
              ((1, 8) if r % 2 == 0 else (8, 1)))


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
        for i, (rtt_ms, rotation) in enumerate(ORDER):
            require(sha(exe) == meta["binary_sha256"], "caller changed")
            with tempfile.TemporaryDirectory(dir=work) as db:
                proc = subprocess.run([exe, str(rtt_ms), str(rotation)], cwd=db, timeout=600,
                                      capture_output=True, stdin=subprocess.DEVNULL,
                                      env={"TMPDIR": db, "RAYON_NUM_THREADS": "1", "LANG": "C"})
            if proc.returncode or proc.stderr:
                raise RuntimeError(proc.stderr.decode()[-600:])
            n, r, ids, clients = json.loads(proc.stdout)
            require((n, r) == (rtt_ms, rotation) and len(ids) == 16 and len(clients) == 6, "complete run")
            (out / f"trial-{i}.json").write_bytes(proc.stdout)
            meta["runs"].append(dict(exit=0, stdout=digest(proc.stdout)))
            print(i, n, r, [x[4] for x in clients], flush=True)
        require(check() == before, "changed inputs")
        (out / "receipts.json").write_text(dump(meta))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    collect(ROOT, HERE, SUPPORT, parser.parse_args().out.resolve())
