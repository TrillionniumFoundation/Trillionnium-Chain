"""Exact retained Rust loops, compiled independently of the HIA implementation."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OWNER = ROOT / "trillionnium/crates/trnm-pon-node/src/store/mempool.rs"
SECTION_HASHES = {
    "original-selection.rs": "202206e37aaf16f65783dfa2eb6430f7bc57ea6b1e79b6aca69d9fd30a764415",
    "original-binding.rs": "fa2b10236074255864f3bf6510c623beba90c3744f071d81a849dff15a8cc195",
    "original-limits.rs": "844cc8d9b721fcaeb83af9b67fac5fca31bdff8be754bf3bde3937370af32fd7",
}


def retained_sections():
    current = OWNER.read_bytes()
    metadata = json.loads((HERE / "original-binding.json").read_text())
    if metadata["source"] != OWNER.relative_to(ROOT).as_posix():
        raise AssertionError("Original owner path differs")
    sections = {}
    for name, expected in SECTION_HASHES.items():
        raw = (HERE / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise AssertionError("Retained original Rust section changed: " + name)
        if metadata["sections"][name] != {"bytes": len(raw), "sha256": expected}:
            raise AssertionError("Original section binding differs: " + name)
        # Surrounding Node adapters may advance. The actual original operations
        # must remain present byte-for-byte, exactly once, in their Rust owner.
        if current.count(raw) != 1:
            raise AssertionError("Current original Rust operation absent/ambiguous: " + name)
        sections[name] = raw
    return sections, hashlib.sha256(current).hexdigest()


def original_source():
    sections, current = retained_sections()
    preamble = br'''
use std::io::{self, BufRead};
#[derive(Clone,PartialEq,Eq)]
enum PoolState { Queued, SequenceConsumed, Expired, Blocked }
struct Row { raw: Vec<u8> }
struct Group { id: [u8;32], status: PoolState, rows: Vec<Row> }
struct Batch { groups: Vec<[u8;32]>, transactions: Vec<Vec<u8>> }
struct Projection { ids: Vec<[u8;32]>, raws: Vec<Vec<u8>> }
fn ensure(ok:bool, reason:&'static str)->Result<(), &'static str> {
    if ok { Ok(()) } else { Err(reason) }
}
fn original_select(groups:Vec<Group>, max_records:usize, max_bytes:usize)->Result<Projection,&'static str> {
'''
    source = preamble + sections["original-limits.rs"] + sections["original-selection.rs"]
    source += br'''
    Ok(Projection { ids, raws })
}
fn original_bind(groups:&[Group], batch:&Batch)->Result<Projection,&'static str> {
'''
    source += sections["original-binding.rs"]
    source += br'''
    Ok(Projection { ids:batch.groups.clone(), raws })
}
fn word(raw:&[u8], pos:usize)->u64 { u64::from_le_bytes(raw[pos..pos+8].try_into().unwrap()) }
fn next(raw:&[u8], pos:&mut usize)->u64 { let n=word(raw,*pos); *pos+=8; n }
fn bytes(raw:&[u8],pos:&mut usize,n:usize)->Vec<u8> { let out=raw[*pos..*pos+n].to_vec(); *pos+=n;out }
fn query(raw:&[u8])->Result<Projection,&'static str> {
    assert_eq!(&raw[..8],b"LPBV1\0\0\0");
    let op=word(raw,8); let max_records=word(raw,16) as usize; let max_bytes=word(raw,24) as usize;
    let count=word(raw,32) as usize;let group_end=word(raw,40) as usize;
    let batch_groups=word(raw,48) as usize; let batch_rows=word(raw,56) as usize;
    let mut pos=64; let mut groups=Vec::new();
    for _ in 0..count {
        let id=bytes(raw,&mut pos,32).try_into().unwrap();
        let status=match next(raw,&mut pos) { 0=>PoolState::Queued,1=>PoolState::SequenceConsumed,2=>PoolState::Expired,3=>PoolState::Blocked,_=>panic!("typed source status") };
        let row_count=next(raw,&mut pos) as usize;
        let mut rows=Vec::new();for _ in 0..row_count { let n=next(raw,&mut pos) as usize; rows.push(Row{raw:bytes(raw,&mut pos,n)}); }
        groups.push(Group{id,status,rows});
    }
    assert_eq!(pos,group_end);
    if op==0 { assert_eq!(pos,raw.len());return original_select(groups,max_records,max_bytes); }
    assert_eq!(op,1);assert_eq!((max_records,max_bytes),(0,0));
    let mut ids=Vec::new();for _ in 0..batch_groups { ids.push(bytes(raw,&mut pos,32).try_into().unwrap()); }
    let mut transactions=Vec::new();for _ in 0..batch_rows { let n=next(raw,&mut pos) as usize;transactions.push(bytes(raw,&mut pos,n)); }
    assert_eq!(pos,raw.len());original_bind(&groups,&Batch{groups:ids,transactions})
}
fn output(p:Projection)->Vec<u8> {
    let bytes=p.raws.iter().map(Vec::len).sum::<usize>();
    let size=32+p.ids.len()*32+p.raws.len()*8+bytes;
    let mut out=Vec::new();for v in [p.ids.len(),p.raws.len(),bytes,size] { out.extend_from_slice(&(v as u64).to_le_bytes()); }
    for id in p.ids { out.extend_from_slice(&id); }
    for raw in p.raws { out.extend_from_slice(&(raw.len() as u64).to_le_bytes());out.extend_from_slice(&raw); }
    out
}
fn hex(raw:&[u8])->String { raw.iter().map(|b|format!("{b:02x}")).collect() }
fn decode(text:&str)->Vec<u8> { assert_eq!(text.len()%2,0);(0..text.len()).step_by(2).map(|n|u8::from_str_radix(&text[n..n+2],16).unwrap()).collect() }
fn main() {
    assert_eq!(usize::BITS,64);
    for line in io::stdin().lock().lines() {
        let raw=decode(&line.unwrap());
        match query(&raw) {
            Ok(p)=>println!("0 {}",hex(&output(p))),
            Err("POOL_BATCH_LIMIT")=>println!("4 -"),
            Err("POOL_BATCH_BINDING")=>println!("5 -"),
            Err(reason)=>panic!("unmapped original refusal: {reason}")
        }
    }
}
'''
    return source, current


def original_results(cases):
    source, before = original_source()
    rustc = os.environ.get("RUSTC", "rustc")
    version = subprocess.check_output([rustc, "--version", "--verbose"], text=True, timeout=15)
    if not version.startswith("rustc 1.95.0 ") or "host: x86_64-unknown-linux-gnu" not in version:
        raise AssertionError("Pinned original Rust 1.95 x86_64 is required")
    with tempfile.TemporaryDirectory(prefix="trnm-batch-original-") as temporary:
        directory = Path(temporary)
        path, binary = directory / "original.rs", directory / "original"
        path.write_bytes(source)
        subprocess.run([rustc, "--edition=2021", "-O", "-Dwarnings", str(path), "-o", str(binary)],
                       capture_output=True, check=True, timeout=60)
        query = "".join(raw.hex() + "\n" for _, raw in cases)
        process = subprocess.run([str(binary)], input=query, capture_output=True, text=True,
                                 check=True, timeout=60)
        result = []
        for row in process.stdout.splitlines():
            code, output = row.split(" ", 1)
            result.append((int(code), b"" if output == "-" else bytes.fromhex(output)))
        receipt = {"rustc_version": version, "source_sha256": hashlib.sha256(source).hexdigest(),
                   "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
                   "owner_source_sha256": before, "cases": len(cases),
                   "stdin_sha256": hashlib.sha256(query.encode()).hexdigest(),
                   "stdout_sha256": hashlib.sha256(process.stdout.encode()).hexdigest(),
                   "returncode": process.returncode, "stderr": process.stderr}
    if len(result) != len(cases) or original_source() != (source, before):
        raise AssertionError("Original Rust result/source interval differs")
    return result, receipt
