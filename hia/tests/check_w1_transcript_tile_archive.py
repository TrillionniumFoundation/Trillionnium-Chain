"""Opt-in archived original proof + per-tile differential (never a 4s campaign)."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tarfile
import tempfile
import zipfile

from hia.tests.native_support import NativeModule
from hia.tests.test_w1_transcript_tile import (
    CANARY, INPUT, LIMB, LIMB_SHA, ROOT, SOURCE, TILE, compare_native, scalar,
)

BASE = "7eed827048d4ae0ff0315b0170ee6385f59aa7eb"
ARCHIVE = "087384c54b2b72caae75cad17ac85451eaaa82076b705e763d898d7c512c2f24"
MEMBER = "from-zero-native/confirmation/report.json"
CRYPTO = "trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs"
ORIGINAL = "7af17da8488782bf403275b5fd401ad469dd460fd0ecda38a0edb4e714c5494e"
EXAMPLE = "trillionnium/crates/trnm-pon-node/examples/w1_tile_fixture.rs"
ROW_BYTES = INPUT.size + TILE.size
START = """fn evaluate_transcript_kernel_with_progress<"""
END = """fn column_limb_row("""
PRE = """                for i in 0..R {
                    if COLUMN_LIMB {"""
POST = """                transcript.update(bytes);"""
HOOK_BEFORE = """
                let fixture_prior = if LIMB_TRANSCRIPT && !COLUMN_LIMB
                    && W1_TILE_FIXTURE.with(|slot| slot.borrow().is_some())
                {
                    Some(cells)
                } else {
                    None
                };
"""
HOOK_AFTER = """
                if let Some(prior) = fixture_prior {
                    let mut frame = [0u8; 1024];
                    for row in 0..R {
                        let a = (bi * R + row) * N + bk * R;
                        let b = (bj * R + row) * N + bk * R;
                        for k in 0..R {
                            let at = (row * R + k) * 4;
                            frame[at..at + 4].copy_from_slice(&ap[a + k].to_le_bytes());
                            frame[256 + at..260 + at].copy_from_slice(&bt[b + k].to_le_bytes());
                            frame[512 + at..516 + at].copy_from_slice(&prior[row * R + k].to_le_bytes());
                        }
                    }
                    frame[768..].copy_from_slice(&bytes);
                    W1_TILE_FIXTURE.with(|slot| {
                        let mut capture = slot.borrow_mut();
                        let records = capture.as_mut().expect("capture armed");
                        assert!(records.len() < 512);
                        records.push(frame);
                    });
                }
"""
HOOK_STORAGE = """
std::thread_local! {
    static W1_TILE_FIXTURE: std::cell::RefCell<Option<Vec<[u8; 1024]>>> =
        const { std::cell::RefCell::new(None) };
}

#[doc(hidden)]
pub fn w1_tile_fixture_begin() {
    W1_TILE_FIXTURE.with(|slot| {
        assert!(slot.replace(Some(Vec::with_capacity(512))).is_none());
    });
}

#[doc(hidden)]
pub fn w1_tile_fixture_take() -> Vec<[u8; 1024]> {
    W1_TILE_FIXTURE.with(|slot| slot.take().expect("capture armed"))
}
"""


def digest(raw):
    return sha256(raw).hexdigest()


def read_packets(path):
    with path.open("rb") as f:
        if path.stat().st_size != 9_678_745 or file_digest(f, "sha256").hexdigest() != ARCHIVE:
            raise ValueError("Official artifact 15839417689 byte identity differs")
    with zipfile.ZipFile(path) as z:
        if z.namelist().count(MEMBER) != 1 or z.getinfo(MEMBER).file_size != 15_583_660:
            raise ValueError("Archive member identity/extent differs")
        report = z.read(MEMBER)
    values = json.loads(report)["signed_honest_packets"]
    if not isinstance(values, list) or len(values) != 7:
        raise ValueError("Original ordered seven-packet sequence required")
    packets = [bytes.fromhex(value) for value in values]
    if len(set(packets)) != 7 or any(not 49_188 <= len(row) <= 1_048_576 for row in packets):
        raise ValueError("Original packet shape or uniqueness differs")
    return packets, digest(report)


def overlay(root):
    original = (root / CRYPTO).read_bytes()
    if digest(original) != ORIGINAL:
        raise ValueError("Original verifier identity differs")
    source = original.decode("utf-8")
    start, end = source.index(START), source.index(END)
    region = source[start:end]
    if region.count(PRE) != 1 or region.count(POST) != 1:
        raise ValueError("Ambiguous capture sites")
    edited = region.replace(PRE, HOOK_BEFORE + PRE).replace(POST, HOOK_AFTER + POST)
    result = source[:start] + edited + source[end:] + HOOK_STORAGE
    if result.removesuffix(HOOK_STORAGE).replace(HOOK_BEFORE, "", 1).replace(
            HOOK_AFTER, "", 1).encode() != original:
        raise ValueError("Disposable capture must be additive and invertible")
    (root / CRYPTO).write_text(result)
    target = root / EXAMPLE
    target.parent.mkdir(exist_ok=True)
    if target.exists():
        raise ValueError("No existing examples may be replaced")
    probe = Path(__file__).with_name("rust_w1_transcript_tile_capture.rs").read_bytes()
    target.write_bytes(probe)
    return digest(result.encode()), digest(probe)


def capture(packets, work, evidence):
    cargo, rustc = shutil.which("cargo"), shutil.which("rustc")
    if not cargo or not rustc or not subprocess.check_output(
            [rustc, "--version"], timeout=15).startswith(b"rustc 1.95.0 "):
        raise ValueError("Pinned Rust/Cargo 1.95.0 is required")
    bundle = work / "workspace.tar"
    with bundle.open("wb") as output:
        subprocess.run(["git", "archive", BASE, "trillionnium", "config", "rust-toolchain.toml"],
                       cwd=ROOT, stdout=output, check=True, timeout=30)
    root = work / "workspace"
    root.mkdir()
    with tarfile.open(bundle) as tar:
        tar.extractall(root, filter="data")
    if digest((root / LIMB.relative_to(ROOT)).read_bytes()) != LIMB_SHA:
        raise ValueError("Pinned original dot8 source differs")
    modified_sha, probe_sha = overlay(root)
    cargo_target = root / "target"
    build = subprocess.run(
        [cargo, "build", "--offline", "--locked", "--manifest-path", root / "trillionnium/Cargo.toml",
         "--target-dir", cargo_target, "-p", "trnm-pon-node", "--example", "w1_tile_fixture"],
        cwd=root, capture_output=True, timeout=240, check=False,
    )
    (evidence / "build.stdout.raw").write_bytes(build.stdout)
    (evidence / "build.stderr.raw").write_bytes(build.stderr)
    build.check_returncode()
    exe = cargo_target / "debug/examples/w1_tile_fixture"
    executable_sha = digest(exe.read_bytes())
    input_bytes = b"".join(struct.pack("<I", len(row)) + row for row in packets)
    observed = subprocess.run([exe], cwd=root, input=input_bytes, capture_output=True,
                              check=False, timeout=60)
    (evidence / "original-tiles.raw").write_bytes(observed.stdout)
    (evidence / "capture.stderr.raw").write_bytes(observed.stderr)
    observed.check_returncode()
    if observed.stderr or len(observed.stdout) != ROW_BYTES * 7 * 512:
        raise ValueError("Original capture did not return all 3,584 tile records")
    return observed.stdout, {"instrumented": modified_sha, "example": probe_sha,
                             "binary": executable_sha, "input": digest(input_bytes)}


def compare_archive(raw, backend):
    rows = []
    for i in range(0, len(raw), ROW_BYTES):
        frame, expected = raw[i:i + INPUT.size], raw[i + INPUT.size:i + ROW_BYTES]
        index = i // ROW_BYTES
        prior = frame[512:]
        if prior != (bytes(TILE.size) if index % 8 == 0 else raw[i - TILE.size:i]):
            raise ValueError(f"Original prior/previous fragment mismatch at {index}")
        if scalar(frame) != expected:
            raise ValueError(f"Independent remainder mismatch at {index}")
        rows.append((frame, CANARY, 0, expected))
    with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
        compare_native(native, rows)
        return native.artifact_sha256


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument("--artifact-15839417689", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    out = args.output.absolute()
    if out.resolve() != out or out.is_relative_to(ROOT):
        raise ValueError("Use a fresh physical output directory outside the repository")
    packets, report_sha = read_packets(args.artifact_15839417689)
    out.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(prefix="w1-tile-owned-", dir=out) as temp:
        raw, rust = capture(packets, Path(temp), out)
    artifacts = {backend: compare_archive(raw, backend) for backend in ("direct", "selfhost")}
    receipt = {"status": "PASS_SCOPED_TRANSCRIPT_TILE_ONLY", "historical_artifact": 15839417689,
               "historical_report_sha256": report_sha, "pinned_oracle_git": BASE, "rust": rust,
               "artifact_sha256": ARCHIVE, "packet_sha256": [digest(x) for x in packets],
               "raw_rows_sha256": digest(raw), "fragments": 7 * 512, "native": artifacts,
               "full_native_proof_replayed": False, "four_second_service_qualified": False,
               "original_full_limb_and_scalar_verified": True, "original_cancellation_positions_per_packet": 3}
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
