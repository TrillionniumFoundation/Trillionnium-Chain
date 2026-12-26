"""Check recorded lifecycle outcomes without network access, signing, or a Rust build."""
from collections import Counter
import argparse
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "cell_dht_pinned_retrieval"
sys.path.insert(0, str(BASE))
SPEC = importlib.util.spec_from_file_location("prior_verify", BASE / "verify.py")
prior = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prior)
check = prior.check
digest = prior.digest

# This table is independent of the runner's schedule and action generation.
LIFETIME = "PQ content lifetime"
WITHDRAWN = "PQ content withdrawn"
ACTIVE = "current"
EXPIRY = "PQ content observed lifetime"
ADVANCE = "PQ content owner context"
TIMELINE = (
    (109,1,LIFETIME,None),
    (110,1,ACTIVE,[129,1,ACTIVE]),
    (129,1,ACTIVE,[130,1,EXPIRY]),
    (130,1,LIFETIME,None),
    (131,1,LIFETIME,None),
    (149,2,LIFETIME,None),
    (150,2,ACTIVE,[179,2,ACTIVE]),
    (179,2,ACTIVE,[180,3,ADVANCE]),
    (180,3,WITHDRAWN,None),
    (181,3,WITHDRAWN,None),
)


def verify(directory):
    path = directory / "retrieval.json"
    prior.verify(path)
    transport = json.loads(path.read_text())
    evidence = json.loads((directory / "authorization.json").read_text())
    meta = evidence["meta"]
    check(digest(path) == meta["retrieval_sha256"], "paired retrieval record")
    check(meta["probe"] == {n:digest(HERE / n) for n in ("authorization.rs","run.py")},
          "authorization source")
    expected = {"pq.rs":"906e3c38a8f038a346e589c514b69dcb585f4d930bd7167d83aa6c495dd2ed33",
                "pq/content.rs":"3cadbf25d0c0b77bc7cf79c034d500de6d224cbf8efa0a84b0ce9c47bb9dd134"}
    check(meta["native"] == expected, "reviewed native sources")
    root = HERE.parents[2] / "trillionnium"
    if root.exists():
        src = root / "crates/trnm-data-availability/src/cell"
        check(all(digest(src / p) == h for p,h in expected.items()), "local native source")
    libs = transport["meta"]["libraries"]
    if libs is None:
        check(meta["libraries"] is None, "matching Cargo builds")
    else:
        check(all(meta["libraries"][k] == h for k,h in libs.items()), "same retained M09")
        check(set(meta["libraries"]) == set(libs) |
              {"getrandom","zeroize","trnm_crypto_primitives","trnm_protocol"}, "runtime inputs")
        check(all(len(bytes.fromhex(h)) == 32 for h in meta["libraries"].values()), "library hashes")
    check(len(bytes.fromhex(meta["binary"])) == 32, "binary digest")
    check(len(evidence["trials"]) == 6, "all lifecycle rounds")
    _, owners = prior.fixture()
    statements = [
        dict(name="a",sequence=1,issued_at=110,expires_at=130,withdrawn=False,
             bytes=3573,tcv2=owners["a"]["tcv2"]),
        dict(name="b",sequence=2,issued_at=150,expires_at=200,withdrawn=False,
             bytes=3573,tcv2=owners["b"]["tcv2"]),
        dict(name="b",sequence=3,issued_at=180,expires_at=200,withdrawn=True,
             bytes=3573,tcv2=owners["b"]["tcv2"]),
    ]
    statuses, later = Counter(), Counter()
    scans = reserved = chunks = 0
    for auth, transfer in zip(evidence["trials"],transport["trials"]):
        check(auth["issued"] == statements, "statement periods and content")
        check(auth["order"] == transfer["order"], "same round")
        check(len(bytes.fromhex(auth["cas_sha256"])) == 32
              and auth["cas_sha256"] == auth["after_sha256"], "main SQLite digest")
        final = transfer["offline"][-1]["after"]
        check(final == dict(files=3,chunks=7,logical=66862), "receiver union")
        check(len(auth["checks"]) == len(TIMELINE), "all independent process boundaries")
        for check_row, (now, sequence, status, advanced) in zip(auth["checks"],TIMELINE):
            event = statements[sequence-1]
            index = auth["order"].index(event["name"])
            check(transfer["live"][index]["tcv2"] == transfer["offline"][index]["tcv2"]
                  == event["tcv2"], "content identity across the lifecycle")
            active = status == ACTIVE
            scan = [1,49170,5] if active else [0,0,0]
            check(check_row == dict(sequence=sequence,now=now,status=status,
                                    content_at=True if active else None,advanced=advanced,
                                    scan=scan,cas=final), f"unexpected lifecycle result at {now}")
            statuses[check_row["status"]] += 1
            scans += check_row["scan"][0]
            reserved += check_row["scan"][1]
            chunks += check_row["scan"][2]
            if advanced:
                later[check_row["advanced"][2]] += 1
    print(json.dumps(dict(status="PASS",rounds=6,statement_count=18,checks=sum(statuses.values()),
                          decisions=dict(statuses),advanced_content_at=dict(later),
                          scans=scans,reserved_payload_bytes=reserved,reserved_chunks=chunks),
                     sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    verify(parser.parse_args().directory)
