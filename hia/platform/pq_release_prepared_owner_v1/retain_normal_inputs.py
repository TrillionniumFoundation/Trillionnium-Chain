"""Retain only fixed normal signed inputs and independent original API outputs.

No archived program is executed. Files are read by exact member name; archives
are never extracted into a source tree or used to overwrite existing files.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[3]
ANCHOR = "d7624f818394c5d365f5d610dbd125396aa3cf7d"
ARCHIVES = {
    "runtime": ("hia/qualification/pq-release-bundle-v1/runtime-acc7/complete-native-and-normal.tar.gz",
                "3de6d056bfdef0c8f03ccc8e2bbcf645f0b125a501b0f4a64f1f99149fa20c35"),
    "original": ("hia/qualification/pq-release-bundle-v1/original-api-acc7/complete-observations.tar.gz",
                 "d4dcec6735b0dcde90b75902c66f6067e5fc1db7fc5c49b88483e70ac736c9b9"),
}
MEMBERS = {
    "runtime": [("observations/corpus.json", "corpus.json",
                 "f263391e60acb90719218f478fb072927274bf1d7a3a80e2e80ac83ce61a71b3")],
    "original": [
        ("original/observe-checkpoint/observations.json", "original/observations.json",
         "448b3bf8fa8f47b6f7917cfa3277eac605b6753286d7d0f002bcd7b84e548c82"),
        ("original/observe-checkpoint/result.json", "original/receipt.json",
         "f01c94e015a2fd570def2e19561ec4afcf14dab5562b055f6de372b0aff8e158"),
    ],
}


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def retain(output):
    output = Path(output).absolute()
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "trnm.pq-prepared-owner-normal-inputs.v1", "anchor": ANCHOR,
              "archived_code_executed": False, "archives": {}, "files": {}}
    for key, (path, expected) in ARCHIVES.items():
        raw = subprocess.run(["git", "-C", str(ROOT), "cat-file", "blob", ANCHOR + ":" + path],
                             capture_output=True, check=True, timeout=60).stdout
        if digest(raw)["sha256"] != expected:
            raise ValueError("Retained normal archive differs: " + path)
        report["archives"][path] = digest(raw)
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
            for name, target, checksum in MEMBERS[key]:
                member = archive.getmember(name)
                if not member.isfile():
                    raise ValueError("Normal evidence member is not a regular file")
                data = archive.extractfile(member).read()
                if digest(data)["sha256"] != checksum:
                    raise ValueError("Retained normal member differs: " + name)
                destination = output / target
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as stream:
                    stream.write(data)
                report["files"][target] = {"member": name, **digest(data)}
    (output / "input-receipt.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    report = retain(parser.parse_args().output)
    print(json.dumps({"status": "NORMAL_DATA_RETAINED", "files": report["files"]}, sort_keys=True))


if __name__ == "__main__":
    main()
