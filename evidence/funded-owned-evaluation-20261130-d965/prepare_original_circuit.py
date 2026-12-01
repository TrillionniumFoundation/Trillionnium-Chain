#!/usr/bin/env python3
"""Restore the original published Circuit materials for a fresh native fee run.

This copies independently pinned original bytes. It does not train, refit,
relabel a different model family, run a forward, or authenticate a real user.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[2]
CAPTURE = ROOT / "evidence/cell-circuit-funded-evaluation-20261123"
PRODUCER = "e088eb8cded407557b7b22abbe4f7fabe72ef4a4"
RAW = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/" + PRODUCER + "/"
ARCHIVE_PATH = "qualification/cell-cross-user-circuit-20261123/CIRCUIT_FIXTURE.zip"
ARCHIVE_SHA256 = "9ca95174be3f7e24e55164cfc41df15c26a6d17f91357af8ae6d37f986d29aa6"
SOURCE_SHA256 = "3a7dcbb3dca4618fb8f1462dac2a9dc524e0356d987ec3426ca62625260223b6"
PINS = {
    "freeze": "269d9ef760fec2feb1c75cd0b08ebfd3dc77e302a148929568c500861de0cdad",
    "request": "7d60577d12d49a10a6896cdef6c9762f7dd40e8d831cdeaf0597c3d626d50276",
    "candidate": "32ee053d020918d0a694c8b9a3a3bcaec3dfd93eed5bb7f98e0b33e46352dac4",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def relative(name):
    require(type(name) is str and "\\" not in name and "\0" not in name, "unsafe material path")
    path = PurePosixPath(name)
    require(not path.is_absolute() and ".." not in path.parts and bool(path.parts)
            and path.as_posix() == name.rstrip("/"), "noncanonical material path")
    return path


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def fetch(url, limit):
    request = urllib.request.Request(url, headers={"User-Agent": "chain-funded-original-circuit-v1"})
    with urllib.request.urlopen(request, timeout=30) as response:
        require(response.status == 200, "source download failed")
        raw = response.read(limit + 1)
    require(len(raw) <= limit, "source response exceeds bound")
    return raw


def prepare(out, archive_path=None):
    require(out.is_absolute() and not out.exists(), "fresh absolute output directory required")
    out.mkdir(mode=0o700)
    original_listing = (CAPTURE / "SOURCE.json").read_bytes()
    require(sha(original_listing) == SOURCE_SHA256, "original source listing differs")
    listing = json.loads(original_listing)
    require(type(listing) is list and len(listing) == 124, "original source count differs")
    names = [item["path"] for item in listing]
    require(len(set(names)) == len(names), "duplicate original source")
    raw = archive_path.read_bytes() if archive_path is not None else fetch(RAW + ARCHIVE_PATH, 77199)
    require(len(raw) == 77199 and sha(raw) == ARCHIVE_SHA256, "original Circuit archive differs")
    save(out / "CIRCUIT_FIXTURE.zip", raw)
    entries = []
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        require(len(members) == 72 and sum(item.file_size for item in members) < 32 * 1024 * 1024,
                "original archive shape differs")
        normalized = set()
        for item in members:
            path = relative(item.filename)
            require(str(path) not in normalized and not stat.S_ISLNK(item.external_attr >> 16),
                    "duplicate or linked archive member")
            normalized.add(str(path))
            require(not item.is_dir(), "unexpected directory-only archive member")
            content = archive.read(item)
            save(out.joinpath(*path.parts), content)
            entries.append({"path": item.filename, "bytes": len(content), "sha256": sha(content)})
    materials = out / "fixture"
    frozen_raw = (materials / "FROZEN.json").read_bytes()
    request_raw = (materials / "paired.json").read_bytes()
    frozen, request = json.loads(frozen_raw), json.loads(request_raw)
    original_admission = json.loads((CAPTURE / "ADMISSION.json").read_bytes())
    require(sha(frozen_raw) == original_admission["freeze_file_sha256"]
            and sha(request_raw) == original_admission["request_file_sha256"], "original input bytes differ")
    require({"freeze": sha(canonical(frozen)), "request": sha(canonical(request)),
             "candidate": sha(canonical(request["candidate"]))} == PINS, "original canonical model pins differ")
    for key in ("parent", "candidate", "retention", "timeout_seconds"):
        require(frozen[key] == request[key], "original frozen contract differs")
    model_pins = {}
    for arm in ("parent", "candidate"):
        for model in frozen[arm]["models"].values():
            for item in model["files"]:
                path = relative(item["path"])
                observed = (materials.joinpath(*path.parts)).read_bytes()
                require(len(observed) == item["bytes"] and sha(observed) == item["sha256"],
                        "original model bytes differ")
                prior = model_pins.setdefault(str(path), dict(bytes=len(observed), sha256=sha(observed)))
                require(prior == dict(bytes=len(observed), sha256=sha(observed)), "conflicting model pin")
    source = out / "hepta-source"

    def acquire(item):
        path = relative(item["path"])
        require(path.suffix == ".py", "original source is not Python")
        content = fetch(RAW + "scripts/cell_experiments/" + str(path), 2 * 1024 * 1024)
        require(sha(content) == item["sha256"], "published evaluator source differs: " + str(path))
        save(source.joinpath("scripts/cell_experiments", *path.parts), content)
        return dict(path=str(path), bytes=len(content), sha256=sha(content))

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        sources = list(pool.map(acquire, listing))
    require(sum(item["bytes"] for item in sources) < 16 * 1024 * 1024, "source set exceeds bound")
    save(out / "SOURCE.json", original_listing)
    result = dict(schema="trnm-original-circuit-restoration-v1", producer_commit=PRODUCER,
                  archive_url=RAW + ARCHIVE_PATH, archive_sha256=ARCHIVE_SHA256,
                  archive_bytes=len(raw), material_files=entries, model_files=model_pins,
                  source_listing_sha256=SOURCE_SHA256, source_files=sources,
                  materials=str(materials), hepta_source=str(source), pins=PINS,
                  new_training_executed=False, new_model_forward_executed=False,
                  cross_user_authentication_verified=False, production_activation=False)
    save(out / "RESTORATION.json", json.dumps(result, sort_keys=True, indent=2).encode() + b"\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    result = prepare(args.output, args.archive)
    print(json.dumps({key: result[key] for key in
                      ("schema", "producer_commit", "archive_sha256", "materials", "hepta_source", "pins")},
                     sort_keys=True))


if __name__ == "__main__":
    main()
