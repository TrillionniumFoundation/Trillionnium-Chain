"""Finite original M15 protected-owner public metadata digest differential."""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import tempfile
import tomllib
import unittest

from hia.tests import current_cell_reference as current_cell
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_schema_read import execute

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "trillionnium"
SRC = BASE / "crates/trnm-pon-node/src/release_owner"
SOURCE = ROOT / "hia/src/release_bundle/m15_protected_owner_binding.hepta"
DRIVER = Path(__file__).with_name("rust_m15_protected_owner_binding.rs")
# Current dependency profile; all four protected binding bodies stay pinned.
RUST_TREE = current_cell.CURRENT_RUST_TREE
DOMAIN = b"TRNM/M15/ProtectedOwner/Binding/v1\x00"
PINS = {
    "trust_client.rs": "fb968a956eb183515381265e791be54561f240d6d837fc571c8fd566559a0a2a",
    "trust_wire.rs": "3cd1083e101ea0ad87542a9372334c9ecd298beb89712c1be4993cd8c6805f35",
    "frontier.rs": "b830d10c077e9d4d2a5e79e8867ac37c5d945d3785ca3ce51b66874c8f625507",
    "clock_contract.rs": "c3316e46b63ee47a2467dfe5a31d9ab934881d2d4dde0137b93a51f09b158b92",
}
LOCK = current_cell.CURRENT_LOCK_SHA256


def between(raw, start, end):
    if raw.count(start) != 1 or raw.count(end) != 1:
        raise ValueError("Frozen source boundary is not unique")
    lo, hi = raw.index(start), raw.index(end)
    if lo >= hi:
        raise ValueError("Frozen source boundary is not ordered")
    return raw[lo:hi]


def checked_original():
    if (execute(["git", "-C", ROOT, "rev-parse", "HEAD:trillionnium"]).stdout.strip().decode() != RUST_TREE
            or sha256((BASE / "Cargo.lock").read_bytes()).hexdigest() != LOCK):
        raise ValueError("Original immutable Rust tree or lock changed")
    source = {name: (SRC / name).read_bytes() for name in PINS}
    for name, raw in source.items():
        if sha256(raw).hexdigest() != PINS[name]:
            raise ValueError("Frozen binding source changed: " + name)
    return source


def oracle_source():
    checked = checked_original()
    expr = between(checked["trust_client.rs"], b"        let binding = hash(", b"        Ok(Self {\n            config,")
    canonical = between(checked["trust_wire.rs"], b"pub(super) fn canonical<", b"pub(super) fn decode<")
    hashing = between(checked["frontier.rs"], b"pub(super) fn invalid(", b"pub(super) fn index_digest(")
    clock = between(checked["clock_contract.rs"], b"#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]",
                    b"    pub fn begin(") + b"}\n"
    # The second identical canonical call merely publishes the exact native
    # length/payload reference; the entire original binding expression above
    # is unchanged and produces its own independently compared digest.
    body = between(expr, b"wire::canonical(", b"?,\n        );")
    return (b"use serde::{Serialize, Deserialize};\nuse sha2::{Sha256, Digest};\n"
            b"type Result<T> = std::io::Result<T>;\ntype Digest32 = [u8;32];\n"
            + hashing.replace(b"pub(super) ", b"")
            + b"mod wire {use super::{invalid,Result,Serialize,io};\n"
              b"const MAX_FRAME:usize=65536;\n" + canonical + b"}\n"
            + clock.replace(b"pub(super) ", b"")
            + b"fn observed_original_binding(config: PublicMetadata)->Result<(Digest32,Vec<u8>)>{\n"
            + expr + b"Ok((binding," + body + b"?))\n}\n" + DRIVER.read_bytes())


