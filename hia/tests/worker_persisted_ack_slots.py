"""Differential for actual original journal reverse recovery, not its I/O."""
import hashlib
import os
from pathlib import Path
import subprocess

from hia.tests.native_support import NativeModule
from hia.tests import worker_persisted_ack_span as span

SOURCE = span.SOURCE.with_name("persisted_ack_slots.hepta")
LEAF = Path(__file__).with_name("rust_worker_persisted_ack_slots.rs")
ANCHOR = b"pub(crate) fn persisted_ack_hashes_for_task("
LIMIT = b"\nfn backoff_delay_ms("
LOOP = b"    for ack in load_ack_records(ack_log)?.into_iter().rev() {\n"
BEFORE = b"        if hashes.commit_tx_hash.is_none() {\n"
AFTER = b"        if hashes.commit_tx_hash.is_some() && hashes.reveal_tx_hash.is_some() {\n"
COMMIT = b"            hashes.commit_tx_hash = normalize_persisted_tx_hash(ack.commit_tx_hash);\n"
REVEAL = b"            hashes.reveal_tx_hash = normalize_persisted_tx_hash(ack.reveal_tx_hash);\n"
INIT = b"""    let hia_ack_mode = std::env::var("TRNM_TEST_ACK_SLOTS").unwrap_or_default();
    let mut hia_next_slots = 3u8;
"""
ARM = b"""        if hia_ack_mode == "native" || hia_ack_mode == "ondemand" {
            let requested = hia_next_slots;
            let prefilled = hia_ack_filled(&hashes);
            let commit = if requested & 1 != 0 {
                hia_ack_slot_parse(1, ack.commit_tx_hash)
            } else { None };
            let reveal = if requested & 2 != 0 {
                hia_ack_slot_parse(2, ack.reveal_tx_hash)
            } else { None };
            let present = u8::from(commit.is_some()) | (u8::from(reveal.is_some()) << 1);
            let [take,next,stop] = hia_ack_native_slots([prefilled,requested,present]);
            if take & 1 != 0 {
                assert!(hashes.commit_tx_hash.is_none());
                hashes.commit_tx_hash = Some(commit.expect("native accepted original commit receipt"));
            }
            if take & 2 != 0 {
                assert!(hashes.reveal_tx_hash.is_none());
                hashes.reveal_tx_hash = Some(reveal.expect("native accepted original reveal receipt"));
            }
            hia_next_slots = next;
            if stop != 0 { break; }
            continue;
        }
        let hia_before = hia_ack_filled(&hashes);
        let mut hia_called = 0u8;
"""
COMMIT_TEST = b"""            if hia_ack_mode == "capture" {
                hia_called |= 1;
                hashes.commit_tx_hash = hia_ack_slot_parse(1, ack.commit_tx_hash);
            } else {
""" + COMMIT + b"            }\n"
REVEAL_TEST = b"""            if hia_ack_mode == "capture" {
                hia_called |= 2;
                hashes.reveal_tx_hash = hia_ack_slot_parse(2, ack.reveal_tx_hash);
            } else {
""" + REVEAL + b"            }\n"
OBSERVE = b"""        if hia_ack_mode == "capture" {
            hia_ack_slots_observe(hia_before, hia_called, &hashes);
        }
"""
ROW = b"HIA_ACK_SLOT_ROW "
PARSE = b"HIA_ACK_SLOT_PARSE "
COUNTS = (2,1,2,1,1,1)
ORDER = ((1,2,1),(1,2),(1,2,1),(1,2),(1,2),(1,2))
OUT, WORK = b"\xa5"*7,b"\xcb"*11


def overlay(source):
    first=source.index(ANCHOR)
    last=source.index(LIMIT,first)
    original=source[first:last]
    # The original task gate must remain before the native row branch.
    fixed=b"        if ack.task_id != task_id {\n            continue;\n        }\n"+BEFORE
    if original.count(fixed)!=1:
        raise ValueError("original ACK task and reverse-selection gate changed")
    changed=original
    replacements=((LOOP,INIT+LOOP),(BEFORE,ARM+BEFORE),(COMMIT,COMMIT_TEST),
                  (REVEAL,REVEAL_TEST),(AFTER,OBSERVE+AFTER))
    for left,right in replacements:
        if changed.count(left)!=1:
            raise ValueError("exact original ACK recovery branch changed")
        changed=changed.replace(left,right)
    check=changed
    for left,right in reversed(replacements):
        if check.count(right)!=1:
            raise ValueError("unexpected original ACK slot splice")
        check=check.replace(right,left)
    if check!=original:
        raise ValueError("could not restore independent original ACK slot logic")
    return source[:first]+changed+source[last:]+LEAF.read_bytes()


