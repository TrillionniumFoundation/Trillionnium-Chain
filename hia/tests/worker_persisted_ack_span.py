"""Exact original acknowledged journal span and recovery consumer proof."""
import hashlib
import os
from pathlib import Path
import subprocess

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/persisted_ack_span.hepta"
LEAF = Path(__file__).with_name("rust_worker_persisted_ack_span.rs")
ANCHOR = b"fn normalize_persisted_tx_hash(hash: Option<String>) -> Option<String> {\n"
LIMIT = b"\npub(crate) fn persisted_ack_hashes_for_task("
START = b"        let mut trimmed = value\n"
PEEL = b"            trimmed = trimmed[start..end].to_string();\n"
TAIL = b"        if trimmed.is_empty() {\n"
BEGIN = b"""        let mode = std::env::var("TRNM_TEST_ACK_SPAN").unwrap_or_default();
        let trimmed = if (mode == "native" || mode == "ondemand") && value.len() <= 8192 {
            hia_ack_native_span(&value)
        } else {
        let mut origin = if mode == "capture" {
            value.char_indices().find(|(_, c)| {
                !(c.is_whitespace() || c.is_control() || is_invisible_filler(*c))
            }).map(|(p, _)| p).unwrap_or(0)
        } else { 0 };
"""
ADD = b"            origin += start;\n"
END = b"""        if mode == "capture" && value.len() <= 8192 {
            hia_ack_span_observation(&value,origin,&trimmed);
        }
        trimmed
        };
"""
CASES = tuple("tests::persisted_ack_hashes_for_task_" + suffix for suffix in (
    "merges_hashes_across_failed_resume_attempts",
    "ignores_blank_wrapped_hash_entries",
    "ignores_newer_other_task_records",
    "canonicalizes_legacy_wrapped_hex_receipts",
    "canonicalizes_shell_escaped_quote_wrapped_hex_receipts",
    "extracts_tx_hash_from_receipt_blob_entries",
))
MATRIX = "hia_worker_original_persisted_ack_span_matrix"
LARGE = "hia_worker_original_persisted_ack_span_outside_bound"
MARK = b"HIA_ACK_SPAN "
OUT, WORK = b"\xa5"*9, b"\xc7"*17


def overlay(source):
    left = source.index(ANCHOR)
    right = source.index(LIMIT,left)
    section = source[left:right]
    edited = section
    for anchor, add in ((START,BEGIN),(PEEL,ADD),(TAIL,END)):
        if edited.count(anchor) != 1:
            raise ValueError("exact Worker acknowledgement normalization changed")
        edited = edited.replace(anchor, add+anchor)
    check = edited
    for addition in (BEGIN,ADD,END):
        if check.count(addition) != 1:
            raise ValueError("unexpected Worker acknowledgement overlay change")
        check = check.replace(addition,b"")
    if check != section:
        raise ValueError("ack overlay did not recover exact original")
    return source[:left]+edited+source[right:]+LEAF.read_bytes()


def observe(binary,root,case,mode,payload=b""):
    if case not in (*CASES,MATRIX):
        raise ValueError("not an exact fixed Worker ACK test")
    env={k:v for k,v in os.environ.items() if k!="TRNM_TEST_CAPTURE_TX_RECEIPT"}
    env["TRNM_TEST_ACK_SPAN"]=mode
    got=subprocess.run([binary,"--exact",case,"--nocapture","--test-threads=1"],
                       input=payload,cwd=root,env=env,capture_output=True,timeout=40)
    if (got.returncode or got.stderr or len(got.stdout)>512*1024
            or b"running 1 test" not in got.stdout or b"1 passed; 0 failed" not in got.stdout):
        raise ValueError((got.stdout+got.stderr)[-4500:].decode(errors="replace"))
    rows=[]
    for line in got.stdout.splitlines():
        if MARK in line:
            before,_,field=line.partition(MARK)
            if before not in (b"",f"test {case} ... ".encode()):
                raise ValueError("not an original acknowledgement observation")
            raw,pos,span=field.split(b":")
            raw,span,start=bytes.fromhex(raw.decode()),bytes.fromhex(span.decode()),int(pos)
            if (not 0<=start<=len(raw)<=8192 or raw[start:start+len(span)]!=span
                    or not span and start!=0):
                raise ValueError("invalid original acknowledgement boundary")
            rows.append((raw,start,span))
    if not rows:
        raise ValueError("missing actual Worker acknowledgement spans")
    return rows


