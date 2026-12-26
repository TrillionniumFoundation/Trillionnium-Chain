"""Check one complete local experiment, with independent ILM2 weights and predictions."""
import hashlib
import json
from pathlib import Path
import re
import sys

from reference import reference, require

HERE = Path(__file__).resolve().parent
ARCHIVE = "2630afd02c972d032630db2fdfcb812ef41eb9b315fcdaed18960c98667b7f85"
NEGATIVE = "independent_evaluation hepta_execution production_activation wan_custody external_settlement".split()
FIELDS = "tip generation state_root release artifact version predictions public_row_hits".split()


def validate(value):
    require(set(value) == set(NEGATIVE + ["schema", "main_packets", "alternate_packets", "claims_per_release",
                                         "public_rows", "cold", "warm", "timeline"]), "report fields")
    require(value["schema"] == "native-fork-cell-observation-v1", "schema")
    require(all(value[k] is False for k in NEGATIVE), "scope")
    require([value[k] for k in ["main_packets", "alternate_packets", "claims_per_release", "public_rows"]]
            == [204, 22, [500, 500], 25], "packet and allocation counts")
    events = value["timeline"]
    require(len(events) == 3, "event count")
    a, b, c = events
    first, second = reference()
    for event, expected, generation in zip(events, (first, second, first), (76, 204, 205), strict=True):
        require(set(event) == set(FIELDS) and event["generation"] == generation, "event")
        for name in ("tip", "state_root", "release", "artifact", "version"):
            require(re.fullmatch("[0-9a-f]{%d}" % (128 if name == "version" else 64), event[name]), name)
        require(all(event[k] == v for k, v in expected.items()), "integer reconstruction")
    for name in ("tip", "state_root"):
        require(len({r[name] for r in events}) == 3, "state progression")
    for name in ("release", "version", "artifact", "predictions"):
        require(a[name] == c[name] and a[name] != b[name], "branch selection")
    for key, cached, payload, suppliers in [("cold", 0, 7808, 3), ("warm", 3, 1028, 1)]:
        item = value[key]
        require(set(item) == set("accepts cached requests response_bytes payload suppliers".split()), "transport")
        require(all(type(x) is int and x >= 0 for x in item.values()), "counts")
        require(item["cached"] == cached and item["payload"] == payload and item["suppliers"] == suppliers,
                "unique input")
        require(suppliers <= item["accepts"] <= 32 and item["accepts"] <= item["requests"] <= 64
                and payload < item["response_bytes"] <= 131072, "bounded responses")
    return {"packets": 226, "branch_hits": [e["public_row_hits"] for e in events],
            "payload_saved_bytes": 7808 - 1028,
            "response_saved_bytes": value["cold"]["response_bytes"] - value["warm"]["response_bytes"]}


def check(path):
    expected = (HERE / "measured.json").read_bytes()
    require(hashlib.sha256(expected).hexdigest() == ARCHIVE, "archive")
    raw = path.read_bytes()
    result = validate(json.loads(raw))
    require(raw == expected, "different exact run")
    return result


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "measured.json")))
