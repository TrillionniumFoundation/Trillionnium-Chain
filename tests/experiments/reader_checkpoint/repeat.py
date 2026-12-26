"""Optional fresh offline campaign using the prior native owner verbatim."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from audit import BASE, HERE, check, inputs, summary, validate

ROOT = HERE.parents[2]


def fresh(deps, out):
    check(sys.platform == "linux", "Linux required")
    subprocess.run(["bash","scripts/project-preflight.sh"], check=True, cwd=ROOT)
    _, prior, native, settings, archive = inputs()
    with tempfile.TemporaryDirectory(prefix="checkpoint-") as tmp:
        work = Path(tmp)
        (work/"observer.rs").write_bytes((BASE/"owner.rs").read_bytes())
        (work/"transfers.rs").write_bytes(native.tx_source())
        (work/"archive.rs").write_bytes(archive)
        if deps:
            exe = native.cached(work, deps.resolve(), settings)
        else:
            sys.path.insert(0, str(native.PRIOR))
            import run
            run.LIBS = (*run.LIBS, "rustix")
            os.environ["CARGO_TARGET_DIR"] = str(work/"target")
            exe, _ = run.build(ROOT, work, work)
        env = dict(os.environ, TMPDIR=tmp, RAYON_NUM_THREADS="1")
        result = subprocess.run([sys.executable, "-B", HERE/"study.py", exe], check=True,
                                cwd=work, env=env, capture_output=True)
        check(not result.stderr, "unexpected stderr")
        metrics = validate(result.stdout, prior)
        if out:
            with out.open("xb") as target:
                target.write(result.stdout)
        print(json.dumps(summary(metrics), indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cached-deps", type=Path)
    cli.add_argument("--out", type=Path, help="optional new JSONL file")
    args = cli.parse_args()
    fresh(args.cached_deps, args.out)
