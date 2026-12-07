"""Exact typed release vote transcript against unchanged original source."""
import hashlib
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/consensus/release_finality_vote_transcript.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_vote_transcript_reference.rs"
ORIGINAL = ROOT / "trillionnium/crates/trnm-pon-node/src/release_finality.rs"
WORKSPACE = ROOT / "trillionnium/Cargo.toml"
LOCK = ROOT / "trillionnium/Cargo.lock"
FIXTURE = ROOT / "trillionnium/crates/trnm-pon-node/tests/fixtures/release-finality-v2/bundle.json"
MAGIC = b"RLFV0001"
A, B = (bytes(range(32)), bytes(range(32, 64)))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args, *, env, timeout, stdin=None):
    return subprocess.run(
        args, check=True, capture_output=True, text=True,
        env=env, timeout=timeout, input=stdin,
    )


def build_original(directory, *, reference=REFERENCE):
    cargo, rustc = os.environ.get("CARGO", "cargo"), os.environ.get("RUSTC", "rustc")
    env = {
        **os.environ, "RUSTC": rustc, "CARGO_BUILD_JOBS": "2",
        "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_INCREMENTAL": "0",
    }
    if not run([rustc, "--version"], env=env, timeout=10).stdout.startswith(
        "rustc 1.95.0 (59807616e "
    ):
        raise ValueError("Expected locked Rust 1.95.0 original release reader")
    target = Path(os.environ.get("TRNM_HIA_RELEASE_FINALITY_CARGO_TARGET",
                                 str(directory / "target"))).resolve()
    metadata_request = [cargo, "metadata", "--manifest-path", str(WORKSPACE),
                        "--locked", "--offline", "--format-version", "1"]
    metadata = json.loads(run(metadata_request, env=env, timeout=30).stdout)
    (node_package,) = [p for p in metadata["packages"]
                      if p["name"] == "trnm-pon-node" and
                      Path(p["manifest_path"]).parent == ORIGINAL.parent.parent]
    (resolved,) = [row for row in metadata["resolve"]["nodes"]
                   if row["id"] == node_package["id"]]
    needed = frozenset(("serde_json", "hex", "sha2", "trnm_crypto_primitives"))
    original_ids = {d["name"]: d["pkg"] for d in resolved["deps"] if d["name"] in needed}
    if set(original_ids) != needed:
        raise ValueError("Actual retained release reader dependency set differs")

    build = run([
        cargo, "build", "--manifest-path", str(WORKSPACE), "--locked", "--offline",
        "--target-dir", str(target), "-p", "trnm-pon-node", "--lib",
        "--message-format=json",
    ], env=env, timeout=360)
    events = [json.loads(line) for line in build.stdout.splitlines()]
    (node_artifact,) = [event for event in events
                       if event.get("reason") == "compiler-artifact"
                       and event["package_id"] == node_package["id"]
                       and event["target"]["kind"] == ["lib"]]
    if node_artifact["features"] != ["default"]:
        raise ValueError("Unexpected retained Node features")
    (tagged_node,) = [Path(file) for file in node_artifact["filenames"]
                      if Path(file).name.startswith("libtrnm_pon_node-")
                      and file.endswith(".rmeta")]
    debug = target / "debug"
    # Cargo can compile the same package ID with two feature sets. Match the
    # exact rlib used by the original Node unit via its pinned Cargo fingerprint.
    node_suffix = tagged_node.stem.split("-")[-1]
    node_fingerprint = json.loads((
        debug / ".fingerprint" / f"trnm-pon-node-{node_suffix}" / "lib-trnm_pon_node.json"
    ).read_text())
    fingerprints = {name: digest.to_bytes(8, "little").hex()
                    for _, name, host, digest in node_fingerprint["deps"]
                    if name in needed and not host}
    if set(fingerprints) != needed:
        raise ValueError("Missing exact original Node dependency fingerprints")
    rust_args = []
    input_hashes = {}
    for name, package_id in sorted(original_ids.items()):
        (package,) = [p for p in metadata["packages"] if p["id"] == package_id]
        selected = []
        for event in events:
            if (event.get("reason") != "compiler-artifact" or event["package_id"] != package_id
                    or event["target"]["name"] != name or event["target"]["kind"] != ["lib"]):
                continue
            (library,) = [Path(file) for file in event["filenames"] if file.endswith(".rlib")]
            suffix = library.stem.split("-")[-1]
            fingerprint = debug / ".fingerprint" / f"{package['name']}-{suffix}" / f"lib-{name}"
            if fingerprint.read_text() == fingerprints[name]:
                selected.append(library)
        (library,) = selected
        rust_args.extend(("--extern", f"{name}={library}"))
        input_hashes[name] = sha(library)
    original, adapter = ORIGINAL.read_bytes(), reference.read_bytes()
    combined = directory / "retained_vote_fixture.rs"
    # Adapter contains no release logic and cannot replace an original function.
    compiled = original + b"\n" + adapter
    combined.write_bytes(compiled)
    if combined.read_bytes()[:len(original)] != original:
        raise ValueError("The original source was not copied unchanged")
    executable = directory / "oracle"
    run([rustc, "--edition=2021", "-O", str(combined), *rust_args,
         "-L", f"dependency={target / 'debug/deps'}", "-o", str(executable)],
        env=env, timeout=40)
    return executable, env, hashlib.sha256(compiled).hexdigest(), input_hashes


