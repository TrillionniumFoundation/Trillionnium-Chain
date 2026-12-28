"""Reconcile Git objects and public projections. Never read historical evidence payloads."""
import argparse
from collections import Counter
import hashlib
import json
import re
import subprocess

ORIGINAL = "821b87f24c26478a6a29614a90dbbebe47647d22"
PUBLIC = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
CANDIDATE = "d9083dd15359da3abf3c2d81c0f2f01291aeaf38"
CORPUS = "config/pon/pq-cross-branch-corpus-v1.json"
SUMMARY = "docs/security/public-evidence-redaction-20261224-r004.json"
POLICY = {
    CORPUS: "4f75e8d3388696cd213d05a6b7bcd3ff6b6b210f291825e18f3f472f828c9cb1",
    SUMMARY: "bd0eb3d23729e6d384a386d058afb26c823c54fcb32b2384506d2315fc325137",
}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def git(*args):
    return subprocess.check_output(["git", "--no-lazy-fetch", "--no-replace-objects", *args])


def tree(commit):
    require(re.fullmatch("[0-9a-f]{40}", commit), "full commit required")
    require(git("cat-file", "-t", commit) == b"commit\n", "commit object required")
    out = {}
    for item in git("ls-tree", "-r", "-z", commit).split(b"\0"):
        if item:
            desc, path = item.split(b"\t", 1)
            mode, kind, oid = desc.decode().split()
            if kind == "blob" and mode in ("100644", "100755"):
                out[path.decode()] = oid
    return out


def pinned_file(obj, digest):
    body = git("cat-file", "blob", obj)
    require(hashlib.sha256(body).hexdigest() == digest, "policy digest changed")
    return json.loads(body)


def batches(summary, published, read):
    require(summary["schema"] == "public-evidence-redaction.v2.summary"
            and summary["source_ref"] == ORIGINAL and summary["total_redacted_paths"] == 5000
            and len(summary["batches"]) == 34, "unexpected projection")
    held = set(summary["held_exact_validation_paths"])
    require(len(held) == len(summary["held_exact_validation_paths"]) == 29, "held roster")
    catalog = {}
    for i, batch in enumerate(summary["batches"], 1):
        key = f"docs/security/public-evidence-redaction-20261224-r004-batch-{i:03}.json"
        require(batch["path"] == key and batch["blob"] == published.get(key), "batch tree")
        data = read(batch["blob"])
        require(data["schema"] == "public-evidence-redaction.v2" and data["source_ref"] == ORIGINAL
                and data["batch"] == i and data["held_active_exact_paths"] == 29
                and len(data["paths"]) == batch["paths"], "batch identity")
        for r in data["paths"]:
            path = r["path"]
            require(path.startswith(("evidence/", "formal/")) and path not in held and path not in catalog,
                    "wrong, held or duplicate path")
            require(type(r["redactions"]) is int and r["redactions"] > 0 and
                    all(re.fullmatch("[0-9a-f]{64}", r[k]) for k in ("source_sha256", "redacted_sha256"))
                    and r["source_sha256"] != r["redacted_sha256"], "digest description")
            catalog[path] = r
    require(len(catalog) == 5000, "incomplete projection")
    return held, catalog


def compare(trees, pins, catalog, held, content=None):
    before, after, baseline, now = trees
    require(set(catalog).isdisjoint(held), "held paths may not be substituted")
    require(all(path in before and before[path] == after.get(path) == baseline.get(path)
                == now.get(path) for path in held), "held identity changed")
    require(all(now.get(path) == pins[path] for path in pins.keys() & held),
            "held exact pin changed")
    require(pins.keys() <= now.keys(), "tracked item absent")
    for path, rec in catalog.items():
        require(before[path] != after[path] == baseline[path] == now[path], "projected path identity")
        if content is not None:
            # Only the catalog's projected version may be read. Never open an
            # unprojected evidence file even when an older identity is present.
            require(content(after[path]) == rec["redacted_sha256"], "projected content mismatch")
    for path in pins.keys() & catalog.keys():
        require(pins[path] == before[path], "historical pin differs from pre-projection tree")
    groups = Counter()
    drift = []
    for path, pin in sorted(pins.items()):
        if path in catalog:
            reason = "public_projection"
        elif now[path] == pin:
            reason = "unchanged"
        elif now[path] != baseline[path]:
            reason = "after_candidate"
        elif after.get(path) != pin:
            reason = "already_different_on_public_main"
        else:
            reason = "development_candidate"
        groups[reason] += 1
        if reason not in ("public_projection", "unchanged"):
            # Source names only. Never disclose held or evidence path details.
            if path not in held and path.startswith(("scripts/", "docs/", "config/", "tests/", "trillionnium/")):
                drift.append(dict(path=path, category=reason))
    return dict(groups=dict(groups), changed_sources=drift, projected_files=len(catalog),
                public_payload_sha256_checked=len(catalog) if content is not None else 0,
                historical_payloads_read=0, held_files=len(held), held_in_corpus=len(held & pins.keys()),
                historical_exact_gate_passed=False, qualification_granted=False, production_activation=False)


def check_payloads(names):
    """Stream only catalogued public object ids in a single Git process."""
    ids = sorted(set(names))
    require(all(re.fullmatch("[0-9a-f]{40}", oid) for oid in ids), "bad projected object")
    digests = {}
    with subprocess.Popen(["git", "--no-lazy-fetch", "--no-replace-objects",
                           "cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        try:
            for oid in ids:
                proc.stdin.write(oid.encode()+b"\n")
                proc.stdin.flush()
                header = proc.stdout.readline().split()
                require(len(header)==3 and header[:2]==[oid.encode(),b"blob"], "public blob missing")
                remain = int(header[2])
                require(remain>=0,"length")
                h = hashlib.sha256()
                while remain:
                    data = proc.stdout.read(min(remain,1024**2))
                    require(data,"partial public blob")
                    h.update(data)
                    remain -= len(data)
                require(proc.stdout.read(1)==b"\n", "blob boundary")
                digests[oid] = h.hexdigest()
        finally:
            proc.stdin.close()
        require(proc.wait()==0, "public reader failed")
    return digests


def observe(head, verify_public=False):
    states = [tree(rev) for rev in (ORIGINAL, PUBLIC, CANDIDATE, head)]
    public, baseline, current = states[1:]
    s = pinned_file(public[SUMMARY], POLICY[SUMMARY])
    historical = pinned_file(baseline[CORPUS], POLICY[CORPUS])
    require(current[SUMMARY] == public[SUMMARY], "different projection summary")
    require(current[CORPUS] == baseline[CORPUS], "historical corpus changed")
    held, rows = batches(s, public, lambda oid: json.loads(git("cat-file", "blob", oid)))
    require(all(current[b["path"]] == b["blob"] for b in s["batches"]), "current catalog changed")
    require(len(historical["pinned_blobs"]) == 2613, "different corpus size")
    # Validate every Git identity before opening any projected contents.
    report = compare(states, historical["pinned_blobs"], rows, held)
    if verify_public:
        digests = check_payloads(public[path] for path in rows)
        report = compare(states, historical["pinned_blobs"], rows, held, digests.__getitem__)
    return dict(schema="projection-observation-v1", head=head, public=PUBLIC, original=ORIGINAL,
                candidate=CANDIDATE, **report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("head")
    parser.add_argument("--verify-public", action="store_true")
    args = parser.parse_args()
    print(json.dumps(observe(args.head, args.verify_public), indent=2))
