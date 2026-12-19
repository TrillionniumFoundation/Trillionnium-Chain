"""Independent normal V0 fixtures; stream large wires without a complete copy.

Digests use hashlib and original Rust framing, with no HIA/compiler imports.
These synthetic declarations confer no builder, signature or release authority.
"""
from __future__ import annotations
from dataclasses import dataclass
import argparse
import hashlib
import json
from pathlib import Path
import struct

MAGIC = b"RBFULL01"
HEADER, ARTIFACT_BYTES, PACKAGE_BYTES, REQUIRED_BYTES = 1107, 877, 1351, 772
FIXED_BYTES, INPUT_BYTES, OUTPUT_BYTES = 320, 578, 168
ZERO = bytes(32)


def digest(byte):
    return bytes([byte]) * 32


def framed(domain, parts):
    value = hashlib.sha256()
    for part in (domain, *parts):
        value.update(len(part).to_bytes(8, "big"))
        value.update(part)
    return value.digest()


@dataclass(frozen=True)
class Case:
    name: str
    artifacts: int = 1
    packages: int = 1
    inputs: int = 1
    required: int = 1
    reverse: bool = True
    long_fields: bool = False
    prior: int = 0

    def validate(self):
        if (not self.name or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in self.name)
                or not 1 <= self.artifacts <= 4096 or not 1 <= self.packages <= 100000
                or not 1 <= self.inputs <= 100000 or not 0 <= self.required < 1 << 64
                or not 0 <= self.prior <= 255):
            raise ValueError("Not an ordinary valid full-domain fixture")

    @property
    def wire_bytes(self):
        return (HEADER + ARTIFACT_BYTES * self.artifacts + PACKAGE_BYTES * self.packages
                + REQUIRED_BYTES * self.required + FIXED_BYTES + INPUT_BYTES * self.inputs)

    @property
    def workspace_bytes(self):
        return 3232 + 48 * max(self.artifacts, self.packages, self.inputs)


def small_cases():
    return [Case("one", reverse=False), Case("two", 2, 2, 2, 2, prior=29),
            Case("seventeen-long", 17, 17, 17, 17, long_fields=True),
            Case("two-fifty-seven", 257, 257, 257, 257), Case("no-required", required=0)]


def full_cases():
    return [Case("artifacts-4096", artifacts=4096),
            Case("packages-65536", packages=65536, required=3),
            Case("packages-100000", packages=100000, required=3),
            Case("inputs-65536", inputs=65536), Case("inputs-100000", inputs=100000),
            Case("required-100001", required=100001), Case("combined-max", 4096, 100000, 100000, 3)]


def text(prefix, index, maximum, long_fields):
    suffix = f"{index:06d}".encode()
    return prefix + (b"_" * (maximum - len(prefix) - len(suffix)) if long_fields else b"") + suffix


def artifact_row(case, index):
    return (text(b"artifact/", index, 512, case.long_fields),
            b"m" * 256 if case.long_fields else b"application/octet-stream",
            128 * 1024 * 1024 * 1024 if index == case.artifacts - 1 else index + 1,
            digest(7), index % 2 == 0, digest(8), digest(9))


