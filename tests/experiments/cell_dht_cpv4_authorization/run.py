"""Independent CPV4 lifecycle on an offline CAS populated via native BEP5/BEP52."""
import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "cell_dht_pinned_retrieval"
sys.path.insert(0, str(BASE))
SPEC = importlib.util.spec_from_file_location("retrieval", BASE / "run.py")
base = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(base)
digest = base.digest
SCENARIOS = [
    ("a", 109, 1, None), ("a", 110, 1, [129,1]), ("a", 129, 1, [130,1]),
    ("a", 130, 1, None), ("a", 131, 1, None),
    ("b", 149, 2, None), ("b", 150, 2, [179,2]), ("b", 179, 2, [180,3]),
    ("b", 180, 3, None), ("b", 181, 3, None),
]


def build(tree, retained):
    peer, libs = base.build(tree, retained)
    if retained:
        deps = retained.resolve() / "release/deps"
        paths = {"trnm_data_availability":retained.resolve() / "tmp/libm09_0.rlib"}
        for name in ("serde_json","hex","zeroize","trnm_crypto_primitives","trnm_protocol"):
            (paths[name],) = deps.glob(f"lib{name}-*.rlib")
        (paths["getrandom"],) = [p for p in deps.glob("libgetrandom-*.rlib")
                                  if "getrandom-0.2.17/" in
                                  (deps / (p.stem[3:] + ".d")).read_text()]
        hashes = {name:digest(path) for name,path in paths.items()}
        for name, previous in libs.items():
            if previous != hashes[name]:
                raise ValueError("different native dependencies")
        binary = tree / "authorization"
        cmd = ["rustc", "--edition", "2021", "-C", "codegen-units=1", "-C", "opt-level=1",
               "-L", f"dependency={deps}"]
        for name, path in paths.items():
            cmd.extend(["--extern", f"{name}={path}"])
        subprocess.run(cmd + [str(HERE / "authorization.rs"), "-o", str(binary)], check=True)
        if hashes != {name:digest(path) for name,path in paths.items()}:
            raise ValueError("dependency changed during link")
        return peer, binary, libs, hashes
    with (tree / base.CRATE / "examples/loopback_authority.rs").open("xb") as out:
        out.write((HERE / "authorization.rs").read_bytes())
    subprocess.run(["cargo", "build", "--release", "--locked", "--offline", "-j", "1",
                    "--target-dir", str(tree / "target"), "-p", "trnm-data-availability",
                    "--example", "loopback_authority"], cwd=tree / "trillionnium", check=True)
    return peer, tree / "target/release/examples/loopback_authority", None, None


def invoke(binary, path, action, request):
    result = subprocess.run([binary,action], cwd=path, input=json.dumps(request), text=True,
                            stdout=subprocess.PIPE, timeout=15, check=True)
    return json.loads(result.stdout)


def trial(peer, binary, tree, order):
    _, owners = base.fixture()
    policy = tree / "issuer"
    policy.mkdir(mode=0o700)
    issued = invoke(binary, policy, "issue", {k:v["tcv2"] for k,v in owners.items()})
    record = base.trial(peer, tree, order)
    # The original runner has already closed the network, deleted the seed CASes,
    # and reopened the receiver in two new processes at this point.
    db = tree / "client/cas.sqlite"
    initial = digest(db)
    observations = []
    for name, now, sequence, advance in SCENARIOS:
        observation = invoke(binary, policy, "check", dict(owner=owners[name], now=now,
                                                          sequence=sequence, advance=advance))
        if digest(db) != initial:
            raise ValueError("receiver main SQLite file changed")
        observations.append(observation)
    return record, dict(order=order, issued=issued, cas_sha256=initial,
                        after_sha256=digest(db), checks=observations)


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, separators=(",",":"))
        print(file=stream)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="new output directory")
    parser.add_argument("--cached-target", type=Path, help="optional retained release libraries")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="cell-cpv4-") as temp:
        tree = Path(temp)
        peer, binary, libs, authlibs = build(tree, args.cached_target)
        src = base.ROOT / base.CRATE / "src/cell"
        incoming = {"base":base.MAIN, "lock":digest(base.ROOT / base.LOCK),
                    "rustc":subprocess.check_output(["rustc", "--version"], text=True).strip(),
                    "binary":digest(peer), "libraries":libs,
                    "probe":{p:digest(BASE / p) for p in ("fixture.py","run.py","retrieve.rs")},
                    "native":{p:digest(src / p) for p in base.SOURCES}}
        meta = {"binary":digest(binary), "libraries":authlibs,
                "probe":{p:digest(HERE / p) for p in ("authorization.rs","run.py")},
                "native":{p:digest(src / p) for p in ("pq.rs","pq/content.rs")}}
        transfers, checks = [], []
        for i, order in enumerate(["ab","ba"] * 3):
            with tempfile.TemporaryDirectory(dir=tree) as sandbox:
                transfer, authority = trial(peer, binary, Path(sandbox), order)
                transfers.append(transfer)
                checks.append(authority)
            print(f"round {i+1} {order}", flush=True)
        if digest(peer) != incoming["binary"] or digest(binary) != meta["binary"]:
            raise ValueError("probe changed")
        transfer_path = args.out / "retrieval.json"
        write(transfer_path, dict(meta=incoming, trials=transfers))
        meta["retrieval_sha256"] = digest(transfer_path)
        write(args.out / "authorization.json", dict(meta=meta, trials=checks))


if __name__ == "__main__":
    main()
