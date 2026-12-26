"""Replay retained import-harness names with the old and proposed CI contracts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
JOBS = ["160729797434", "160729797468"]
PREFIX = "ingress::history_import::tests::"
SUITE = "history-import-tests"
MODULE = PREFIX + "admission_attribution_controls::"


def check(ok, note):
    if not ok:
        raise ValueError(note)


def project(s):
    lines = []
    for line in s.splitlines():
        if line.startswith("test ") and " ... {" in line:
            line = line.split(" ... {", 1)[0] + " ... [diagnostic]"
        if line.startswith(("test ", "running ", "ignored")) or line in ("ok", "FAILED"):
            lines.append(line)
    return "\n".join(lines) + "\n"


def summary(s):
    names = re.findall(r"^test (\S+) \.\.\. ", s, re.M)
    check(len(names) == len(set(names)) == 45, "names")
    check(all(n.startswith(PREFIX) for n in names), "scope")
    check(s.startswith("running 45 tests\n"), "start")
    check(s.splitlines()[-1].startswith(
        "test result: ok. 44 passed; 0 failed; 1 ignored; 0 measured; 1659 filtered out; finished in "
    ), "summary")
    check(s.count(" ... ignored, ") == 1 and PREFIX + "history_kill_cut_child ... ignored, " in s,
          "child")
    check(len([n for n in names if n.startswith(MODULE)]) == 2, "added tests")
    return names


def check_gate(root, logs, updated):
    # Use a fresh process per source version, keeping imports out of the caller.
    program = """
import json,sys
sys.path.insert(0, "scripts/ci")
from w1_native_controls import NativeControlError, validate_log
from check_w1_native_roster import check
for log in json.load(sys.stdin):
    try:
        r = validate_log("history-import-tests", log)
    except NativeControlError as exc:
        if sys.argv[1] != "old" or "unexpected or duplicate control: ingress::history_import::tests::admission_attribution_controls::" not in str(exc):
            raise
    else:
        if sys.argv[1] != "new" or r["passed_count"] != 44 or r["ignored_count"] != 1:
            raise ValueError("strict parser result")
    try:
        r = check(log, "history-import")
    except ValueError as exc:
        if sys.argv[1] != "old" or "missing, extra or duplicate" not in str(exc):
            raise
    else:
        if sys.argv[1] != "new" or r["named"] != 45 or len(r["ignored"]) != 1:
            raise ValueError("secondary roster result")
"""
    subprocess.run([sys.executable, "-B", "-c", program, "new" if updated else "old"],
                   input=json.dumps(logs), text=True, cwd=root, check=True)


def validate(root, logs):
    pins = json.loads((HERE / "pins.json").read_bytes())
    check(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip() == BASE,
          "wrong source")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=root, check=True)
    with tempfile.TemporaryDirectory() as name:
        copy = Path(name)
        files = list(pins) + ["scripts/ci/" + f for f in (
            "check_w1_native_roster.py", "test_w1_native_roster.py", "pq_source_reader.py")]
        files.append(".github/workflows/pon-w1-work-security.yml")
        for f in files:
            (copy / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / f, copy / f)
        for crate in ("trnm-pon-node", "trnm-crypto-primitives"):
            path = Path("trillionnium/crates") / crate
            shutil.copytree(root / path, copy / path, ignore=shutil.ignore_patterns("target"))
        for i in (0, 1):
            if i:
                subprocess.run(["git", "apply", "--whitespace=error", str(HERE / "history.patch")],
                               check=True, cwd=copy)
            for f, digests in pins.items():
                check(sha256((copy / f).read_bytes()).hexdigest() == digests[i], f)
            check_gate(copy, logs, bool(i))
        for suite in ("test_w1_native_roster.py", "test_w1_factorial_native_gate.py"):
            subprocess.run([sys.executable, "-B", "scripts/ci/" + suite], cwd=copy, check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path)
    p.add_argument("--logs", type=Path)
    args = p.parse_args()
    data = json.loads((HERE / "runs.json").read_bytes())
    check(list(data) == JOBS, "jobs")
    raw = json.loads(args.logs.read_bytes()) if args.logs else {}
    logs = []
    names = []
    for job, row in data.items():
        s = row["projected"]
        names.append(summary(s))
        check(project(s) == s, "projection drift")
        if args.logs:
            full = raw[job]
            check(sha256(full.encode()).hexdigest() == row["excerpt_sha256"], job)
            check(project(full) == s, "excerpt drift")
            logs.append(full)
        logs.append(s)
    check(names[0] == names[1], "order")
    if args.source:
        validate(args.source.resolve(), logs)
    print(json.dumps(dict(jobs=JOBS, names_per_job=45, gate_replay=bool(args.source),
                          excerpt_replay=bool(args.logs), hosted_workflow_pass=False)))


if __name__ == "__main__":
    main()
