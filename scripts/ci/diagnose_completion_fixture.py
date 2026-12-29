"""Re-export the fixed public learning fixture in memory and keep its origin on hold.

The private comparison, if requested, is a separate byte count. Run on the
custodian machine with a stable read-only snapshot outside the public tree.
No input is copied, no output files are produced, and no tests are replaced.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import check_original_receipt_bytes as originals
import diagnose_public_receipts as public
from check_invariant_evidence import require, safe

sys.path.insert(0, str(public.ROOT / "scripts"))
import capture_cell_learning_completion as collector  # noqa: E402

BASE = "evidence/cell-learning-completion-20261108/native-readbacks/"
LOG = BASE + "native.stdout"
MANIFEST = BASE + "fixture-manifest.json"
PIN = "20494674f908eb9b2565a561b5a5567abb5666b6fdfa450f8e89daf02dec31e7"


def replay(root=public.ROOT):
    summary = public.pinned(root, public.SUMMARY, public.SUMMARY_PIN)
    entry = public.records(root, summary)[LOG]
    manifest = public.pinned(root, MANIFEST, PIN)
    data = safe(root, LOG).read_bytes()
    original, visible = manifest["source_log_sha256"], sha256(data).hexdigest()
    require(public.classify(original, visible, entry) == "public_only", "projection identity")
    files, derived = collector.capture(data, manifest["native_source"])
    declared = {name for item in manifest["exports"].values() for name in item["files"]}
    require(len(declared) == 30 and set(files) == declared | {"native.stdout", "fixture-manifest.json"},
            "export roster")
    for name in sorted(declared):
        require(safe(root, BASE+name).read_bytes() == files[name], "fixture output differs")
    shifts = Counter()
    # Compare by tagged phase and kind. Two phases can share checkpoint bytes.
    for phase, item in derived["exports"].items():
        for kind, got in item["captures"].items():
            want = manifest["exports"][phase]["captures"][kind]
            shifts[got["byte_offset"] - want["byte_offset"]] += 1
            require(got["byte_length"] == want["byte_length"], "capture length")
            # Compare everything except the two explicitly reported metadata changes.
            got["byte_offset"] = want["byte_offset"]
    require(sum(shifts.values()) == 10 and derived["source_log_sha256"] == visible,
            "capture record")
    derived["source_log_sha256"] = original
    require(derived == manifest, "other manifest differences")
    return {"scope": "public-learning-completion-20261108", "derived_files_equal": len(declared),
            "phase_count": len(manifest["exports"]), "capture_count": sum(shifts.values()),
            "public_minus_original_offsets": dict(sorted(shifts.items())),
            "public_log_is_original": False, "original_offsets_verified": False,
            "native_execution_repeated": False, "production_activation": False,
            "qualification": "HOLD_NO_GO"}, {LOG: (original, visible)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    args = parser.parse_args()
    try:
        result, pair = replay()
        if args.snapshot is not None:
            result["separate_custodian_comparison"] = originals.measure(args.snapshot, pair)
    except (KeyError, OSError, TypeError, ValueError, AttributeError, AssertionError):
        print(json.dumps({"comparison_complete": False, "qualification": "HOLD_NO_GO"}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 3  # The public log is a derivative regardless of a separate local match.


if __name__ == "__main__":
    raise SystemExit(main())
