"""Summarize untouched source tests, preserving failed observations."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from public_bridge_verify import require


def suite(log, count, filtered=0):
    text = log.read_text()
    names = re.findall(r"^test (\S+)(?: - should panic)? \.\.\. ", text, flags=re.MULTILINE)
    fail = re.findall(r"^test (\S+)(?: - should panic)? \.\.\. FAILED$", text, flags=re.MULTILINE)
    outcome = re.findall(r"^test result: (?:ok|FAILED)\. (\d+) passed; (\d+) failed; "
                         r"0 ignored; 0 measured; (\d+) filtered out;", text, flags=re.MULTILINE)
    require(len(names)==len(set(names))==count and len(outcome)==1, "test count")
    require(tuple(map(int, outcome[0]))==(count-len(fail),len(fail),filtered), "test results")
    return dict(passed=count-len(fail),failed=sorted(fail),
                test_names=sha256("\n".join(sorted(names)).encode()).hexdigest())


def summarize(root):
    observations = {}
    for name in ("195","196","196-serial"):
        observations[name] = suite(root/f"da-{name}.log",1024)
    require(len({x["test_names"] for x in observations.values()})==1, "library test set changed")
    probes = [suite(root/f"da-probe-{i}.log",2,1022) for i in range(1,6)]
    require(len({x["test_names"] for x in probes})==1, "probe set changed")
    observations["two_focused_196"] = probes
    for label in ("clippy","da-verified-clippy"):
        text = (root/f"{label}.log").read_text()
        require("Finished" in text and "error:" not in text and "error[" not in text,
                "incomplete Clippy check")
    for label in ("fmt","da-fmt"):
        require(not (root/f"{label}.log").read_bytes(),"format observation")
    return observations


if __name__=="__main__":
    print(json.dumps(summarize(Path(sys.argv[1])),sort_keys=True,indent=2))
