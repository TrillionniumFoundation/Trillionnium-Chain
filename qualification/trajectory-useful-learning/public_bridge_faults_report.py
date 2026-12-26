"""Keep observed negative control failures separate from ordinary test passes."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from public_bridge_faults import CANCEL, PATCH
from public_bridge_verify import require


def observe(text, name):
    prefix = "cell::bep52_storage::peer::tests::window::parallel_controls::"
    require(text.count(f"test {prefix}{name} ... ") == 1, "wrong fixture")
    states = re.findall(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; 0 ignored; "
                        r"0 measured; 1025 filtered out;", text, re.M)
    require(states in ([("ok", "1", "0")], [("FAILED", "0", "1")]), "missing test result")
    count = re.findall(r"observed_cancellations=(\d+)", text)
    if name != CANCEL:
        require(count == ["1"], "negative control did not trigger exactly once")
    else:
        require(not count, "unexpected control instrumentation")
    if states[0][0] == "ok":
        return "passed"
    if re.search(r"assertion `left == right` failed\s+left: 1\s+right: 2\b", text):
        return "failed_count_1_expected_2"
    return "other_failure"


def summarize(logs):
    outcomes = {}
    expected = set()
    for name in (CANCEL, "one_trigger_with_positive_count", "one_trigger_with_strict_count"):
        counts = Counter()
        for i in range(1, 21):
            file = logs / f"{name}-{i}.log"
            expected.add(file)
            counts[observe(file.read_text(), name)] += 1
        outcomes[name] = dict(counts)
    require(set(logs.iterdir()) == expected, "unexpected logs")
    return dict(patch_sha256=sha256(PATCH.read_bytes()).hexdigest(), measured=60,
                fixture_variants=outcomes, claims_production=False)


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2, sort_keys=True))
