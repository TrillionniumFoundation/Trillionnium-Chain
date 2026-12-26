"""Check independent release inventories, keeping clock scopes separate."""
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent / "repeat"
sys.path.insert(0, str(HERE.parents[1] / "native_lifecycle_v1"))
from analyze import check, check_review, js, observe, summary

PINS = {
    "summary.json": "2686e4370686afa2e4a8e1c2afbf86bd86f3ce425b467ec6b9fb4c6b4e128f5e",
    "digests.json": "b8dcc9cb51068213e4eea82ede4c09f5e6319ad7987990bc3bc19eee149edc3d",
    "pool-summary.json": "834067d018c6656a48779385b908dfc9d93f499f8f6a75c903c329eb899a4e86",
    "renew-summary.json": "eb3d56326b3e36eef89204419c5e0bdc4e00b8e6f3daf6bc982b2471e356ca88"
}


def main():
    for name, expected in PINS.items():
        check(sha256((HERE/name).read_bytes()).hexdigest() == expected, name)
    digests = js(HERE / "digests.json")
    first = {r["target"]: r["sha256"] for r in observe("binaries")["executables"]}
    check(first.keys() == digests.keys(), "artifact roster")
    check([n for n in first if first[n] != digests[n]] == ["evaluation_round_observation"],
          "binary comparison")
    pool = js(HERE / "pool-summary.json")
    renewal = js(HERE / "renew-summary.json")
    check(dict(pool, actual_elapsed_ns=observe("pool")["actual_elapsed_ns"]) == observe("pool"),
          "pool outcome")
    check(dict(renewal, elapsed_ns=observe("renew")["elapsed_ns"]) == observe("renew"), "renewal")
    raw = js(HERE / "summary.json")
    for key, val in summary(pool, renewal, observe("eval")).items():
        check(raw[key] == val, key)
    repeat = check_review(raw["packet_review"], pool, renewal, observe("eval"))
    check(sum(r["bytes"] for r in repeat.values()) == raw["all_packet_bytes"], "total")
    check(repeat["pool"]["stage_ns"] / pool["actual_elapsed_ns"] == raw["pool_stage_fraction"],
          "stage clock")
    before = observe("packets")
    for name in ("evaluation", "pool", "renewal"):
        check(before[name]["ordered_sha256"] == repeat[name]["ordered_sha256"], name)
        print(name, repeat[name]["packets"], "same ordered digest")


if __name__ == "__main__":
    main()
