"""Decode the fixed KTH roster only after both model selections are sealed."""
from __future__ import annotations

import argparse
import binascii
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

import numpy as np
from PIL import Image, __version__ as pillow_version


CATEGORIES = ("boxing", "handclapping", "handwaving", "jogging", "running", "walking")
SUBJECTS = ("02", "03", "05", "06", "07", "08")
SELECTION_SHA256 = "fb4d267492675532c7ce6aa3490b2ed8efd8c6c924fd5e4b20208c746f4c7b22"
PLAN_SHA256 = "e2cd8d3dfe4e37844715000496b3e7ca19d60f9bc775b57e289c0fa50ef87871"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def record(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(raw)
    path.chmod(0o600)
    return {"bytes": len(raw), "sha256": sha(raw)}


def now():
    return datetime.now(timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acquisition-root", type=Path, required=True)
    parser.add_argument("--seal", type=Path, required=True)
    parser.add_argument("--selection-result", type=Path, required=True)
    parser.add_argument("--seal-sha256", required=True)
    parser.add_argument("--ffmpeg", required=True)
    parser.add_argument("--ffprobe", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    started = time.perf_counter()
    root = args.acquisition_root.resolve(strict=True)
    selection_raw = (root / "SELECTION.json").read_bytes()
    plan_raw = (root / "CAPTURE_PLAN.json").read_bytes()
    download_raw = (root / "DOWNLOAD_RESUME_RESULT.json").read_bytes()
    seal_raw = args.seal.read_bytes()
    result_raw = args.selection_result.read_bytes()
    seal, result = json.loads(seal_raw), json.loads(result_raw)
    selection, plan, download = map(json.loads, (selection_raw, plan_raw, download_raw))
    if (sha(selection_raw) != SELECTION_SHA256 or sha(plan_raw) != PLAN_SHA256 or
            plan["selection_sha256"] != SELECTION_SHA256 or
            download["plan_sha256"] != PLAN_SHA256 or download["completed"] is not True or
            download["pixels_decoded"] is not False or
            download["selected_members_replaced"] is not False):
        raise ValueError("frozen acquisition identity changed or incomplete")
    if (sha(seal_raw) != args.seal_sha256 or sha(seal_raw) != result["seal"]["sha256"] or
            seal["external_pixels_decoded"] is not False or
            seal["all_edits_and_selection_complete"] is not True or
            result["external_source_evaluated"] is not False or
            sorted(row["seed"] for row in result["edits"]) != [2993, 2995] or
            sorted(row["seed"] for row in seal["selections"]) != [2993, 2995]):
        raise ValueError("both seed selections must be complete and sealed before decoding")
    expected = {(category, subject) for category in CATEGORIES for subject in SUBJECTS}
    if ({(row["category"], row["subject"]) for row in plan["members"]} != expected or
            len(plan["members"]) != 36 or len(download["results"]) != 36):
        raise ValueError("external roster changed")
    downloads = {row["name"]: row for row in download["results"]}
    members = {(row["category"], row["subject"]): row for row in plan["members"]}
    if len(downloads) != 36 or not all(row["success"] for row in downloads.values()):
        raise ValueError("missing or duplicate acquisition receipt")
    # All original AVI bytes are verified without decoding, before any ffmpeg process.
    for row in plan["members"]:
        path = root / "download-resume-02" / row["name"]
        raw = path.read_bytes()
        got = downloads[row["name"]]
        if (len(raw) != row["uncompressed_bytes"] or len(raw) != got["bytes"] or
                sha(raw) != got["sha256"] or binascii.crc32(raw) & 0xffffffff != row["crc32"]):
            raise ValueError("original AVI changed: " + row["name"])
    output = args.output.resolve()
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    began_at = now()
    begin = {"schema": "hepta.kth-blind-decode-start.v1", "started_at": began_at,
             "selection_seal_sha256": sha(seal_raw), "selection_result_sha256": sha(result_raw),
             "acquisition_plan_sha256": sha(plan_raw), "download_receipt_sha256": sha(download_raw),
             "both_selections_complete_before_first_decoder_launch": True,
             "source_sha256": sha(Path(__file__).read_bytes())}
    record(output / "DECODE_START.json", begin)
    files, captures = {}, []
    try:
        for category in CATEGORIES:
            frames = []
            for subject in SUBJECTS:
                row = members[(category, subject)]
                path = root / "download-resume-02" / row["name"]
                probe = subprocess.run([args.ffprobe, "-v", "error", "-show_streams", "-of", "json", str(path)],
                                       capture_output=True, check=True, timeout=30)
                streams = json.loads(probe.stdout)["streams"]
                if (len(streams) != 1 or streams[0]["codec_type"] != "video" or
                        (streams[0]["width"], streams[0]["height"]) != (160, 120)):
                    raise ValueError("expected exactly one 160x120 video stream and no audio")
                decoded = subprocess.run([args.ffmpeg, "-v", "error", "-nostdin", "-threads", "1",
                    "-i", str(path), "-map", "0:v:0", "-an", "-frames:v", "24", "-vsync", "0",
                    "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"],
                    capture_output=True, check=True, timeout=60)
                if len(decoded.stdout) != 24 * 160 * 120 * 3:
                    raise ValueError("capture does not produce exactly 24 RGB frames")
                original = np.frombuffer(decoded.stdout, dtype=np.uint8).reshape(24, 120, 160, 3)
                resized = np.stack([np.asarray(Image.fromarray(frame).resize((32, 32), Image.Resampling.BILINEAR))
                                    for frame in original])
                if resized.dtype != np.uint8 or resized.shape != (24, 32, 32, 3):
                    raise ValueError("unexpected resized frame identity")
                frames.append(resized)
                captures.append({"name": row["name"], "category": category, "subject": subject,
                    "scenario": "d1", "source_url": row["url"], "archive_etag": row["etag"],
                    "avi_sha256": downloads[row["name"]]["sha256"], "avi_crc32": row["crc32"],
                    "first24_rgb_sha256": sha(decoded.stdout), "resized_rgb_sha256": sha(resized.tobytes()),
                    "stream": streams[0], "decode_stderr": decoded.stderr.decode("utf-8", errors="replace")})
            name = "kth_" + category + ".npz"
            with (output / name).open("xb") as handle:
                np.savez_compressed(handle, frames=np.stack(frames))
            raw = (output / name).read_bytes()
            files[name] = {"bytes": len(raw), "sha256": sha(raw), "shape": [6, 24, 32, 32, 3], "dtype": "uint8"}
            print(json.dumps({"decoded_category": category, "captures": 6, **files[name]}), flush=True)
        version = subprocess.run([args.ffmpeg, "-version"], text=True, capture_output=True, check=True, timeout=15)
        manifest = {"schema": "hepta.kth-blind-external-frames.v1", "categories": list(CATEGORIES),
            "subjects": list(SUBJECTS), "scenario": "d1", "files": files, "captures": captures,
            "selection_seal_sha256": sha(seal_raw), "selection_result_sha256": sha(result_raw),
            "prepixel_selection_sha256": SELECTION_SHA256, "capture_plan_sha256": PLAN_SHA256,
            "download_receipt_sha256": sha(download_raw), "decode_start": begin,
            "original_selection": selection, "models_evaluated": False, "source_members_replaced": False,
            "model_or_hyperparameter_changes_during_decode": False,
            "finished_at": now(), "seconds": time.perf_counter() - started,
            "environment": {"ffmpeg": version.stdout.splitlines()[0], "numpy": np.__version__, "pillow": pillow_version}}
        identity = record(output / "EXTERNAL_DATA_MANIFEST.json", manifest)
        print(json.dumps({"complete": True, "captures": len(captures), "manifest": identity}), flush=True)
    except Exception as error:
        record(output / "DECODE_FAILURE.json", {"at": now(), "error": type(error).__name__ + ": " + str(error),
                "complete_captures": len(captures), "source_members_replaced": False})
        raise


if __name__ == "__main__":
    main()