@current_cell.admitted
def locked_oracle(work, capture=oracle_source):
    captured = capture()
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    requested = os.environ.get("TRNM_HIA_RUSTC", os.environ.get("RUSTC", "rustc"))
    version = execute([requested, "--version"]).stdout
    sysroot = Path(execute([requested, "--print", "sysroot"]).stdout.decode().strip()).resolve(strict=True)
    rustc, cargo = sysroot / "bin/rustc", sysroot / "bin/cargo"
    if (version.decode().split()[:2] != ["rustc", pin]
            or execute([rustc, "--version"]).stdout != version
            or execute([cargo, "--version"]).stdout.decode().split()[:2] != ["cargo", pin]):
        raise ValueError("Exact locked Rust/Cargo pair required")
    target = work / "target"
    env = {**os.environ, "RUSTC": str(rustc), "CARGO_BUILD_JOBS": "2", "CARGO_INCREMENTAL": "0",
           "CARGO_PROFILE_DEV_DEBUG": "0", "LD_LIBRARY_PATH": str(sysroot / "lib")}
    events = [json.loads(line) for line in execute([
        cargo, "build", "--locked", "--offline", "--manifest-path", BASE / "Cargo.toml",
        "--target-dir", target, "-p", "trnm-release-bundle", "--message-format=json",
    ], env=env, timeout=160).stdout.splitlines()]
    extern = []
    # Match the original Node's locked direct dependencies, not a
    # same-named transitive implementation of SHA-256.
    for name, version in (("serde", "1.0.230"), ("serde_json", "1.0.157"), ("sha2", "0.10.9")):
        [artifact] = [row for row in events if row.get("reason") == "compiler-artifact"
                      and row["target"]["name"] == name and "lib" in row["target"]["kind"]
                      and row["package_id"].endswith(f"#{name}@{version}")
                      and (name != "serde" or "derive" in row["features"])]
        [rlib] = [file for file in artifact["filenames"] if file.endswith(".rlib")]
        if not Path(rlib).resolve(strict=True).is_relative_to(target):
            raise ValueError("Unbound locked library")
        extern.extend(("--extern", f"{name}={rlib}"))
    path = work / "original-m15.rs"
    binary = work / "original-m15"
    path.write_bytes(captured)
    execute([rustc, "--crate-name", "original_m15", "--edition=2021", path,
             "-L", f"dependency={target / 'debug/deps'}", *extern, "-o", binary],
            env=env, timeout=30)
    data = execute([binary], env=env, timeout=10).stdout
    if path.read_bytes() != captured or capture() != captured:
        raise ValueError("Original witness changed during build")
    return data


class M15ProtectedOwnerBinding(unittest.TestCase):
    def test_original_public_binding_canonical_body_and_digest(self):
        with tempfile.TemporaryDirectory(prefix="trnm-m15-owner-binding-") as temporary:
            raw = locked_oracle(Path(temporary))
        probes = []
        while raw:
            frame, length = raw[:168], struct.unpack_from("<I", raw, 168)[0]
            self.assertEqual(frame[:4], b"MOB1")
            if length == 0xffffffff:
                probes.append((frame, 100, b"", b""))
                raw = raw[172:]
                continue
            digest, body = raw[172:204], raw[204:204 + length]
            self.assertEqual(len(body), length)
            preimage = DOMAIN + struct.pack(">Q", length) + body
            self.assertEqual(sha256(preimage).digest(), digest)
            value = json.loads(body)
            self.assertEqual(value[:5], [list(frame[4 + 32*i:36 + 32*i]) for i in range(5)])
            self.assertEqual(value[5]["maximum_rate_ppm"], struct.unpack_from("<I", frame, 164)[0])
            probes.append((frame, 0, digest, preimage))
            raw = raw[204 + length:]
        self.assertEqual(len(probes), 272)
        self.assertEqual([row[1] for row in probes[-2:]], [100, 100])
        self.assertEqual(len({row[2] for row in probes[6:11]}), 5)
        self.assertEqual(len({row[2] for row in probes[11:14]}), 3)
        self.assertEqual(len({len(row[3]) for row in probes[:6]}), 3)
        good = probes[0][0]
        controls = [
            (good[:-1], 32, 2304, 100), (good + b"x", 32, 2304, 100),
            (b"X"+good[1:], 31, 2303, 100), (good, 31, 2304, 102), (good, 32, 2303, 102),
        ]
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as module:
                self.assertEqual(module.receipt["chain_migration"]["backend"], backend)
                for offset in range(0, len(probes), 24):
                    chunk = probes[offset:offset+24]
                    args = [(frame, b"R"*39, b"S"*2312) for frame, _, _, _ in chunk]
                    results = module.call_many([("f0", entry) for entry in args])
                    for result, entry, (frame, status, digest, preimage) in zip(results, args, chunk, strict=True):
                        result.require_returned()
                        self.assertEqual((result.value, result.arguments[:2]),
                                         (status, [frame, digest + entry[1][len(digest):]]))
                        if status:
                            self.assertEqual(result.arguments[2], entry[2])
                        else:
                            self.assertEqual(result.arguments[2][1280:1280+len(preimage)], preimage)
                            self.assertEqual(result.arguments[2][1280+len(preimage):],
                                             entry[2][1280+len(preimage):])
                requests = [(wire, b"R"*out, b"S"*scratch) for wire, out, scratch, _ in controls]
                results = module.call_many([("f0", x) for x in requests])
                for call, args, (_, _, _, status) in zip(results, requests, controls, strict=True):
                    call.require_returned()
                    self.assertEqual((call.value, call.arguments), (status, list(args)))
                print(f"M15 public {backend}: {len(probes)} exact original binding rows + "
                      f"{len(controls)} bounded ABI controls", flush=True)
