"""Verify retained inputs and launch a fresh offline Linux campaign."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BARRIER = HERE.parent/"paired_receiver_barrier"
RUNS = ("index.json", "pairs.jsonl", "every-height.jsonl")


def check(condition, issue):
    if not condition:
        raise ValueError(issue)


def digest(b):
    return sha256(b).hexdigest()


def inputs():
    check(digest((BARRIER/"receiver_replay.py").read_bytes()) ==
          "eba01f41a69b0df88fbcca07e14ca6eab876ac5313a088959c3d3cdf082f1ca4", "setup")
    src = (BARRIER/"observer.rs").read_bytes()
    check(digest(src) == "f5e547589942e3ed5fd1336e3ef88ae4e84e75528386ec14c1de86c8b67ed756",
          "source fixture")
    fixture = (b"const BATCH: usize = 256;\n" +
               src[src.index(b"struct Frame"):src.index(b"fn commits(")])
    sys.path.insert(0, str(BARRIER))
    import receiver_replay
    native, prior, _ = receiver_replay.originals()
    raw = b"".join((HERE/name).read_bytes() for name in RUNS)
    receipt = (HERE/"receipt.json").read_bytes()
    check(digest(receipt) == "98b5fc97f1d51b270fee5cae28114f8b8c5a087d2a34e661d322203ec63704b8",
          "receipt")
    meta = json.loads(receipt)
    for key in ("rustc", "linked_sha256", "node_profile", "flags"):
        check(meta[key] == prior[key], key)
    check(meta["stderr_bytes"] == meta["exit"] == 0, "run result")
    check(meta["transfers_sha256"] == digest(native.tx_source()), "transfer fixture")
    check(meta["archive_sha256"] == digest(fixture), "source generator")
    check(meta["owner_sha256"] == digest((HERE/"owner.rs").read_bytes()), "owner")
    check(meta["scripts_sha256"] == {
        k: digest((HERE/k).read_bytes()) for k in ("coordinator.py", "campaign.py")
    }, "Python drivers")
    check(meta["stdout_sha256"] == digest(raw), "native campaign output")
    return raw, native, prior, fixture


def fresh(deps, output):
    check(sys.platform == "linux", "Linux reference")
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    raw, native, prior, archive = inputs()
    import verify
    observed = verify.validate(raw)
    with tempfile.TemporaryDirectory(prefix="reader-") as tmp:
        work = Path(tmp)
        (work/"transfers.rs").write_bytes(native.tx_source())
        (work/"archive.rs").write_bytes(archive)
        (work/"observer.rs").write_bytes((HERE/"owner.rs").read_bytes())
        if deps:
            exe = native.cached(work, deps.resolve(), prior)
        else:
            sys.path.insert(0, str(native.PRIOR))
            import run
            run.LIBS = (*run.LIBS, "rustix")
            os.environ["CARGO_TARGET_DIR"] = str(work/"target")
            exe, _ = run.build(ROOT, work, work)
        env = dict(os.environ, TMPDIR=tmp, RAYON_NUM_THREADS="1")
        result = subprocess.run([sys.executable, "-B", HERE/"campaign.py", exe],
                                cwd=work, check=True, capture_output=True, env=env)
        check(not result.stderr, "unexpected stderr")
        fresh_data = verify.validate(result.stdout)
        check(observed["prefixes"] == fresh_data["prefixes"], "all receipt bodies and order")
        if output:
            with output.open("xb") as out:
                out.write(result.stdout)
        print(json.dumps(verify.summary(fresh_data), indent=2))


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cached-deps", type=Path, help="optional exact dependency cache")
    cli.add_argument("--out", type=Path, help="optional new JSONL file")
    args = cli.parse_args()
    fresh(args.cached_deps, args.out)