def package_row(case, index):
    # Equal names with different versions remain distinct valid package keys.
    return (text(b"package/", index // 3, 512, case.long_fields),
            text(b"v", index % 3, 256, case.long_fields), digest(10), digest(11),
            b"L" * 512 if case.long_fields else (b"MIT" if index % 2 else b"Apache-2.0"),
            index % 2 == 0)


def input_row(case, index):
    # The original uniqueness key permits equal names with distinct sources.
    return (text(b"input/", index // 2, 512, case.long_fields),
            (index + 1).to_bytes(32, "big"), digest(4))


def artifact_digest(row):
    name, media, size, content, executable, platform, source = row
    return framed(b"trnm.release.artifact.v0", (
        name, media, size.to_bytes(8, "big"), content, bytes([executable]), platform, source))


def package_digest(row):
    name, version, source, checksum, license_, direct = row
    return framed(b"trnm.release.sbom-package.v0", (
        name, version, source, checksum, license_, bytes([direct])))


def input_digest(row):
    return framed(b"trnm.release.build-input.v0", row)


def ordered_digest(domain, count, factory, leaf):
    value = hashlib.sha256(domain)
    for row in sorted(factory(index) for index in range(count)):
        value.update(leaf(row))
    return value.digest()


def declaration(case):
    case.validate()
    name = b"B" * 512 if case.long_fields else b"trnm-full-domain-fixture"
    version = b"V" * 256 if case.long_fields else b"0.1.0-normal"
    source_parts = tuple(digest(i) for i in range(1, 7)) + (b"\0",)
    exact = framed(b"trnm.release.exact-source.v0", source_parts)
    artifacts = ordered_digest(b"trnm.release.artifact-set.v0", case.artifacts,
                               lambda i: artifact_row(case, i), artifact_digest)
    packages = ordered_digest(b"trnm.release.sbom.v0", case.packages,
                              lambda i: package_row(case, i), package_digest)
    identities = tuple(digest(i) for i in (20, 14, 21, 16))
    provenance = hashlib.sha256(b"trnm.release.builder-provenance.v0")
    for value in (*identities, exact):
        provenance.update(value)
    provenance.update(case.inputs.to_bytes(8, "big"))
    for row in sorted(input_row(case, i) for i in range(case.inputs)):
        provenance.update(input_digest(row))
    provenance.update(artifacts)
    provenance.update(packages)
    provenance = provenance.digest()
    prior = digest(case.prior)
    protocol, signer, signature = digest(12), digest(18), digest(19)
    bundle = framed(b"trnm.release.bundle.v0", (
        name, version, protocol, exact, artifacts, packages, provenance, prior, signer))
    header = (struct.pack("<HH", len(name), len(version)) + bytes(6)
              + protocol + signer + signature + b"".join(source_parts)
              + name.ljust(512, b"\xbe") + version.ljust(256, b"\xbe")
              + MAGIC + struct.pack("<QQQQ", case.artifacts, case.packages,
                                    case.required, case.inputs))
    fixed = b"".join((*identities, exact, artifacts, packages, provenance, prior, bundle))
    expected = bundle + exact + artifacts + packages + provenance + struct.pack(
        "<II", case.artifacts, case.packages)
    if len(header) != HEADER or len(fixed) != FIXED_BYTES or len(expected) != OUTPUT_BYTES:
        raise AssertionError("Fixture layout differs from its named wire")
    return header, fixed, expected


def encode_artifact(row):
    name, media, size, content, executable, platform, source = row
    return (struct.pack("<HHQB", len(name), len(media), size, executable)
            + content + platform + source + name.ljust(512, b"\xbe") + media.ljust(256, b"\xbe"))


def encode_package(row):
    name, version, source, checksum, license_, direct = row
    return (struct.pack("<HHHB", len(name), len(version), len(license_), direct)
            + source + checksum + name.ljust(512, b"\xbe")
            + version.ljust(256, b"\xbe") + license_.ljust(512, b"\xbe"))


def encode_required(key):
    name, version = key
    return (struct.pack("<HH", len(name), len(version))
            + name.ljust(512, b"\xbe") + version.ljust(256, b"\xbe"))


def encode_input(row):
    name, source, content = row
    return struct.pack("<H", len(name)) + source + content + name.ljust(512, b"\xbe")


def indices(count, reverse):
    return range(count - 1, -1, -1) if reverse else range(count)


def write_fixture(case, path):
    header, fixed, expected = declaration(case)
    wire_hash, written = hashlib.sha256(), 0
    with Path(path).open("xb") as stream:
        def write(raw):
            nonlocal written
            stream.write(raw)
            wire_hash.update(raw)
            written += len(raw)

        write(header)
        for index in indices(case.artifacts, case.reverse):
            write(encode_artifact(artifact_row(case, index)))
        for index in indices(case.packages, case.reverse):
            write(encode_package(package_row(case, index)))
        for index in range(case.required):
            key = package_row(case, (case.packages - 1 + 17 * index) % case.packages)[:2]
            write(encode_required(key))
        write(fixed)
        for index in indices(case.inputs, case.reverse):
            write(encode_input(input_row(case, index)))
    if written != case.wire_bytes:
        raise AssertionError("Written normal fixture extent differs")
    return {"case": case.__dict__, "wire": {"bytes": written, "sha256": wire_hash.hexdigest()},
            "workspace_bytes": case.workspace_bytes, "expected_hex": expected.hex(),
            "expected_sha256": hashlib.sha256(expected).hexdigest(),
            "signature_approval": False, "synthetic_builder_declarations": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    results = {case.name: write_fixture(case, args.output / (case.name + ".wire"))
               for case in small_cases() + (full_cases() if args.full else [])}
    (args.output / "fixtures.json").write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"normal_cases": len(results), "full": args.full,
                      "total_wire_bytes": sum(row["wire"]["bytes"] for row in results.values())}))


if __name__ == "__main__":
    main()
