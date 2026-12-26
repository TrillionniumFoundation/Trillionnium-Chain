"""Paired Linux libtest replays. Every case runs once in each arm, failures retained."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

SOURCE = "206e7c103582812ee7f90f05e171ff0f09ba15216d6a3f2cb517032059dd0ee5"
ORDER = ("shared", "isolated", "isolated", "shared") * 10
TARGET = "native_packet_observer"
RESULT = re.compile(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                    r"(\d+) measured; (\d+) filtered out;", re.M)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def names(source):
    check(digest(source) == SOURCE, "different observer source")
    cases = sorted(re.findall(r"^#\[test\]\nfn (\w+)\(\) \{", source.read_text(), re.M))
    check(len(cases) == len(set(cases)) == 15, "test roster")
    return cases


def read_result(output, status, wanted):
    found = re.findall(r"^test (\w+) \.\.\. (ok|FAILED)$", output, re.M)
    check(sorted(x for x, _ in found) == sorted(wanted), "different cases ran")
    failed = sorted(x for x, outcome in found if outcome == "FAILED")
    p, f = len(wanted) - len(failed), len(failed)
    check(RESULT.findall(output) == [("FAILED" if f else "ok", str(p), str(f), "0", "0", str(15 - p - f))],
          "missing or partial result")
    check(status == (101 if f else 0), "exit status")
    return failed


def run(binary, source, destination):
    check(binary.is_file() and re.fullmatch(TARGET + r"-[0-9a-f]{16}", binary.name), "binary")
    cases = names(source)
    original = digest(binary)
    directory = source.parent.parent

    def invoke(args):
        return subprocess.run([binary, *args], cwd=directory, timeout=30, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    listing = invoke(["--list", "--format", "terse"])
    check(listing.returncode == 0 and sorted(listing.stdout.splitlines()) ==
          [x + ": test" for x in cases], "libtest list")
    destination.mkdir()
    with (destination / "paired.jsonl").open("x") as fp:
        for i, arm in enumerate(ORDER):
            start = time.monotonic_ns()

            def execute(case):
                args = (["--test-threads", "2"] if case is None else
                        ["--test-threads", "1", "--exact", case])
                process = invoke(args)
                if process.returncode:
                    log = destination / f"{i:02}-{case or 'shared'}.log"
                    log.write_text(process.stdout)
                failures = read_result(process.stdout, process.returncode, cases if case is None else [case])
                return failures, sorted(re.findall(r'message: "(RESOURCE_OWNER_(?:NODE_)?BUSY)"', process.stdout))

            if arm == "shared":
                results = [execute(None)]
            else:
                with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                    results = list(pool.map(execute, cases))
            nanos = time.monotonic_ns() - start
            failed = sorted(item for failures, _ in results for item in failures)
            busy = sorted(item for _, reasons in results for item in reasons)
            check(digest(binary) == original and digest(source) == SOURCE, "input drift")
            observation = dict(run=i, arm=arm, nanos=nanos, cases=cases, failures=failed, busy=busy,
                               target=original, source=SOURCE, processes=len(results))
            print(json.dumps(observation, separators=(",", ":"), sort_keys=True), file=fp, flush=True)
    print(digest(destination / "paired.jsonl"))


if __name__ == "__main__":
    run(*(Path(arg).resolve() for arg in sys.argv[1:]))
