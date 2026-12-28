"""Write a diagnostic inventory after the frozen PoN evidence gate has failed."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

PUBLIC_INDEX = "docs/security/public-evidence-redaction-20261224-r004.json"
RESULT = "pon-evidence-input-failure.json"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def public_rows(root):
    """Public projection metadata can explain differences, never waive them."""
    index = (root / PUBLIC_INDEX).read_bytes()
    batches = json.loads(index)["batches"]
    rows = {}
    for batch in batches:
        name = batch["path"]
        if not re.fullmatch(r"docs/security/public-evidence-redaction-20261224-r004-batch-[0-9]{3}\.json", name):
            raise ValueError("unrecognized batch name")
        content = (root / name).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
        entries = json.loads(content)["paths"]
        if blob != batch["blob"] or len(entries) != batch["paths"]:
            raise ValueError("batch identity")
        for row in entries:
            path = row["path"]
            if path.startswith("evidence/pon-v1/"):
                if path in rows:
                    raise ValueError("ambiguous projection entry")
                rows[path] = (row["source_sha256"], row["redacted_sha256"])
    return rows, sha256(index)


def inventory(root):
    folder = (root / "evidence/pon-v1").resolve()
    manifest = (folder / "manifest.json").read_bytes()
    files = json.loads(manifest)["files"]
    try:
        mapping, index_digest = public_rows(root)
    except (OSError, ValueError, KeyError, TypeError):
        mapping, index_digest = {}, None
    failures = []
    exact = 0
    for name, expected in sorted(files.items()):
        path = (folder / name).resolve()
        if not path.is_relative_to(folder):
            raise ValueError("invalid evidence location")
        try:
            observed = sha256(path.read_bytes())
        except OSError:
            observed = None
        if observed is not None and expected == observed:
            exact += 1
            continue
        if observed is None:
            reason = "unavailable"
        elif mapping.get("evidence/pon-v1/" + name) == (expected, observed):
            reason = "declared_public_derivative"
        else:
            reason = "unexplained_difference"
        failures.append({"path": name, "expected_sha256": expected,
                         "observed_sha256": observed, "reason": reason})
    return {
        "schema": "pon-evidence-file-diagnostics-v1",
        "scope": "manifest file bytes only, after original validation failed",
        "acceptance_granted": False,
        "manifest_sha256": sha256(manifest),
        "public_index_sha256": index_digest,
        "declared_files": len(files),
        "matching_files": exact,
        "differences": failures,
    }


def retain_failure(root):
    destination = os.environ.get("TRNM_CI_RECEIPT_DIR")
    if not destination:
        return
    report = inventory(root)
    rev, tree = subprocess.check_output(
        ["git", "rev-parse", "HEAD", "HEAD^{tree}"], cwd=root, text=True
    ).splitlines()
    report.update(commit=rev, tree=tree)
    path = Path(destination) / RESULT
    # The normal CI preflight has already created this directory.
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write("\n")
