import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tarfile

from hia.tests import check_w1_transcript_tile_archive as previous
from hia.tests.native_support import NativeModule
from hia.tests.test_w1_transcript_tile import SOURCE

HEAD = "c4a2b48fe0dfb26ec9afe5645dadec389bc39c49"
ROOT = SOURCE.parents[3]
PIN = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
ARCHIVE_ROWS = "fab7b407974a2fbfdb147790d7aa2f06a56f949b6e986113e4ae5cfaff012996"
DIGEST = previous.digest
SUPPORT = """
type W1TileFixture = fn(&[u8; 768], &mut [u8; 256]);

std::thread_local! {
    static W1_TILE_NATIVE: std::cell::Cell<Option<W1TileFixture>> =
        const { std::cell::Cell::new(None) };
}

#[doc(hidden)]
pub fn w1_tile_native_install(fixture: W1TileFixture) {
    W1_TILE_NATIVE.with(|slot| assert!(slot.replace(Some(fixture)).is_none()));
}
"""
HOOK = """
                let fixture_native = if LIMB_TRANSCRIPT && !COLUMN_LIMB {
                    W1_TILE_NATIVE.with(|slot| slot.get())
                } else {
                    None
                };
                if let Some(tile) = fixture_native {
                    let mut frame = [0u8; 768];
                    for row in 0..R {
                        let a = (bi * R + row) * N + bk * R;
                        let b = (bj * R + row) * N + bk * R;
                        for k in 0..R {
                            let at = (row * R + k) * 4;
                            frame[at..at + 4].copy_from_slice(&ap[a + k].to_le_bytes());
                            frame[256 + at..260 + at].copy_from_slice(&bt[b + k].to_le_bytes());
                            frame[512 + at..516 + at].copy_from_slice(&cells[row * R + k].to_le_bytes());
                        }
                    }
                    tile(&frame, &mut bytes);
                    for (cell, word) in cells.iter_mut().zip(bytes.chunks_exact(4)) {
                        *cell = u32::from_le_bytes(word.try_into().expect("fixed native tile words"));
                    }
                } else {
"""
CLOSE = "                } // disposable native tile alternate\n"
EXAMPLE = r"""
use std::cell::Cell;
use trnm_crypto_primitives::pon_work::w1_tile_native_install;

unsafe extern "C" {
    fn f0(input: *const u8, input_len: u64, output: *mut u8, output_len: u64,
        scratch: *mut u8, scratch_len: u64) -> u64;
}
std::thread_local! { static CALLS: Cell<usize> = const { Cell::new(0) }; }

fn tile_native(input: &[u8; 768], output: &mut [u8; 256]) {
    let mut scratch = std::array::from_fn::<_, 19, _>(|i| i as u8);
    // The exact externally pinned f0 artifact borrows three disjoint,
    // fixed-size spans for this synchronous call only.
    let returned = unsafe {
        f0(input.as_ptr(), 768, output.as_mut_ptr(), 256, scratch.as_mut_ptr(), 19)
    };
    assert_eq!(returned, 0, "tile refused; never fall back");
    assert_eq!(scratch, std::array::from_fn(|i| i as u8));
    CALLS.with(|count| count.set(count.get().checked_add(1).unwrap()));
}
"""


def run(cmd, evidence, name, *, cwd=None, input=None, timeout=300):
    named = subprocess.run(cmd, cwd=cwd, input=input, capture_output=True, check=False, timeout=timeout)
    (evidence / (name + ".stdout.raw")).write_bytes(named.stdout)
    (evidence / (name + ".stderr.raw")).write_bytes(named.stderr)
    (evidence / (name + ".exit")).write_text(str(named.returncode) + "\n")
    named.check_returncode()
    return named


def overlay(root):
    previous.overlay(root)
    observed = root / previous.CRYPTO
    original = observed.read_text()
    tile_pre = previous.PRE
    tile_post = previous.HOOK_AFTER + previous.POST
    assert original.count(tile_pre) == original.count(tile_post) == 1
    variant = original.replace(tile_pre, HOOK + tile_pre).replace(tile_post, CLOSE + tile_post) + SUPPORT
    assert variant.removesuffix(SUPPORT).replace(HOOK, "", 1).replace(CLOSE, "", 1) == original
    assert (root / "trillionnium/crates/trnm-crypto-primitives/src/lib.rs").read_text().startswith("#![forbid(unsafe_code)]")
    observed.write_text(variant)
    example = root / previous.EXAMPLE
    main = """fn main() {
    let mode = std::env::args().nth(1).expect("mode");
    let native = match mode.as_str() {
        "rust-control" => false,
        "native-tile" => true,
        _ => panic!("unknown mode"),
    };
    if native {
        w1_tile_native_install(tile_native);
    }
"""
    edited = example.read_text().replace("fn main() {\n", main)
    # Test equal cancellation counts plus actual native call counts independently.
    edited = edited.replace("    for _ in 0..7 {", "    for packet_index in 0..7 {\n        CALLS.with(|count| count.set(0));")
    edited = edited.replace("        assert_eq!(records.len(), 512);", "        assert_eq!(records.len(), 512);\n        assert_eq!(CALLS.with(Cell::get), if native { 512 } else { 0 });")
    edited = edited.replace("        assert_eq!(fast.product(), reference.product());", """
        assert_eq!(CALLS.with(Cell::get), if native { 512 } else { 0 });
        assert_eq!(fast.product(), reference.product());""")
    edited = edited.replace("        for at in [tiles[0], tiles[255], tiles[511]] {", """
        let mut cancel_counts = Vec::new();
        for at in [tiles[0], tiles[255], tiles[511], 0,
            fast_events.iter().position(|event| matches!(event,
                trnm_crypto_primitives::pon_work::VerificationProgress::BeforeProduct)).unwrap(),
            fast_events.len() - 1] {
            CALLS.with(|count| count.set(0));""")
    cancel = "            assert_eq!(error, VerificationError::Cancelled(at));"
    edited = edited.replace(cancel, cancel + """
            let expected = tiles.iter().filter(|&&i| i < at).count();
            let count = CALLS.with(Cell::get);
            assert_eq!(count, if native { expected } else { 0 });
            cancel_counts.push((at, expected));""")
    edited = edited.replace("        for record in records {", """
        eprintln!("PACKET {} EVENTS {:?} CANCEL_PREFIX {:?} TICKET {:?} PRODUCT {:?}",
            packet_index, fast_events, cancel_counts, fast.ticket(), fast.product());
        for record in records {""")
    example.write_text(edited + EXAMPLE)
    return digest_file(observed), digest_file(example)


