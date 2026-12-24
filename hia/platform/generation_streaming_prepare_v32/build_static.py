"""Build two verified HIA objects into the consumer's statically linked archive."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.tools.toolchain import build_native, compose_source, pinned_toolchain


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def run(argv):
    result = subprocess.run(argv, capture_output=True, timeout=60, check=False)
    if result.returncode:
        raise RuntimeError(f"Native archive command failed: {argv!r}: {result.stderr!r}")
    return result.stdout


def public_symbols(path):
    rows = run(["nm", "-g", "--defined-only", "--format=posix", str(path)]).decode().splitlines()
    result = []
    for row in rows:
        fields = row.split()
        if len(fields) != 4 or fields[1] != "T":
            raise ValueError("Unexpected native object public symbol")
        result.append(fields[0])
    if len(result) != len(set(result)):
        raise ValueError("Duplicate native object public symbol")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), required=True)
    args = parser.parse_args()
    output = args.output.resolve(strict=True)
    pinned_toolchain()
    kwargs = {}
    if args.backend == "selfhost":
        kwargs = {"compiler": os.environ["TRNM_HIA_PREPARE_COMPILER"],
                  "compiler_sha256": os.environ["TRNM_HIA_PREPARE_COMPILER_SHA256"]}
    captured = {Path(__file__).resolve(): Path(__file__).read_bytes()}
    for name in ("fold", "prepare"):
        _, rows = compose_source(HERE / (name + ".hepta"))
        for path, raw in rows:
            if path in captured and captured[path] != raw:
                raise ValueError("Native source capture changed between components")
            captured[path] = raw
    receipts = {}
    native_objects = []
    for name in ("fold", "prepare"):
        raw_path, final_path = output / (name + "-raw.o"), output / (name + ".o")
        for path in (raw_path, final_path):
            if path.exists():
                path.unlink()
        receipt, _ = build_native(HERE / (name + ".hepta"), raw_path, kind="object",
                                  byte_exports=("f0",), backend=args.backend, **kwargs)
        exported = public_symbols(raw_path)
        if "f0" not in exported:
            raise ValueError("Native object omitted its byte ABI")
        public = "trnm_g32_" + name + "_step"
        command = ["objcopy", "--redefine-sym=f0=" + public]
        command += ["--localize-symbol=" + symbol for symbol in exported if symbol != "f0"]
        command += [str(raw_path), str(final_path)]
        run(command)
        if public_symbols(final_path) != [public]:
            raise ValueError("Static native consumer export surface differs")
        receipts[name] = {"compiler_receipt": receipt, "normalization_argv": command,
                          "raw_sha256": sha(raw_path.read_bytes()),
                          "object_sha256": sha(final_path.read_bytes()), "public": public}
        native_objects.append(final_path)
    archive = output / "libtrnm_generation_prepare_v32.a"
    if archive.exists():
        archive.unlink()
    command = ["ar", "rcsD", str(archive), *(str(path) for path in native_objects)]
    run(command)
    for path, raw in captured.items():
        if path.is_symlink() or path.read_bytes() != raw:
            raise ValueError("Static prepare source interval changed")
    receipt = {"schema": "trnm.hia.generation-streaming-prepare-static.v32",
               "status": "NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED", "backend": args.backend,
               "objects": receipts, "archive_sha256": sha(archive.read_bytes()), "archive_argv": command,
               "source_sha256": {path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in captured.items()},
               "sqlite_objects_in_archive": 0, "production_activation": False}
    (output / "v32-native-build.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": receipt["status"], "archive_sha256": receipt["archive_sha256"],
                      "source_count": len(captured), "backend": args.backend}, sort_keys=True))


if __name__ == "__main__":
    main()
