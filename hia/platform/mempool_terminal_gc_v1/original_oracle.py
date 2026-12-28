"""Compile the byte-exact current Rust GC loop against immutable observations."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[3]
SOURCE = "trillionnium/crates/trnm-pon-node/src/store/mempool.rs"
HISTORICAL_SOURCE_SHA256 = "9fa3e45e78b637d75d0e1f21b3a93f2b0bf01d17eadde725274dfffd461ab62c"
SOURCE_SHA256 = "87045822c3df2b4faf9f0fae0482cf99796051ec62c00117f2102b9ab76aaee3"
EXTRACTED_SHA256 = "abd3efb08520a790f7db8201266c6af482a057e185a2048d91488bcb9ad7370a"
BEGIN = b"        let mut kept_records = retained;\n"
END = b"        Ok(evictions)\n"
RUST_VERSION = "1.95.0"
RUST_HOST = "x86_64-unknown-linux-gnu"


def extract(raw):
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("original Rust source identity differs")
    if raw.count(BEGIN) != 1 or raw.count(END) != 1:
        raise ValueError("original Rust extraction boundaries are not unique")
    start, end = raw.index(BEGIN), raw.index(END)
    if end <= start:
        raise ValueError("original Rust extraction boundaries are reversed")
    selected = raw[start:end]
    if hashlib.sha256(selected).hexdigest() != EXTRACTED_SHA256:
        raise ValueError("original Rust extracted loop identity differs")
    return selected


def require_pinned_version(raw):
    version = raw.decode("utf-8")
    lines = version.splitlines()
    if (not lines or not lines[0].startswith("rustc " + RUST_VERSION + " ")
            or lines.count("release: " + RUST_VERSION) != 1
            or lines.count("host: " + RUST_HOST) != 1):
        raise ValueError("pinned original Rust 1.95.0 x86_64-unknown-linux-gnu required")
    return version


def file_identity(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def checked_compiler(rustc, out):
    def inspect(argv, name):
        process = subprocess.run(list(map(str, argv)), capture_output=True, check=False, timeout=15)
        (out / (name + ".stdout.raw")).write_bytes(process.stdout)
        (out / (name + ".stderr.raw")).write_bytes(process.stderr)
        if process.returncode:
            raise ValueError("Rust compiler identity command failed: " + name)
        return process.stdout

    version_raw = inspect([rustc, "--version", "--verbose"], "rustc.version")
    version = require_pinned_version(version_raw)
    driver = Path(shutil.which(str(rustc)) or rustc).resolve(strict=True)
    sysroot_raw = inspect([rustc, "--print", "sysroot"], "rustc.sysroot")
    sysroot = Path(sysroot_raw.decode("utf-8").strip()).resolve(strict=True)
    executable = (sysroot / "bin/rustc").resolve(strict=True)
    if inspect([executable, "--version", "--verbose"], "rustc.executable-version") != version_raw:
        raise ValueError("resolved Rust compiler identity differs from the selected driver")
    return {"required_release": RUST_VERSION, "required_host": RUST_HOST,
            "version_verbose": version, "sysroot": str(sysroot),
            "driver": file_identity(driver), "executable": file_identity(executable)}


PRELUDE = r'''
use std::io::{Read, Write};
type Result<T> = std::result::Result<T, &'static str>;
#[derive(PartialEq)]
enum PoolState { Queued, SequenceConsumed, Expired, Blocked }
struct Row { sender: usize, nonce: u64, expiry: u64, raw: Vec<u8> }
struct Group { status: PoolState, rows: Vec<Row> }
struct Limits { max_records: usize, max_bytes: usize }
fn ensure(ok: bool, error: &'static str) -> Result<()> {
    if ok { Ok(()) } else { Err(error) }
}
// One entry is the immutable result of the original chain_nonce read for that
// member. None is STATE_NONCE, not a missing account (which observes Some(0)).
fn chain_nonce(state: &[Option<u64>], sender: usize) -> Result<u64> {
    state[sender].ok_or("STATE_NONCE")
}
fn word(frame: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(frame[offset..offset + 8].try_into().unwrap())
}
fn run(frame: &[u8]) -> Result<(usize, usize, Vec<usize>)> {
    assert_eq!(word(frame, 0), 826492756);
    let height = word(frame, 8);
    let raws = vec![(); word(frame, 16) as usize];
    let total = word(frame, 24) as usize;
    let limits = Limits { max_records: word(frame, 32) as usize,
                          max_bytes: word(frame, 40) as usize };
    let retained = word(frame, 56) as usize;
    let bytes = word(frame, 64) as usize;
    let mut groups = Vec::new();
    let mut observations = Vec::new();
    let mut at = 72;
    for _ in 0..word(frame, 48) {
        let status = match word(frame, at) {
            0 => PoolState::Queued, 1 => PoolState::SequenceConsumed,
            2 => PoolState::Expired, 3 => PoolState::Blocked,
            _ => panic!("invalid oracle domain"),
        };
        let count = word(frame, at + 8);
        at += 16;
        let mut rows = Vec::new();
        for _ in 0..count {
            let sender = observations.len();
            observations.push(if word(frame, at + 32) == 0 {
                Some(word(frame, at + 24))
            } else { None });
            rows.push(Row { sender, raw: vec![0; word(frame, at) as usize],
                            expiry: word(frame, at + 8), nonce: word(frame, at + 16) });
            at += 40;
        }
        groups.push(Group { status, rows });
    }
    assert_eq!(at, frame.len());
    let state = observations.as_slice();
'''

SUFFIX = r'''
    let indices = evictions.iter().map(|selected| {
        groups.iter().position(|group| std::ptr::eq(group, *selected)).unwrap()
    }).collect();
    Ok((kept_records, kept_bytes, indices))
}
fn main() {
    let mut all = Vec::new();
    std::io::stdin().read_to_end(&mut all).unwrap();
    let mut at = 0;
    let mut output = std::io::BufWriter::new(std::io::stdout().lock());
    while at < all.len() {
        let size = u32::from_le_bytes(all[at..at+4].try_into().unwrap()) as usize;
        at += 4;
        match run(&all[at..at+size]) {
            Ok((records, bytes, indices)) => {
                let ids: Vec<String> = indices.iter().map(|v| v.to_string()).collect();
                writeln!(output, "0 {} {} {}", records, bytes, ids.join(",")).unwrap();
            }
            Err(error) => {
                let code = match error {
                    "STATE_NONCE" => 2, "POOL_RECORD_LIMIT" => 3,
                    "POOL_BYTE_LIMIT" => 4, _ => panic!("unexpected original error"),
                };
                writeln!(output, "{}", code).unwrap();
            }
        }
        at += size;
    }
}
'''


def build(output, rustc="rustc"):
    out = Path(output)
    out.mkdir(parents=True, exist_ok=False)
    raw = (ROOT / SOURCE).read_bytes()
    selected = extract(raw)
    try:
        compiler = checked_compiler(rustc, out)
    except ValueError as error:
        (out / "identity-rejection.json").write_text(json.dumps({
            "schema": "trnm.mempool-terminal-gc.original-rust-identity.v1",
            "status": "REFUSED_COMPILER_IDENTITY", "reason": str(error),
            "compilation_started": False,
        }, indent=2, sort_keys=True) + "\n")
        raise
    source = PRELUDE.encode() + selected + SUFFIX.encode()
    path = out / "original_gc.rs"
    path.write_bytes(source)
    (out / "original_loop.rs").write_bytes(selected)
    binary = out / "original_gc"
    argv = [compiler["executable"]["path"], "--edition=2021", "-C", "opt-level=2", "-D", "warnings", str(path), "-o", str(binary)]
    result = subprocess.run(argv, capture_output=True, check=False, timeout=120)
    (out / "rustc.stdout").write_bytes(result.stdout)
    (out / "rustc.stderr").write_bytes(result.stderr)
    receipt = {
        "schema": "trnm.mempool-terminal-gc.original-rust.v1",
        "source": SOURCE, "source_sha256": SOURCE_SHA256,
        "historical_owner_source_sha256": HISTORICAL_SOURCE_SHA256,
        "extracted_bytes": len(selected), "extracted_sha256": hashlib.sha256(selected).hexdigest(),
        "compiled_source_sha256": hashlib.sha256(source).hexdigest(),
        "original_loop_modified": False,
        "state_adapter": "immutable per-member chain_nonce Result observations",
        "argv": argv, "returncode": result.returncode, "compiler": compiler,
    }
    if result.returncode == 0:
        receipt["binary_sha256"] = hashlib.sha256(binary.read_bytes()).hexdigest()
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace"))
    if raw != (ROOT / SOURCE).read_bytes():
        raise ValueError("original source changed during Rust compilation")
    for name in ("driver", "executable"):
        if file_identity(Path(compiler[name]["path"])) != compiler[name]:
            raise ValueError("Rust compiler changed during original-loop compilation")
    return binary, receipt