def frame(actual, expected, view, context=A, value=B, pin_context=None, pin_value=None):
    return (MAGIC + bytes((actual, expected)) + bytes(6) + struct.pack("<Q", view)
            + context + value + (context if pin_context is None else pin_context)
            + (value if pin_value is None else pin_value))


def corpus():
    bundle = json.loads(FIXTURE.read_bytes())
    for tag, name in enumerate(("availability", "commit")):
        b = bundle[name]["votes"][0]["body"]
        yield frame(tag, tag, b["view"], bytes.fromhex(b["context"]), bytes.fromhex(b["value"]))
    for k in range(1, 19):
        for view in (10 ** k - 1, 10 ** k, 10 ** k + 1):
            yield frame(1, 1, view)
    for view in (0, 1, (1 << 63) - 1, 1 << 63, (1 << 64) - 1):
        for actual in (0, 1):
            for expected in (0, 1):
                yield frame(actual, expected, view)
                yield frame(actual, expected, view, pin_context=B, pin_value=A)
    for index in range(32):
        diff = bytearray(A)
        diff[index] ^= 0x20
        yield frame(0, 0, 0, pin_context=diff)
        diff = bytearray(B)
        diff[index] ^= 0x20
        yield frame(1, 1, 9, pin_value=diff)
    rng = random.Random(0x524C4656)
    for i in range(192):
        phase = i % 2
        yield frame(phase, phase, rng.randrange(1, 1 << 63) if phase else 0,
                    rng.randbytes(32), rng.randbytes(32))


class ReleaseFinalityVoteTranscriptTests(unittest.TestCase):
    def test_frozen_original_vote_body_and_strict_signatures_match_both_native_emitters(self):
        inputs = (LOCK, ORIGINAL, WORKSPACE, REFERENCE, FIXTURE)
        before = tuple(map(sha, inputs))
        cases = list(corpus())
        wire = "".join(x.hex() + "\n" for x in cases)
        with tempfile.TemporaryDirectory(prefix="trnm-release-finality-vote-") as temp:
            executable, env, combined, dependencies = build_original(Path(temp))
            oracle = run([str(executable)], env=env, timeout=30, stdin=wire)
            self.assertFalse(oracle.stderr)
            actual_original = []
            for line in oracle.stdout.splitlines():
                fields = line.split()
                code = int(fields[0])
                self.assertEqual(len(fields), 1 + int(code == 0))
                message = bytes.fromhex(fields[1]) if code == 0 else b""
                actual_original.append((code, struct.pack("<H", len(message)) + message
                                        if code == 0 else b""))
            self.assertEqual(len(actual_original), len(cases))
            self.assertEqual({code for code, _ in actual_original}, {0, 16, 17})
            print(json.dumps({
                "original_sha256": before[1], "adapter_sha256": before[3],
                "fixture_sha256": before[4], "cargo_lock_sha256": before[0],
                "combined_source_sha256": combined, "dependency_artifact_sha256": dependencies,
                "original_oracle_binary_sha256": sha(executable),
                "oracle_stdout_sha256": hashlib.sha256(oracle.stdout.encode()).hexdigest(),
            }, sort_keys=True), flush=True)

            output, scratch = b"O" * 256, b"S" * 29
            invalid = [
                b"", cases[0][:-1], cases[0] + b"x", b"x" + cases[0][1:],
                cases[0][:8] + b"\x02" + cases[0][9:],
                cases[0][:9] + b"\x02" + cases[0][10:],
                cases[0][:10] + b"\x01" + cases[0][11:],
            ]
            exact = max(len(wire_bytes) for _, wire_bytes in actual_original)
            exact_case = next(i for i, (_, v) in enumerate(actual_original) if len(v) == exact)
            local = [(bad, output, scratch, 1, b"") for bad in invalid] + [
                (cases[exact_case], output[:exact], b"", *actual_original[exact_case]),
                (cases[exact_case], output[:exact - 1], b"", 2, b""),
                (frame(0, 1, 0), b"", b"", 16, b""),
                (frame(1, 0, 1, pin_value=A), b"", b"", 17, b""),
            ]
            combined_cases = [
                (value, output, scratch, status, wanted)
                for value, (status, wanted) in zip(cases, actual_original, strict=True)
            ] + local
            for backend in ("selfhost", "direct"):
                with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend
                ) as native:
                    got = native.call_many([
                        ("f0", [data, buffer, arena]) for data, buffer, arena, _, _ in combined_cases
                    ])
                    for observed, (data, buffer, arena, code, wanted) in zip(
                        got, combined_cases, strict=True
                    ):
                        self.assertEqual(observed.require_returned().value, code)
                        self.assertEqual(observed.arguments, [data, wanted + buffer[len(wanted):], arena])
                    # Supply the exact emitted bytes, without the local envelope,
                    # to the retained verifier for both original signed votes.
                    messages = []
                    for observed in got[:2]:
                        produced = observed.arguments[1]
                        (count,) = struct.unpack("<H", produced[:2])
                        messages.append(produced[2:2 + count].hex())
                    verified = run([str(executable), str(FIXTURE)], env=env, timeout=20,
                                   stdin="\n".join(messages) + "\n")
                    self.assertFalse(verified.stderr)
                    self.assertEqual(verified.stdout.splitlines(), ["OK availability", "OK commit"])
                    print(json.dumps({
                        "backend": backend, "artifact_sha256": native.artifact_sha256,
                        "original_compared": len(cases), "local_abi_cases": len(local),
                        "original_signatures_verified_on_native_transcript": 2,
                    }, sort_keys=True), flush=True)
        self.assertEqual(before, tuple(map(sha, inputs)))
