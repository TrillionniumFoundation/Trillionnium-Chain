"""Read paired original and test-only snapshot receipts from retained execution logs."""
import argparse
import json
from pathlib import Path
import re

from prepare import HEAD, INPUTS, NAME, PREFIX, candidate, need, sha

HERE = Path(__file__).resolve().parent
CASE = "ingress::public_v3::request_observation::tests::" + NAME
OUTPUTS = {
    "request_observation.rs": "64fe09f9cfdfd1a9b6d1aed0ea237b3495dc95bd9b1f0761c4fb7103d5e862d7",
    "request_observation_snapshot_tests.rs": "f9534c8935e0985d56bf23a9dd4a8443a007f1a402dadc92a87d0972fdb53ff0"
}


def suite(file):
    b = file.read_bytes()
    text = b.decode()
    results = re.findall(r"^test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                         r"(\d+) measured; (\d+) filtered out", text, re.M)
    need(results, "missing final libtest summary")
    verdict = re.findall(r"^test " + re.escape(CASE) + r" \.\.\. (ok|FAILED)$", text, re.M)
    need(len(verdict) == 1, "target identity")
    return dict(sha256=sha(b), bytes=len(b), passed=int(results[-1][1]), failed=int(results[-1][2]),
                ignored=int(results[-1][3]), filtered=int(results[-1][5]), case=verdict[0],
                timeout="live snapshot did not enter the held record" in text)


def collect(logs, original, modified):
    tools = {"base": original, "copy": modified}
    data = dict(head=HEAD, target=CASE, sources=INPUTS, generated=OUTPUTS, suites={}, repeats=[])
    for key, p in [
        ("base", "node-copy-native-tests-a-base.log"),
        ("copy", "snapshot-copy-all-a.log"),
        ("scoped", "snapshot-copy-a-control.log")
    ]:
        data["suites"][key] = suite(logs / p)
    data["binaries"] = {arm: sha(p.read_bytes()) for arm, p in tools.items()}
    d = logs / "snapshot-copy-a" / "repeats"
    for rec in json.loads((d / "paired.json").read_bytes()):
        trial = suite(d / (rec["arm"] + "-" + str(rec["pair"]) + ".log"))
        need(rec["sha256"] == trial["sha256"] and rec["ok"] == (trial["case"] == "ok"), "pair")
        need(trial["timeout"] == rec["held_record_failure"], "marker")
        data["repeats"].append(dict(arm=rec["arm"], pair=rec["pair"], **trial))
    data["isolated_before_pairing"] = [suite(logs / f"snapshot-repeat-control-a-{i}.log") for i in range(8)]
    return data


def check(data):
    need((data["head"], data["target"]) == (HEAD, CASE), "source")
    need(data["sources"] == INPUTS and data["generated"] == OUTPUTS, "file mapping")
    need(set(data["binaries"]) == {"base", "copy"} and len(set(data["binaries"].values())) == 2, "builds")
    expected = {"base": [1661, 1, 42, 0], "copy": [1662, 0, 42, 0], "scoped": [39, 0, 0, 1665]}
    for key, counts in expected.items():
        r = data["suites"][key]
        need([r[x] for x in ("passed", "failed", "ignored", "filtered")] == counts, key)
        need((r["case"], r["timeout"]) == (("FAILED", True) if key == "base" else ("ok", False)), key)
    order = [(pair, arm) for pair in range(32) for arm in
             (["base", "copy"] if pair % 2 == 0 else ["copy", "base"])]
    need([(r["pair"], r["arm"]) for r in data["repeats"]] == order, "complete pairs")
    extra = data["isolated_before_pairing"]
    need(len(extra) == 8, "earlier isolated repeats")
    for r in data["repeats"] + extra:
        need(r["case"] == "ok" and not r["timeout"], "isolated result")
        need([r[x] for x in ("passed", "failed", "ignored", "filtered")] == [1, 0, 0, 1703], "isolated scope")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--logs", type=Path)
    p.add_argument("--base-bin", type=Path)
    p.add_argument("--copy-bin", type=Path)
    p.add_argument("--source", type=Path)
    p.add_argument("--emit", type=Path)
    args = p.parse_args()
    if args.source:
        out = candidate(args.source.resolve())
        need({path.name: sha(data) for path, data in out.items()} == OUTPUTS, "exact changes")
    if args.logs:
        result = collect(args.logs, args.base_bin, args.copy_bin)
    else:
        result = json.loads((HERE / "receipts.json").read_bytes())
    check(result)
    if args.emit:
        args.emit.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    else:
        need(result == json.loads((HERE / "receipts.json").read_bytes()), "receipt")
    print("PASS", len(result["repeats"]) // 2, "pairs and three suites. Original suite failure retained.")
