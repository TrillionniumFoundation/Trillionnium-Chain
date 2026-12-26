"""Project two local runs of the unmodified V10b original-state-and-exit workflow steps."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import textwrap
import zlib

REV = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
FLOW = ".github/workflows/pon-original-large-state-cpu.yml"
STEPS = ("Build the selected unchanged native profile",
         "Run both original CPU budgets and actual reactor-exit regressions")
FILES = ("build.sh", "tests.sh")


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def bodies(source):
    workflow = (source / FLOW).read_text()
    need(sha(workflow.encode()) == "e54d8ec509fc5e3f0f4c41ba449c4733ee5866ac6022c2f917026ac539243081",
         "workflow")
    return dict(zip(FILES, [textwrap.dedent(
        workflow.split('"name": "' + name + '"', 1)[1].split('"run": |-\n', 1)[1].split('\n      -\n', 1)[0]
    ) for name in STEPS]))


def project(source, runs):
    need(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source,
                                 text=True).strip() == REV, "head")
    need(not subprocess.check_output(["git", "status", "--porcelain"], cwd=source), "source")
    original = bodies(source)
    out = dict(commit=REV, architecture="x86_64", system="Linux", hosted=False,
               workflow_sha256=sha((source / FLOW).read_bytes()),
               steps={k: sha(v.encode()) for k,v in original.items()}, runs={})
    for key in ("test", "release"):
        d = runs / key
        for name, text in original.items():
            need((d / name).read_text() == text, name)
        command = json.loads((d / "build-command.json").read_bytes())
        env = command["environment"]
        need(not any(v for k,v in env.items() if k not in
                     ("CI","CARGO_HOME","CARGO_TARGET_DIR","CARGO_BUILD_JOBS",
                      "CARGO_INCREMENTAL","RUST_TEST_THREADS")), "environment")
        build = json.loads((d / "binary.json").read_bytes())
        art = build["artifact"]
        binary = Path(art["executable"])
        need(sha(binary.read_bytes()) == build["sha256"], "executable readback")
        rows = []
        for line in (d / "test-exits.tsv").read_text().splitlines()[1:]:
            name, *codes = line.split("\t")
            stem = name.split("::")[-1]
            raw = (d / (stem + ".log")).read_bytes()
            need(all(p not in raw for p in (b"/home/", b"/tmp/", b"-----BEGIN", b"/Users")), "paths")
            use = (d / (stem + ".resources.txt")).read_text()
            peak = int(use.split("Maximum resident set size (kbytes): ",1)[1].splitlines()[0])
            gate = json.loads((d / (stem + ".execution.json")).read_bytes())
            rows.append(dict(name=name, codes=list(map(int, codes)), gate=gate, peak_kib=peak,
                             size=len(raw), sha256=sha(raw),
                             transcript=base64.b64encode(zlib.compress(raw,9)).decode()))
        kept = ("CI", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL", "RUST_TEST_THREADS")
        out["runs"][key] = dict(binary=binary.name, binary_sha256=build["sha256"],
            profile=art["profile"], features=art["features"], dependency=build["m06_profile"],
            command=command["argv"], environment={k:env[k] for k in kept}, tests=rows,
            compiler=(d / "rustc.txt").read_text().splitlines()[0],
            artifacts_sha256=sha((d / "build.jsonl").read_bytes()))
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("runs", type=Path)
    a = p.parse_args()
    print(json.dumps(project(a.source, a.runs), indent=2, sort_keys=True))
