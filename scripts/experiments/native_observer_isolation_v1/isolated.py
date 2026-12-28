"""Execute the original complete observer target once through two workers."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys

from readback import SRC
from replay import check, digest, names, read_result, TARGET


def once(binary):
    check(binary.is_file() and re.fullmatch(TARGET + r"-[0-9a-f]{16}", binary.name), "binary")
    wanted = names(SRC)
    original = digest(binary)

    def invoke(*args):
        return subprocess.run([binary, *args], cwd=SRC.parent.parent, timeout=30,
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    listing = invoke("--list", "--format", "terse")
    check(listing.returncode == 0 and sorted(listing.stdout.splitlines()) ==
          [name + ": test" for name in wanted], "case roster")

    def execute(case):
        process = invoke("--test-threads", "1", "--exact", case)
        if process.returncode:
            print(process.stdout, file=sys.stderr)
        return read_result(process.stdout, process.returncode, [case])

    with ThreadPoolExecutor(max_workers=2) as pool:
        failures = [name for failed in pool.map(execute, wanted) for name in failed]
    check(digest(binary) == original and names(SRC) == wanted, "input drift")
    print(json.dumps(dict(binary=original, cases=wanted, failures=failures, workers=2), sort_keys=True))
    return int(bool(failures))


if __name__ == "__main__":
    _, executable = sys.argv
    sys.exit(once(Path(executable).resolve()))
