"""Public source and receipt checks. Optional fresh native runs."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EARLIER = HERE.parent/"history_prefetch"
CPU = HERE.parent/"confirmation_native_schedule"
FILES = [HERE/f"trace-{n}-{p}.json" for n in (64,256) for p in (1,2)]
PINS = {
    EARLIER/"replay.py": "5424f617cbfd25e08e09814b994a5c6ab584854366c7d3737710acd269e29de2",
    CPU/"observer.rs": "30f20dc73ef7f7be8d118a58481355d8589f2f7a817602a27fde7601fc22043c",
    CPU/"observations/mixed/receipts.json":
        "86d61bb6ae7c448aa04e2aaff0fd7111b36b33314cdbd0c3741339c3a509f2ff",
    HERE/"receipt.json": "f9e18106c106fa362a37149ba4c041188f5a90406f768b72e372bcb549f97673",
    HERE/"diagnostic-receipt.json":
        "62b1f1350902fa98e1961c679733ec9667425a78dc0b87510c1e6985a9a46d70",
    ROOT/"trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs":
        "9e86eefcbb39e3682143d8d4314bbb147a4b7547f41e28f92617717999fc5546",
}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return sha256(data).hexdigest()


def source(diagnostic):
    raw = (HERE/"observer.rs").read_text()
    if diagnostic:
        first = raw[:raw.index("const ORDER:")]
        shared = raw[raw.index("struct Frame"):raw.index("    for part in ")]
        raw = first + "\n" + shared + (HERE/"diagnostic_tail.rs.in").read_text()
    return raw.encode()


def cpu():
    text = (CPU/"observer.rs").read_text()
    start = text.index("fn cpu()")
    return text[start:text.index("\n}\n", start)+3].encode()


def inputs():
    check(all(digest(path.read_bytes()) == value for path, value in PINS.items()), "pins")
    sys.path.insert(0, str(EARLIER))
    import replay
    native, base = replay.inputs()
    base = dict(base, linked_sha256=dict(base["linked_sha256"]))
    rustix = json.loads((CPU/"observations/mixed/receipts.json").read_bytes())["linked_sha256"]
    base["linked_sha256"]["rustix"] = rustix["rustix"]
    for diag in (False, True):
        record = json.loads((HERE/("diagnostic-receipt.json" if diag else "receipt.json")).read_bytes())
        for key in ("flags", "linked_sha256", "rustc", "node_profile"):
            check(record[key] == base[key], "library identity")
        check(record["exit"] == record["stderr_bytes"] == 0, "execution")
        check(record["cpu_sha256"] == digest(cpu()), "process clock")
        check(record["transfers_sha256"] == digest(native.tx_source()), "fixture")
        check(record["observer_sha256"] == digest(source(diag)), "caller")
        files = [HERE/"diagnostics.jsonl"] if diag else FILES
        check(record["stdout_sha256"] == digest(b"".join(p.read_bytes() for p in files)), "stdout")
    return native, base


def fresh(deps, diagnostic, out):
    check(sys.platform == "linux", "Linux required")
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    native, base = inputs()
    with tempfile.TemporaryDirectory(prefix="receiver-") as name:
        tmp = Path(name)
        (tmp/"observer.rs").write_bytes(source(diagnostic))
        (tmp/"transfers.rs").write_bytes(native.tx_source())
        (tmp/"cpu.rs").write_bytes(cpu())
        if deps:
            exe = native.cached(tmp, deps.resolve(), base)
        else:
            sys.path.insert(0, str(native.PRIOR))
            import run
            run.LIBS = (*run.LIBS, "rustix")
            os.environ["CARGO_TARGET_DIR"] = str(tmp/"target")
            exe, _ = run.build(ROOT, tmp, tmp)
        completed = subprocess.run([exe], cwd=tmp, env={**os.environ, "TMPDIR":name},
                                   check=True, capture_output=True)
        check(not completed.stderr, "native diagnostics")
        lines = completed.stdout.splitlines()
        check(len(lines) == (8 if diagnostic else 4), "fresh trace shape")
        for raw in lines:
            obj = json.loads(raw)
            old = json.loads((EARLIER/f"trace-{obj['batch']}.json").read_bytes())
            check(obj["ids"] == old["ids"] and obj["sizes"] == old["sizes"], "reference history")
        if out:
            with out.open("xb") as f:
                f.write(completed.stdout)
        print("All native assertions and packet identities passed. Durations vary.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--diagnostic", action="store_true")
    p.add_argument("--cached-deps", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    fresh(args.cached_deps, args.diagnostic, args.out)
