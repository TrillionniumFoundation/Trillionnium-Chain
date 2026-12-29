"""Read-only diagnostic for the seven historical module evidence packages.

Run from the repository root with python3 -B scripts/ci/diagnose_public_receipts.py.
Return 3 if any historical byte claim is held, 2 on missing or unexpected
evidence. A matching public derivative never satisfies an original digest.
No private originals, log bodies or path substitutions are emitted.
"""
from __future__ import annotations
from collections import Counter
from hashlib import sha256, sha1
import json
from pathlib import Path

from check_invariant_evidence import require, safe, unique

ROOT = Path(__file__).resolve().parents[2]
SUMMARY = "docs/security/public-evidence-redaction-20261224-r004.json"
INDEX = "config/pon/module-maturity-v1.json"
SUMMARY_PIN = "bd0eb3d23729e6d384a386d058afb26c823c54fcb32b2384506d2315fc325137"
INDEX_PIN = "86da7e012c3b25e6753b2a87104ab193bd4d915eb81a1e691824c5a7cb3e104f"
MANIFESTS_PIN = "5aa27577c5d732d87a90cf0637fef8728ae922312ebd3a1d994763175dae9f7e"


def pinned(root, path, expected):
    raw = safe(root, path).read_bytes()
    require(sha256(raw).hexdigest() == expected, "source declaration changed")
    return json.loads(raw, object_pairs_hook=unique)


def records(root, summary):
    index = {}
    for number, entry in enumerate(summary["batches"], start=1):
        raw = safe(root, entry["path"]).read_bytes()
        # Match the Git object id recorded by the pinned public summary.
        blob = sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw)
        require(blob.hexdigest() == entry["blob"], "batch identity")
        batch = json.loads(raw, object_pairs_hook=unique)
        require(batch["batch"] == number and batch["source_ref"] == summary["source_ref"]
                and batch["source_backup_sha256"] == summary["source_original_bundle_sha256"]
                and len(batch["paths"]) == entry["paths"], "batch provenance")
        for item in batch["paths"]:
            require(item["path"] not in index, "duplicate batch path")
            index[item["path"]] = item
    require(len(index) == summary["total_redacted_paths"], "incomplete public index")
    return index


def classify(expected, actual, declaration):
    if declaration is None:
        return "exact" if actual == expected else "unexpected"
    if (declaration["source_sha256"] == expected and
            declaration["redacted_sha256"] == actual and expected != actual):
        return "public_only"
    return "unexpected"


def diagnose(root=ROOT):
    summary = pinned(root, SUMMARY, SUMMARY_PIN)
    packages = pinned(root, INDEX, INDEX_PIN)["evidence_packages"]
    projections = records(root, summary)
    paths = [packages[k]["manifest"] for k in sorted(packages)]
    manifests = [(p, safe(root, p).read_bytes()) for p in paths]
    combined = b"".join(sha256(raw).digest() for _, raw in manifests)
    require(sha256(combined).hexdigest() == MANIFESTS_PIN, "manifest set changed")
    totals, groups, holds = Counter(), {}, []
    for path, raw in manifests:
        files = json.loads(raw, object_pairs_hook=unique)["files"]
        folder = Path(path).parent
        counts = Counter()
        for name, expected in sorted(files.items()):
            relative = (folder / name).as_posix()
            actual = sha256(safe(root, relative).read_bytes()).hexdigest()
            status = classify(expected, actual, projections.get(relative))
            counts[status] += 1
            if status != "exact":
                holds.append({"path": relative, "category": status})
        groups[path] = dict(counts)
        totals.update(counts)
    return {"scope": "seven declared module manifests at 660e56dd, byte comparison only",
            "index_paths": len(projections), "compared": sum(totals.values()),
            "groups": groups, "counts": dict(totals), "held": holds,
            "original_qualification_granted": False, "production_activation": False}


def status(result):
    if result["counts"].get("unexpected"):
        return 2
    return 3 if result["held"] else 0


if __name__ == "__main__":
    try:
        output = diagnose()
    except (OSError, ValueError, KeyError, TypeError):
        print(json.dumps({"status": "input_unavailable_or_changed",
                          "original_qualification_granted": False}))
        raise SystemExit(2)
    print(json.dumps(output, sort_keys=True, indent=2))
    raise SystemExit(status(output))