def invoke(binary,root,case,mode,payload=b""):
    if case not in span.CASES:
        raise ValueError("not an exact Worker receipt recovery fixture")
    env={k:v for k,v in os.environ.items()
         if k not in ("TRNM_TEST_ACK_SPAN","TRNM_TEST_CAPTURE_TX_RECEIPT")}
    env["TRNM_TEST_ACK_SLOTS"]=mode
    got=subprocess.run([binary,"--exact",case,"--nocapture","--test-threads=1"],
                       input=payload,cwd=root,env=env,capture_output=True,timeout=40)
    if (got.returncode or got.stderr or len(got.stdout)>65536
            or b"running 1 test" not in got.stdout or b"1 passed; 0 failed" not in got.stdout):
        raise ValueError((got.stdout+got.stderr)[-3000:].decode(errors="replace"))
    ordered=[]
    for line in got.stdout.splitlines():
        for marker in (ROW,PARSE):
            left,found,right=line.partition(marker)
            if not found: continue
            if left not in (b"",f"test {case} ... ".encode()):
                raise ValueError("unmatched old acknowledgement order marker")
            if marker==PARSE:
                lane=int(right)
                if lane not in (1,2): raise ValueError("invalid original parse bit")
                ordered.append(lane)
            else:
                bits=tuple(bytes.fromhex(x.decode()) for x in right.split(b":"))
                if len(bits)!=2 or any(len(p)!=3 for p in bits):
                    raise ValueError("invalid observed original record")
                ordered.append(bits)
    return ordered


def native_result(native,frames):
    rows=[]
    answers=native.call_many([("f0",(raw,out,WORK)) for raw,out,_ in frames],timeout=20)
    for (raw,out,rc),r in zip(frames,answers,strict=True):
        r.require_returned()
        if r.value!=rc or r.arguments[0]!=raw or r.arguments[2]!=WORK:
            raise ValueError("changed bounded ACK receipt mask input")
        emitted=r.arguments[1]
        if rc:
            if emitted!=out: raise ValueError("refused ACK latch wrote output")
        elif emitted[3:]!=out[3:] or len(emitted)!=len(out):
            raise ValueError("bounded ACK latch wrote past result")
        rows.append(emitted[:3] if rc==0 else b"")
    return rows


def control(native):
    frames=[]; expected=[]
    for old in range(5):
        for requested in range(5):
            for present in range(5):
                ok=old<3 and requested==(3^old) and present<=3 and not old&present
                frames.append((bytes((old,requested,present)),OUT,0 if ok else 1))
                remain=requested^present
                expected.append(bytes((present,remain,int(remain==0))) if ok else b"")
    frames.extend(((b"",OUT,1),(b"\x00\x03",OUT,1),(b"\x00\x03\x00\x00",OUT,1),
                   (b"\x00\x03\x00",OUT[:2],2),(b"\xff\x03\x00",OUT,1)))
    expected.extend([b""]*5)
    if native_result(native,frames)!=expected:
        raise ValueError("native ACK latch exhaustive finite mask differs")


def verify(binary,root):
    results=[invoke(binary,root,case,"capture") for case in span.CASES]
    for trace,count,order in zip(results,COUNTS,ORDER,strict=True):
        if len([r for r in trace if isinstance(r,tuple)])!=count or tuple(
                r for r in trace if isinstance(r,int))!=order:
            raise ValueError("frozen Worker matching-row/normalization order changed")
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            control(native)
            digest=hashlib.sha256()
            for case,trace in zip(span.CASES,results,strict=True):
                rows=[r for r in trace if isinstance(r,tuple)]
                decisions=native_result(native,[(frame,OUT,0) for frame,_ in rows])
                if [want for _,want in rows]!=decisions:
                    raise ValueError("native ACK match changed old owned slot selection")
                payload=b"".join(f"{frame.hex()}:{decision.hex()}\n".encode()
                                 for (frame,_),decision in zip(rows,decisions,strict=True))
                if invoke(binary,root,case,"native",payload)!=trace:
                    raise ValueError("native masks changed actual original lazy resolution")
                digest.update(payload)
            print(f"{stock} ack_slots_sha256={native.artifact_sha256} "
                  f"real_file_cases=6 matched_rows={sum(COUNTS)} lazy_normalizations={sum(map(len,ORDER))} "
                  f"bounded_pure_cases=130 trace_sha256={digest.hexdigest()}",flush=True)
