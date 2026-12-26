"""Run interrupted TCA3 acknowledgment with no live publisher and an external prefix."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "cell_durable_versions"
sys.path.insert(0, str(FIXTURE))
import run as original

SOURCE = "c5923e3af99c98f9fc93248f15c9919ab52e7fa2f7b05ee3079394886d7665dc"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def source():
    base = (FIXTURE / "versions.rs").read_bytes()
    require(hashlib.sha256(base).hexdigest() == SOURCE and base.count(b"fn main()") == 1,
            "original fixture")
    return base.replace(b"fn main()", b"fn clean_main()") + b"\n" + (HERE / "exit.rs").read_bytes()


def run_case(binary, seed, cut):
    with tempfile.TemporaryDirectory(prefix="trnm-interrupted-") as f:
        cwd = Path(f)

        def child(*args, expected=0):
            p = subprocess.run([binary, *map(str, args)], stdout=subprocess.PIPE, cwd=cwd,
                               timeout=60, text=True)
            require(p.returncode == expected, (seed, cut, args, p.returncode))
            return json.loads(p.stdout)

        for phase in range(1, seed+2):
            row = child(phase)
            require(row == dict(zip(original.FIELDS, original.EXPECTED[phase-1], strict=True)),
                    "preparation")
            if phase in (2, 3):
                shutil.rmtree(cwd / ("publisher-a" if phase == 2 else "publisher-b"))
            for path in cwd.glob("copy-*.sqlite*"):
                path.unlink()
        require(sorted(p.name for p in cwd.iterdir()) == ["last-anchor", "owner"], "inputs")
        pin = (cwd / "last-anchor").read_bytes()
        result = child("attempt", seed, cut, expected=91 if cut else 0)
        require((cwd / "last-anchor").read_bytes() == pin, "anchor changed")
        if not cut:
            require(result["version"] == seed and 2 <= result["ticks"] <= 1024, "callbacks")
            return result["ticks"]
        require(result == dict(cut=cut, version=seed), "exit marker")
        result = child("recover", seed, cut)
        require((cwd / "last-anchor").read_bytes() == pin, "prefix changed")
        return dict(exit_code=91, **result)


def verify(record):
    require(record["fixture_sha256"] == SOURCE, "fixture")
    require(hashlib.sha256(source()).hexdigest() == record["probe_sha256"], "driver")
    require(record["production_activation"] is False, "scope")
    require(len(record["cases"]) == 2, "two versions")
    for seed, case in enumerate(record["cases"], 1):
        n = case["callbacks"]
        require(type(n) is int and 2 <= n <= 1024 and len(case["recoveries"]) == n, "all cuts")
        for cut, row in enumerate(case["recoveries"], 1):
            # Only the last callback follows seal_ack and precedes API return.
            expected = dict(version=seed, cut=cut, before=2*seed-1+int(cut==n),
                            after=2*seed, copies=4080*seed+128, occupied=4096*(seed+1),
                            repairs=0, verified_versions=seed, same_ack_on_retry=True, exit_code=91)
            require(json.dumps(row, sort_keys=True) == json.dumps(expected, sort_keys=True),
                    (seed, cut, row))


def execute(binary):
    record = dict(fixture_sha256=SOURCE, probe_sha256=hashlib.sha256(source()).hexdigest(),
                  production_activation=False, cases=[])
    for seed in (1, 2):
        n = run_case(binary, seed, 0)
        rows = [run_case(binary, seed, k) for k in range(1, n+1)]
        record["cases"].append(dict(callbacks=n, recoveries=rows))
    verify(record)
    print(json.dumps(record, indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if args.verify:
        record = json.loads((HERE / "observations.json").read_bytes())
        verify(record)
        print("Verified interrupted calls", sum(case["callbacks"] for case in record["cases"]))
    else:
        original.build(args.offline, source(), execute)