def corpus():
    whitespace = tuple(chr(n) for n in (9,10,11,12,13,32,133,160,5760,*range(8192,8203),
                                        8232,8233,8239,8287,12288))
    control = tuple(chr(n) for n in (*range(32),*range(127,160)))
    fillers = tuple(chr(n) for n in (0x00ad,0x034f,0x061c,0x180e,0x200b,0x200c,0x200d,
                                     0x200e,0x200f,*range(0x2060,0x2065),*range(0x2066,0x206a),
                                     0xfe0e,0xfe0f,0xfeff))
    values = ["","opaque-é🪐","commit-old","—plain—","é\u0301",
              "x"*8192,"é"*4096]
    for c in sorted(set(whitespace+control+fillers+("界","\u2061","\u202f","\ufeff"))):
        values += [c+"ack-value"+c,c*2,"a"+c+"b"]
    quotes = ('"', "'", "`", "“", "”", "‘", "’", "«", "»", "‹", "›",
              "〈", "〉", "《", "》", "⟨", "⟩", "「", "」", "『", "』")
    for left in quotes:
        for right in quotes:
            values.extend(["\\ "+left+" ack "+right+" \\",
                           f" \\{left}opaque-value\\{right} ",
                           f"\\{left} \\{right}",
                           f"\\{left}\\{left}ack-value\\{right}\\{right}",
                           f"\\{left}\\{right}"])
    return [v.encode("utf-8") for v in values]


def native_spans(native,rows):
    replay=[]
    for offset in range(0,len(rows),96):
        batch=rows[offset:offset+96]
        results=native.call_many([("f0",(raw,OUT,WORK)) for raw,_,_ in batch],timeout=25)
        for (raw,a,span),r in zip(batch,results,strict=True):
            r.require_returned()
            want=a.to_bytes(2,"little")+len(span).to_bytes(2,"little")+OUT[4:] if span else OUT
            if (r.value,r.arguments)!=(0 if span else 1,[raw,want,WORK]):
                raise ValueError("native ACK differs from whole original normalization "+repr(raw[:80]))
            # Route the *native bytes*, never the old native-parity oracle.
            if r.value==0:
                at=int.from_bytes(r.arguments[1][:2],"little")
                n=int.from_bytes(r.arguments[1][2:4],"little")
            else:
                at=n=0
            replay.append(f"{r.arguments[0].hex()}:{at}:{n}\n".encode())
    return b"".join(replay)


def verify(binary,root):
    generated=corpus()
    expected=observe(binary,root,MATRIX,"capture",b"".join(raw.hex().encode()+b"\n" for raw in generated))
    if [r[0] for r in expected]!=generated:
        raise ValueError("generated original ACK corpus identity differs")
    fixtures=[observe(binary,root,case,"capture") for case in CASES]
    large = subprocess.run([binary,"--exact",LARGE,"--nocapture","--test-threads=1"],
                           input=b"", cwd=root,env={**{k:v for k,v in os.environ.items()
                           if k!="TRNM_TEST_CAPTURE_TX_RECEIPT"},"TRNM_TEST_ACK_SPAN":"native"},capture_output=True,timeout=15)
    if (large.returncode or large.stderr or MARK in large.stdout
            or b"running 1 test" not in large.stdout or b"1 passed; 0 failed" not in large.stdout):
        raise ValueError("complete oversized original ACK did not remain on original path")
    if not any(span==b"commit-old" for rows in fixtures for _,_,span in rows):
        raise ValueError("old opaque committed receipt fixture was not exercised")
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            native_spans(native,expected)
            for case, rows in zip(CASES,fixtures,strict=True):
                payload=native_spans(native,rows)
                if observe(binary,root,case,"native",payload)!=rows or len(payload.splitlines())!=len(rows):
                    raise ValueError("own original journal consumer did not use every native span")
            controls=((b"x"*8193,OUT),(b"\xff",OUT),(b"ack",OUT[:3]))
            for (raw,out),r in zip(controls,native.call_many(
                    [("f0",(raw,out,WORK)) for raw,out in controls]),strict=True):
                r.require_returned()
                if (r.value,r.arguments)!=(2,[raw,out,WORK]):
                    raise ValueError("native ACK refusal modified owned bytes")
            print(f"{stock} ack_span_native_sha256={native.artifact_sha256} "
                  f"generated={len(expected)} file_backed_cases={len(fixtures)} "
                  f"file_backed_spans={sum(map(len,fixtures))} "
                  f"corpus_sha256={hashlib.sha256(b''.join(raw+span for raw,_,span in expected)).hexdigest()}",
                  flush=True)
