"""Admission before connection under a fixed shared response allowance."""
import argparse
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SPEC = importlib.util.spec_from_file_location("bursts", HERE.parent / "cell_contention_profiles/run.py")
bursts = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bursts)
sys.path.insert(0, str(ROOT / "formal/throughput-v1"))
from release_admission import Request, reserve

ARMS = bursts.arms.ARMS
COST = {2: 263108, 3: 263119}
BUDGET = 789357
digest = bursts.common.digest


def probe():
    code = bursts.source(True).split(b"fn main() {")[0]
    changes = [(b"payload: &[u8]) {", b"payload: &[u8], mask: usize) {"),
               (b"(0..CLIENTS)", b"(0..CLIENTS).filter(|id| mask & (1 << *id) != 0)"),
               (b"Barrier::new(CLIENTS)", b"Barrier::new(targets.len())")]
    for before, after in changes:
        if code.count(before) != 1:
            raise ValueError("unexpected contention source")
        code = code.replace(before, after)
    return code + (HERE / "reservations.rs").read_bytes()


def schedule():
    orders = list(itertools.permutations(ARMS))
    for i in range(12):
        for arm in orders[i % 6]:
            for p in ((2, 3) if i % 2 == 0 else (3, 2)):
                jobs = (Request((1,) * 16, COST[p]),) * 4
                chosen = reserve(jobs, (4,), 16, BUDGET).selected
                # Calling order rotates, so each receiver is first and last three times.
                reserved = sum(1 << ((i + k) % 4) for k in chosen)
                for mask in ((15, reserved) if (i // 2) % 2 == 0 else (reserved, 15)):
                    yield i, arm, p, mask


def run(tree, bins, out, origin):
    metadata = dict(links=origin, scope="single-host, four offers per burst, cold independent caches",
                    probe_sha256=hashlib.sha256(probe()).hexdigest(),
                    binary_sha256={a: digest(f) for a, f in bins.items()},
                    inputs={str(f.relative_to(ROOT)): digest(f) for f in [
                        ROOT / "trillionnium/Cargo.lock", HERE / "run.py",
                        ROOT / "formal/throughput-v1/release_admission.py",
                        ROOT / "formal/throughput-v1/release_capacity.py",
                        *bursts.PATCHES.values()]})
    if len(set(metadata["binary_sha256"].values())) != 3:
        raise ValueError("three distinct binaries required")
    out.mkdir(exist_ok=False)
    for i, arm, p, mask in schedule():
        proc = subprocess.run([str(bins[arm]), str(i), str(p), str(mask)],
                              cwd=tree, check=True, text=True, capture_output=True, timeout=45)
        row = json.loads(proc.stdout)
        with (out / f"part-{i // 4 + 1}.jsonl").open("a") as fp:
            print(json.dumps(dict(arm=arm, mask=mask, **row), separators=(",", ":")), file=fp)
        if i % 2 == 0 and p == 2 and mask == 15:
            print(i, arm, flush=True)
    if metadata["binary_sha256"] != {a: digest(f) for a, f in bins.items()}:
        raise ValueError("binary changed")
    metadata["parts"] = {f.name: digest(f) for f in sorted(out.glob("part-*.jsonl"))}
    (out / "metadata.json").write_text(json.dumps(metadata, sort_keys=True, indent=2) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp)
        run(tree, bursts.build(tree, args.offline, probe()), args.out, "isolated Cargo release")


if __name__ == "__main__":
    main()
