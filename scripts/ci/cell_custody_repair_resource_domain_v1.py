#!/usr/bin/env python3
"""Independently bind the current custody resource policy domain, not PQ authority."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

import hash_use_contract as old
from pq_source_reader import SourceReadError, read_regular

SCHEMA = "trnm-cell-custody-repair-resource-domain-current-result-v1"
DEFAULT_MANIFEST = "config/pon/hash-use-cell-custody-repair-resources-current-v1.json"
REVIEWED_DECLARATION_SHA256 = "1bde7a61d0a8420d34abcb294bb04c6c302542e04f651b08c2c669252ef9486f"
ORIGINAL_SEMANTICS_SHA256 = "29189f8e96a255472577479d46204b2b403a1f8e27806da6aa616e417ced0b5b"
DOMAIN = b"trnm.cell-custody-repair-resources.v1\0"
VECTOR_SHA256 = "0adedc54aad39613451c818b710807595032f068d9a7a6ec2efd647a45969dc0"
VECTOR_BYTES = 692
MAX_MANIFEST_BYTES = 65536
MAX_SOURCE_BYTES = 2 * 1024 * 1024


class DomainError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise DomainError(message)


def sha(value):
    return hashlib.sha256(value).hexdigest()


def independent_vector():
    """Independent fixed-width Python encoding of the original Rust vector."""
    out = bytearray(DOMAIN)
    out.extend(bytes([11]) * 64)
    out.extend(bytes([12]) * 32)
    out.extend(bytes([13]) * 32)
    out.extend(struct.pack("<QH", 20, 2))
    for resource, capacity in ((1, 100), (2, 50)):
        out.extend(bytes([resource]) * 32)
        out.extend(struct.pack("<Q", capacity))
    out.extend(struct.pack("<H", 2))
    for tag, identities, multiplier, fee in (
        (0, (21, 22, 23, 24), 2, 3),
        (1, (21, 25, 26, 24), 1, 1),
    ):
        out.extend(struct.pack("<HB", 0, tag))
        for identity in identities:
            out.extend(bytes([identity]) * 32)
        out.extend(struct.pack("<H", 2))
        for resource, mult, fixed in ((1, multiplier, fee), (2, 1, 0)):
            out.extend(bytes([resource]) * 32)
            out.extend(struct.pack("<HQ", mult, fixed))
    return bytes(out)


def inspect(root, manifest_path=DEFAULT_MANIFEST):
    root = Path(root)
    try:
        # This separate domain never relabels or replaces the original 19 uses.
        previous = old.inspect(root)
        require(
            previous["contract_satisfied"]
            and previous["source_files_checked"]
            and previous["status"] == "HOLD_NO_GO"
            and previous["declared_use_count"] == 19
            and previous["declared_source_count"] == 31
            and previous["reviewed_semantics_sha256"] == ORIGINAL_SEMANTICS_SHA256,
            "original fixed 19-use semantics/actual source check required",
        )
        raw = read_regular(root, manifest_path, MAX_MANIFEST_BYTES)
        data = old.strict_json(raw)
        require(sha(old.canonical(data)) == REVIEWED_DECLARATION_SHA256,
                "reviewed custody resource domain declaration differs")
        require(data["domain"]["domain_tag_hex"] == DOMAIN.hex()
                and data["domain"]["output_bits"] == 256
                and data["domain"]["truncation"] == "none",
                "custody resource domain or output mapping differs")
        vector = independent_vector()
        require(len(vector) == VECTOR_BYTES and sha(vector) == VECTOR_SHA256
                and data["fixed_vector"]["encoding_bytes"] == VECTOR_BYTES
                and data["fixed_vector"]["sha256"] == VECTOR_SHA256,
                "independent custody resource policy vector differs")
        for path, pin in data["source_files"].items():
            value = read_regular(root, path, MAX_SOURCE_BYTES)
            require(len(value) == pin["bytes"] and sha(value) == pin["sha256"],
                    "reviewed custody resource source bytes differ: " + path)
        return {
            "schema": SCHEMA,
            "status": "HOLD_NO_GO",
            "original_19_use_contract_checked": True,
            "original_19_use_semantics_sha256": ORIGINAL_SEMANTICS_SHA256,
            "source_files_checked": True,
            "declared_source_count": len(data["source_files"]),
            "domain_binding_checked": True,
            "independent_vector_checked": True,
            "vector_encoding_bytes": VECTOR_BYTES,
            "vector_sha256": VECTOR_SHA256,
            "manifest_sha256": sha(raw),
            "reviewed_declaration_sha256": REVIEWED_DECLARATION_SHA256,
            **data["qualification"],
        }
    except (old.ContractError, SourceReadError, OSError, KeyError, TypeError, ValueError) as error:
        raise DomainError(str(error)) from error


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST)
    args = parser.parse_args(argv)
    try:
        result = inspect(args.root, args.manifest)
    except DomainError as error:
        print(json.dumps({"schema": SCHEMA, "status": "REFUSE", "error": str(error),
                          "production_activation": False, "pq_128_qualified": False,
                          "resource_authority_granted": False}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
