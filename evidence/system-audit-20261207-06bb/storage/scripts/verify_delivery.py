#!/usr/bin/env python3
"""Verify retained bytes and replay three separate offline evidence analyses."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "MANIFEST.json").read_bytes())
    actual = {str(path.relative_to(root)) for path in root.rglob("*") if path.is_file()}
    expected = {entry["path"] for entry in manifest["files"]} | {"MANIFEST.json"}
    assert actual == expected, {"missing": sorted(expected - actual), "extra": sorted(actual - expected)}
    for entry in manifest["files"]:
        path = root / entry["path"]
        data = path.read_bytes()
        assert len(data) == entry["bytes"], str(path)
        assert hashlib.sha256(data).hexdigest() == entry["sha256"], str(path)
    cases = [
        ("first-v1", "budget-and-first-v1", "matched-io.stdout.jsonl",
         "matched-io-receipt.json", "source-snapshot", "matched-io-identity.json",
         "green-source.json", "analyses/first-v1.json", "v1"),
        ("corrected-v1", "corrected-v1", "matched-io-final.stdout.jsonl",
         "matched-io-final-receipt.json", "matched-io-final-source-snapshot",
         "matched-io-final-identity.json", "green-source-final.json",
         "analyses/corrected-v1.json", "v1"),
        ("hol-v2-attempt02", "hol-v2", "hol-matched-io-attempt02.stdout.jsonl",
         "hol-matched-io-attempt02-receipt.json", "hol-final-source-snapshot",
         "hol-matched-io-attempt02-identity.json", "hol-final-source.json",
         "analyses/hol-v2.json", "v2"),
    ]
    results = []
    with tempfile.TemporaryDirectory(prefix="trnm-storage-evidence-") as directory:
        temporary = Path(directory)
        for label, folder, raw, receipt, snapshot, identity, source, previous, version in cases:
            base = root / folder
            output = temporary / (label + ".json")
            argv = [sys.executable, "-B", str(root / "scripts/analyze_matched_io.py"),
                    str(base / raw), str(base / receipt), str(base / snapshot), str(output),
                    "--schema", "trnm-bep52-matched-io-throughput-owned-" + version,
                    "--identity", str(base / identity), "--source-manifest", str(base / source)]
            result = subprocess.run(argv, capture_output=True, check=True)
            replay = json.loads(output.read_bytes())
            retained = json.loads((root / previous).read_bytes())
            # The first historical analysis uses v1 output metadata. Preserve it;
            # compare the measured summary and substantive checks, not that label.
            for field in ("status", "raw_log_sha256", "observations", "registrations",
                          "source_finals", "summary", "qualification", "scope", "limits"):
                assert replay[field] == retained[field], (label, field)
            assert replay["source_manifest_checked"] is True
            results.append({"campaign": label, "observations": replay["observations"],
                            "status": replay["status"], "source_manifest_checked": True})
        base = root / "hol-v2"
        output = temporary / "negative-controls.json"
        subprocess.run([sys.executable, "-B", str(root / "scripts/check_analysis_negative_controls.py"),
                        str(base / "hol-matched-io-attempt02.stdout.jsonl"),
                        str(base / "hol-matched-io-attempt02-receipt.json"),
                        str(base / "hol-final-source-snapshot"), str(output)],
                       capture_output=True, check=True)
        negatives = json.loads(output.read_bytes())
        assert negatives == json.loads((root / "analyses/hol-v2-negative-controls.json").read_bytes())
    print(json.dumps({"status": "PASS_RETAINED_EVIDENCE_REPLAY", "files": len(manifest["files"]),
                      "campaigns": results, "rejected_controls": len(negatives["controls"]),
                      "native_jobs_started": 0, "qualification": "HOLD_NO_GO"}, indent=2))


if __name__ == "__main__":
    main()
