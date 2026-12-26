"""Separate unrelated failures and verify every original and negative-control log."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from public_bridge_faults_report import observe
from public_bridge_half_frame import PARTIAL, REASON, HALF_PATCH
from public_bridge_half_run import CASES
from public_bridge_verify import require


def read_partial(text, name):
    prefix = "cell::bep52_storage::peer::tests::window::parallel_controls::"
    require(text.count(f"test {prefix}{name} ... ") == 1, "wrong case")
    outcomes = re.findall(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; 0 ignored; "
                          r"0 measured; 1025 filtered out;", text, re.M)
    require(outcomes in ([("ok", "1", "0")], [("FAILED", "0", "1")]), "missing result")
    observed = re.findall(r"test_partial deadline_refusal=(\w+)", text)
    if name == PARTIAL:
        require(not observed, "extra logging in regular test")
    else:
        require(observed in ([], ["false"], ["true"]), "ambiguous observation")
    if outcomes[0][0] == "ok":
        require(name == PARTIAL or observed, "missing refusal evidence")
        return "passed" if not observed else "passed_deadline_" + observed[0]
    if 'assertion failed: ' + REASON.removeprefix('assert!(').removesuffix(');') in text:
        require(observed == ["false"], "inconsistent refusal")
        return "failed_deadline_reason"
    if "kind: BrokenPipe" in text and not observed:
        return "failed_broken_pipe_before_check"
    return "other_failure"


def group(root, runs, *, rotated):
    groups = {}
    expected = set()
    for arm, name in CASES:
        if arm == 0 and not rotated:
            continue
        counts = Counter()
        for i in range(1, runs + 1):
            path = root / f"{name}-{i}.log"
            expected.add(path)
            parser = read_partial if arm else observe
            counts[parser(path.read_text(), name)] += 1
        groups[name] = dict(counts)
    require(expected == set(root.iterdir()), "incomplete group")
    return groups


if __name__ == "__main__":
    print(json.dumps(dict(patch_sha256=sha256(HALF_PATCH.read_bytes()).hexdigest(),
                          direct=group(Path(sys.argv[1]), 20, rotated=False),
                          rotated=group(Path(sys.argv[2]), 12, rotated=True)),
                     indent=2, sort_keys=True))
