"""Read the named release result and independently check recorded accounting."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

D = Path(__file__).resolve().parent
NAME = "store::growth_reference::tests::native_growth_reference_65537_signed_accounts_and_cold_reopen"
REV = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
TREE = "61d589a3f3803d3a5d2cf4dde7c6987d912e8c51"


def check(ok, key):
    if not ok:
        raise ValueError(key)


def u64(n):
    return n.to_bytes(8, "little")


def verify(doc):
    text = doc["transcript"]
    check(text.count("running 1 test\n") == text.count("test result:") == 1, "serial harness")
    check(text.count("test " + NAME + " ... ") == 1, "exact selector")
    check(doc["gate"] == {"test": NAME, "result": "PASS", "executed_tests": 1,
                          "scope": "named-libtest-execution-only"}, "case gate")
    match = re.search(r"\nok\n\ntest result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; "
                      r"1703 filtered out; finished in (\d+\.\d+)s\n\n\Z", text)
    check(match and float(match[1]) > 0, "terminal")
    data = [json.loads(x.split("native-growth-progress ", 1)[1])
            for x in text.splitlines() if "native-growth-progress " in x]
    check(len(data) == 16, "progress records")
    for h, r in zip(range(16, 257, 16), data):
        check((h, min(65536, 4 + 256 * h)) == (r["height"], r["active_accounts"]), "trajectory")
    check(len({bytes.fromhex(r["tip"]) for r in data}) == 16, "tips")
    check(text.count("\nnative-growth-reference ") == 1, "readback")
    v = json.loads(text.split("\nnative-growth-reference ")[1].splitlines()[0])
    check(v["schema"] == "pon-native-growth-reference-readback-v2" and
          v["state_backend"] == "growth-complete-state-reference-v2", "profile")
    check(v["git_head_at_execution"] == REV and v["git_tree_at_execution"] == TREE and
          v["git_reported_clean_at_execution"] is True, "revision")
    total = v["active_permanent_accounts"]
    count = v["created_by_signed_transfers"]
    check(total == 65537 and count == 65533 and v["initial_accounts"] == total - count, "counts")
    check(v["sender_nonces"] == [(count + 3 - i) // 4 for i in range(4)], "nonces")
    current, cut = v["observation"], v["boundary_fault"]
    check(cut["stage"] == "before-publish" and cut["parent_generation"] == 256 and
          cut["parent_tip"] == data[-1]["tip"] and cut["parent_permanent_accounts"] == total - 1, "prior")
    check(v["before_reopen"] == v["after_reopen"] == {
        k: current[k] for k in ("generation", "tip", "state_root")}, "cold compare")
    check(cut["recovered_target"] == current["tip"] != cut["parent_tip"] and
          cut["recovered_generation"] == current["height"] == current["generation"] == v["blocks"] == 257
          and cut["recovered_permanent_accounts"] == current["permanent_accounts"] == total, "new")
    check(current["complete_state_required"] is True and all(
          obj[key] is False for obj in (current, v) for key in
          ("bounded_witness_qualified", "production_activation")), "scope")
    c = v["commitment"]
    check(c["account_count"] == total and c["working_count"] == current["working_keys"] == 25,
          "separate account and working key populations")
    check(c["maximum_working_keys"] == current["maximum_working_keys"] == 65536 and
          c["maximum_permanent_accounts"] == current["maximum_permanent_accounts"] == 1000000, "limits")
    check(c["account_balance"] + c["escrow_balance"] + c["reward_balance"] == c["issued"] ==
          40000000 + 1000 * current["height"], "supply")
    check(c["escrow_balance"] == 0 and
          c["reward_balance"] - 1000 * current["height"] == 40000000 - c["account_balance"],
          "non-subsidy balance change")
    for key in ("network", "parameters"):
        check(bytes(c[key]).hex() == current[key] == v["context"][key], "context")
    wire = (b"GSC2" + bytes(c["network"]) + bytes(c["parameters"]) + bytes(c["account_root"])
            + u64(total) + u64(c["account_balance"]) + u64(c["maximum_permanent_accounts"])
            + bytes(c["working_root"]) + u64(c["working_count"]) + u64(c["maximum_working_keys"])
            + u64(c["escrow_balance"]) + u64(c["reward_balance"]) + u64(c["issued"]))
    check(wire.hex() == v["encoded_commitment"], "commitment encoding")
    return dict(signed=count, progress_records=len(data), active=total, working=c["working_count"],
                generation=current["generation"], harness_seconds=match[1], bounded_witness=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--log", type=Path)
    p.add_argument("--source", type=Path)
    args = p.parse_args()
    doc = json.loads((D / "execution.json").read_bytes())
    other = json.loads((D.parent / "v10b_release_capacity/records/execution.json").read_bytes())
    check(doc["binary_sha256"] == other["463"]["binary_sha256"] and
          doc["binary"] == other["463"]["target"], "same release executable")
    if args.log:
        raw = args.log.read_bytes()
        check(len(raw) == doc["bytes"] and hashlib.sha256(raw).hexdigest() == doc["sha256"], "archived log")
        normalized = re.sub(r"\([^\n()]*/" + re.escape(doc["binary"]) + r"\)",
                            "(" + doc["binary"] + ")", raw.decode(), count=1)
        check(normalized == doc["transcript"], "only the executable directory was removed")
        if args.source:
            subprocess.run([sys.executable, "-B", "scripts/ci/check_required_native_test.py",
                            str(args.log.resolve()), "--test", NAME], cwd=args.source, check=True)
    check(not args.source or args.log, "provide the log for the original checker")
    print(json.dumps(verify(doc), sort_keys=True))


if __name__ == "__main__":
    main()
