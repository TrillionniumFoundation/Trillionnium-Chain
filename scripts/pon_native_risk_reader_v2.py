#!/usr/bin/env python3
"""Versioned bounded-input adapter for the frozen PNRL1 business reader.

Only this explicit entry uses the strengthened bank/run-file boundary. Historical
formal files and legacy imports stay unchanged. Source pins identify these listed
inputs; they do not attest host execution or complete build/runtime closure.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import stat
import sys
import types

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "pon-native-risk-reader-v2"
SOURCE_PINS = {
    "formal/pon-nakamoto-v1/bounded_process.py": "16fa98206e75db5e925a31508e889df9d1968c32f518554f52c2a0711047b356",
    "formal/pon-nakamoto-v1/native_execution_certificate.py": "8ee16a5e0378ba97a5a1bd45085f5b94aff2005d0a67cae7318342f556183033",
    "formal/pon-nakamoto-v1/native_owner_journal.py": "9a8a3eae2615d4c84194d58578897849ac3f0714408a98184a18365dabe34338",
    "formal/pon-nakamoto-v1/native_owner_score_bridge.py": "a249eb26e1d6144e83d20a7fcc93a31af85da66d495102a04c26e251a79b7bb0",
    "formal/pon-nakamoto-v1/native_risk_ledger.py": "2444750cf32a584b48b1a8f6c9afc1849d643b9ca1dadbd2a48076f68ae4bd4d",
    "scripts/ci/pq_source_reader.py": "b3eb3f23b42c012dc1a5a07daa479db5e2982b2a20006f047552c9f13e1a65cb"
}


def _checked_helper(root: Path):
    prior = sys.path[:]
    try:
        sys.path.insert(0, str(root / "scripts/ci"))
        helper = importlib.import_module("pq_source_reader")
    finally:
        sys.path[:] = prior
    if Path(helper.__file__).resolve() != (root / "scripts/ci/pq_source_reader.py").resolve():
        raise ValueError("R_V2_HELPER_ORIGIN")
    return helper


_helper = _checked_helper(ROOT)
SourceReadError, read_regular = _helper.SourceReadError, _helper.read_regular


def verify_sources(root: Path = ROOT) -> dict[str, bytes]:
    """Refuse changed listed sources; never update pins from caller input."""
    sources = {}
    for path, digest in SOURCE_PINS.items():
        data = read_regular(root, path, 2 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("R_V2_SOURCE_PIN:" + path)
        sources[path] = data
    return sources


def _load_business(root: Path):
    sources = verify_sources(root)
    path = root / "formal/pon-nakamoto-v1/native_risk_ledger.py"
    business = types.ModuleType("_pon_risk_reader_v2_private_business")
    business.__file__ = str(path)
    prior = sys.path[:]
    try:
        sys.path.insert(0, str(path.parent))
        for name in ("bounded_process", "native_execution_certificate",
                     "native_owner_score_bridge", "native_owner_journal"):
            dependency = importlib.import_module(name)
            if Path(dependency.__file__).resolve() != (path.parent / (name + ".py")).resolve():
                raise ValueError("R_V2_DEPENDENCY_ORIGIN:" + name)
        # Execute the bytes just checked, in a private instance that is never
        # installed as sys.modules["native_risk_ledger"]. No legacy module object
        # or historical source file is patched.
        exec(compile(sources["formal/pon-nakamoto-v1/native_risk_ledger.py"],
                     str(path), "exec"), business.__dict__)
    finally:
        sys.path[:] = prior
    return business


_business = _load_business(ROOT)
CertificateError = _business.CertificateError
canonical, require, strict_json = _business.canonical, _business.require, _business.strict_json
fields, hx, uint = _business.fields, _business.hx, _business.uint
MAGIC, DOMAIN = _business.MAGIC, _business.DOMAIN
MAX_RECORDS, MAX_BYTES, MAX_FRAME = _business.MAX_RECORDS, _business.MAX_BYTES, _business.MAX_FRAME
MAX_DENOMINATOR = _business.MAX_DENOMINATOR
read_native_frames = _business.read_native_frames


def _read_input(path: Path, ceiling: int, file_code: str, length_code: str) -> bytes:
    """Read a bounded regular file without following or blocking on a raced entry.

    The shared descriptor reader binds the leaf and every parent directory.
    These additional before/after checks retain this reader's one-link rule.
    They do not authenticate custody or create an atomic multi-file snapshot.
    """
    path = Path(path).absolute()
    try:
        before = path.lstat()
        require(stat.S_ISREG(before.st_mode), file_code)
        require(before.st_nlink == 1 and 0 <= before.st_size <= ceiling, length_code)
        data = read_regular(path.parent, path.name, ceiling)
        after = path.lstat()
    except (SourceReadError, OSError) as error:
        raise CertificateError(file_code) from error
    identity = lambda metadata: (
        metadata.st_dev, metadata.st_ino, metadata.st_mode, metadata.st_nlink,
        metadata.st_size, metadata.st_mtime_ns, metadata.st_ctime_ns,
    )
    require(identity(before) == identity(after) and len(data) == before.st_size,
            file_code)
    return data


def _read_snapshot(path: Path) -> tuple[list[dict], str]:
    """Return parsed records and the digest of those exact same bounded bytes."""
    data = _read_input(path, MAX_BYTES, "R_FILE", "R_FILE_LENGTH")
    require(len(data) >= 8 and data[:8] == MAGIC, "R_MAGIC_OR_LENGTH")
    records, previous, position = [], "00" * 32, 8
    while position < len(data):
        require(len(records) < MAX_RECORDS, "R_RECORD_LIMIT")
        require(position + 4 <= len(data), "R_TORN_TAIL")
        size = int.from_bytes(data[position:position + 4], "big")
        require(1 <= size <= MAX_FRAME, "R_FRAME_LENGTH")
        end = position + 4 + size + 32
        require(end <= len(data), "R_TORN_TAIL")
        raw = data[position + 4:position + 4 + size]
        digest = hashlib.sha256(DOMAIN + raw).hexdigest()
        require(data[end - 32:end].hex() == digest, "R_FRAME_HASH")
        frame = strict_json(raw.decode("utf-8"))
        fields(frame, {"sequence", "previous_hash", "payload"}, "R_FRAME_FIELDS")
        require(uint(frame["sequence"], "R_SEQUENCE") == len(records)
                and frame["previous_hash"] == previous and type(frame["payload"]) is dict, "R_CHAIN")
        records.append({**frame, "record_hash": digest})
        previous, position = digest, end
    require(bool(records), "R_EMPTY_BANK")
    return records, hashlib.sha256(data).hexdigest()


# Explicit instance-local dependency injection. The indirection also lets the
# unchanged reader regressions observe snapshot changes without touching legacy
# imports. All original business predicates and report fields remain in force.
_business._read_snapshot = lambda path: _read_snapshot(path)


def read_frames(path: Path) -> list[dict]:
    return _read_snapshot(path)[0]


def read_risk_ledger(directory: Path, native_directory: Path,
                     expected_checkpoint: dict | None = None,
                     expected_native_checkpoint: dict | None = None) -> dict:
    return _business.read_risk_ledger(
        directory, native_directory,
        expected_checkpoint=expected_checkpoint,
        expected_native_checkpoint=expected_native_checkpoint,
    )


def read_run(path: Path) -> dict:
    path = Path(path)
    value = strict_json(_read_input(path, MAX_BYTES, "R_RUN_FILE",
                                    "R_RUN_FILE_LENGTH").decode("utf-8"))
    require(type(value) is dict, "R_RUN_OBJECT")
    require(value.get("schema") == "pon-native-risk-ledger-run-v1", "R_RUN_SCHEMA")
    for flag in ("actual_probability_law_authenticated", "native_conditional_risk_certified"):
        require(value.get(flag) is False, "R_RUN_ESCALATION")
    require(value.get("global_failure_probability") is None, "R_RUN_ESCALATION")
    bank_relative, native_relative = value.get("bank_directory"), value.get("native_directory")
    for relative in (bank_relative, native_relative):
        require(type(relative) is str and not Path(relative).is_absolute()
                and ".." not in Path(relative).parts, "R_RUN_PATH")
    # Run manifests bind both histories. None remains supported by the general
    # read_risk_ledger API, but must not disable a manifest's checkpoint binding.
    bank_pin, native_pin = value.get("bank_checkpoint"), value.get("native_checkpoint")
    require(type(bank_pin) is dict and type(native_pin) is dict, "R_RUN_CHECKPOINT")
    status = value.get("final_status")
    require(type(status) is dict, "R_RUN_STATUS_OBJECT")
    # JSON booleans and floats compare equal to integers in Python. Validate
    # exact bounded integer types before checking or reading either history.
    spent = uint(status.get("spent_units"), "R_RUN_STATUS_SPENT", MAX_DENOMINATOR)
    starts = uint(status.get("starts_registered"), "R_RUN_STATUS_STARTS", MAX_RECORDS)
    checked = read_risk_ledger(path.parent / bank_relative, path.parent / native_relative,
                              expected_checkpoint=bank_pin,
                              expected_native_checkpoint=native_pin)
    require(checked["spent_units"] == spent and checked["starts_registered"] == starts,
            "R_RUN_STATUS")
    return checked


def inspect_run(path: Path) -> dict:
    return {"schema": SCHEMA, "reader_source_pins": dict(SOURCE_PINS),
            "scope": "bounded-bank-and-run-inputs-with-frozen-business-semantics",
            "historical_cli_modified": False,
            "native_execution_performed": False,
            "qualification": "HOLD_NO_GO",
            "risk_ledger": read_run(path)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True,
                        help="new V2 report path; an existing file is never overwritten")
    args = parser.parse_args(argv)
    try:
        report = inspect_run(args.run)
        with args.output.open("x", encoding="utf-8") as out:
            json.dump(report, out, sort_keys=True, indent=2)
            out.write("\n")
        return 0
    except (CertificateError, SourceReadError, OSError, UnicodeError,
            json.JSONDecodeError, ValueError) as error:
        print(json.dumps({"schema": SCHEMA, "check": "REFUSED",
                          "reason": str(error), "qualification": "HOLD_NO_GO"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