def digest_file(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("historical_zip", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    assert subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip() == HEAD
    assert not subprocess.check_output(["git", "-C", ROOT, "status", "--porcelain", "--untracked-files=no"]).strip()
    assert subprocess.check_output(["rustc", "--version"]).startswith(b"rustc 1.95.0 ")
    assert os.environ["HIA_NATIVE_COMPILER_SHA256"] == PIN
    packets, report_sha = previous.read_packets(args.historical_zip)
    previous_input = b"".join(struct.pack("<I", len(row)) + row for row in packets)
    out = args.out.resolve()
    out.mkdir(exist_ok=False)
    frozen = out / "workspace"
    frozen.mkdir()
    git_archive = out / "original-source.tar"
    roster = subprocess.check_output(["git", "-C", ROOT, "ls-tree", "-r", "-z", HEAD, "--",
                                       "trillionnium", "config", "rust-toolchain.toml"], timeout=30)
    (out / "git-blob-roster.raw").write_bytes(roster)
    with tarfile.open(git_archive, "w") as tar:
        for entry in roster.rstrip(b"\0").split(b"\0"):
            metadata, raw_path = entry.split(b"\t", 1)
            mode, kind, oid = metadata.split()
            assert kind == b"blob" and mode in {b"100644", b"100755"}
            path = Path(raw_path.decode())
            source = ROOT / path
            assert path.is_relative_to(path.parts[0]) and ".." not in path.parts
            assert source.is_file() and not source.is_symlink()
            data = source.read_bytes()
            header = ("blob " + str(len(data))).encode() + b"\0"
            assert hashlib.sha1(header + data, usedforsecurity=False).hexdigest().encode() == oid, path
            tar.add(source, arcname=path.as_posix(), recursive=False)
    with tarfile.open(git_archive) as tar:
        tar.extractall(frozen, filter="data")
    target = out / "target"
    cargo_base = ["--offline", "--locked", "--manifest-path", frozen / "trillionnium/Cargo.toml",
                  "--target-dir", target]
    # Pre-overlay full original focussed unit suite; no candidate callback is yet installed.
    run(["cargo", "test", *cargo_base, "-p", "trnm-crypto-primitives", "--lib", "pon_work::tests"],
        out, "original-pon-work", cwd=frozen)
    verifier_sha, example_sha = overlay(frozen)
    summary = {}
    for backend in ("direct", "selfhost"):
        lib = out / (backend + ".so")
        with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
            assert native.exports == {"f0"}
            shutil.copyfile(native.library, lib)
            assert digest_file(lib) == native.artifact_sha256
            (out / (backend + "-build-receipt.json")).write_text(json.dumps(native.receipt, default=str) + "\n")
        run(["cargo", "rustc", *cargo_base, "-p", "trnm-pon-node", "--example", "w1_tile_fixture",
             "--", "-C", f"link-arg={lib}"],
            out, backend + "-build", cwd=frozen)
        exe = target / "debug/examples/w1_tile_fixture"
        shutil.copyfile(exe, out / (backend + "-fixture-bin"))
        results = {mode: run([exe, mode], out, backend + "-" + mode, cwd=frozen,
                             input=previous_input, timeout=60)
                   for mode in ("rust-control", "native-tile")}
        old, new = results["rust-control"], results["native-tile"]
        assert old.stdout == new.stdout and len(new.stdout) == 3_670_016 and DIGEST(new.stdout) == ARCHIVE_ROWS
        assert old.stderr == new.stderr and new.stderr.count(b"PACKET ") == 7
        summary[backend] = {"native": digest_file(lib), "binary": digest_file(exe),
                            "raw_rows": DIGEST(new.stdout), "events_results_cancellation": DIGEST(new.stderr),
                            "verified_packets": 7, "complete_native_calls": 7 * 512,
                            "cancelled_prefix_calls": 7 * (0 + 255 + 511 + 0 + 512 + 512),
                            "observed_cancellations": 42}
    receipt = {"status":"PASS_DISPOSABLE_FULLLIMB_NATIVE_TILE", "source_git":HEAD,
               "archive_id":15839417689, "archive_sha256":previous.ARCHIVE, "report_sha256":report_sha,
               "packet_sha256":[DIGEST(p) for p in packets], "frozen_source_sha256":digest_file(git_archive),
               "instrumented_verifier_sha256":verifier_sha,"fixture_source_sha256":example_sha,
               "host_service_qualified":False,"four_second_qualified":False,"coverage":summary}
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))

if __name__ == "__main__":
    main()
