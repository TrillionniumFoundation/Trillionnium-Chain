"""Declare existing private inputs without embedding any bytes in public code."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def identity(path):
    if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("input must be a regular non-symlink file: " + path.name)
    if path.stat().st_mode & 0o077:
        raise ValueError("private input must have mode 0600 or stricter: " + path.name)
    raw = path.read_bytes()
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("input exceeds the CPU600 per-file bound")
    return {"name": path.name, "path": str(path), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("select", "evaluate"))
    parser.add_argument("--private-inputs", type=Path, required=True)
    parser.add_argument("--request-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", args.request_id):
        raise ValueError("invalid HeptaRuntime request ID")
    os.umask(0o077)
    root = args.private_inputs.absolute()
    if root.resolve(strict=True) != root or not root.is_dir():
        raise ValueError("private input directory must be absolute without symlink components")
    names = [f"{kind}_{seed}.zip" for kind in ("hcsn", "mlp") for seed in (2993, 2995)]
    if args.mode == "select":
        names += ["DATA_MANIFEST.json", "train.npz", "validation.npz"]
        license_name = "DAVIS-NC4-private-research-and-user-models"
    else:
        names += ["selected_hcsn_2993.pt", "selected_hcsn_2995.pt", "SELECTION_RESULT.json", "SEALED_MODELS.json",
                  "EXTERNAL_DATA_MANIFEST.json"]
        names += ["kth_" + category + ".npz" for category in
                  ("boxing", "handclapping", "handwaving", "jogging", "running", "walking")]
        license_name = "KTH-noncommercial-research-and-user-models"
    rows = [identity(root / name) for name in sorted(names)]
    task_path = root / "TASK_INPUT_MANIFEST.json"
    with task_path.open("xb") as handle:
        handle.write(encoded({"schema": "hepta.hcsn-head-scientific-inputs.v1", "files": rows}))
    rows.append(identity(task_path))
    total = sum(row["bytes"] for row in rows)
    if len(rows) > 16 or total > 8 * 1024 * 1024:
        raise ValueError("private inputs exceed CPU600 file-count or total-byte limits")
    manifest = {"schema": "hepta-private-input-manifest-v1", "owning_task": args.request_id,
                "is_private": True, "license_name": license_name, "files": rows, "total_bytes": total}
    raw = encoded(manifest)
    with args.output.open("xb") as handle:
        handle.write(raw)
    print(json.dumps({"files": len(rows), "total_bytes": total, "manifest_sha256": hashlib.sha256(raw).hexdigest()}))


if __name__ == "__main__":
    main()
