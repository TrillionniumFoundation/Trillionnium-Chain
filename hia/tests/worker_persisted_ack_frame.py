"""Drive frozen ACK deserialization on WJF1 ranges from its owned raw snapshot."""
from hashlib import sha256
from pathlib import Path
import re

from hia.tests.native_support import NativeModule
from hia.tests import worker_persisted_ack_span as span, worker_persisted_ack_slots as slots

SOURCE = span.SOURCE.with_name("journal_line_frame.hepta")
LEAF = Path(__file__).with_name("rust_worker_persisted_ack_frame.rs")
JOURNAL = Path("trillionnium/crates/trnm-worker-agent/src/worker_journal.rs")
MARK = b"HIA_ACK_FRAME "
FALLBACK = b"HIA_ACK_FRAME_FALLBACK "
CORRUPT = "tests_journal_security::corrupt_ack_refuses_flush_before_any_adapter_or_progress"
CAP = "hia_worker_original_ack_snapshot_live_cap"
OUT, WORK = b"\xa5"*780, b"\xc7"*11
SITE = b"fn load_ack_records(ack_log: &Path) -> Result<Vec<AckRecord>> {\n"
ARM = b"""    #[cfg(test)]
    if let Ok(mode) = std::env::var("TRNM_TEST_ACK_FRAME") {
        if mode == "capture" || mode == "ondemand" {
            let snapshot = worker_journal::read_raw(ack_log)?;
            return hia_ack_decode_owned_snapshot(&snapshot,&mode);
        }
    }
"""
PARSER = b'''    std::str::from_utf8(bytes)?
        .lines()
        .filter(|line| !line.trim().is_empty())
        .map(|line| serde_json::from_str(line).context("invalid worker journal record"))
        .collect()
'''


# These are independently rerun frozen fixtures whose original journal writer
# uses now_ms(). Erase only decimal digits of the first serialized field for
# comparing runs, with exactly the same byte width. Never send this view to
# HIA or Serde; the broker separately binds all actual bytes for each run.
STAMP = re.compile(rb'(?m)^([ \t]*\{"ts_unix_ms":)([0-9]+)(?=,)')


def stable(raw):
    return STAMP.sub(lambda m: m[1] + b"0"*len(m[2]),raw)


def observation(data):
    text,frame=data.split(b":")
    return bytes.fromhex(text.decode()),bytes.fromhex(frame.decode())


def stable_trace(events):
    return [(mark,stable(raw).hex().encode()+b":"+geom.hex().encode())
            if mark==MARK else (mark,data)
            for mark,data in events
            for raw,geom in (observation(data) if mark==MARK else (b"",b""),)]


def overlay(source,root):
    journal=(root/JOURNAL).read_bytes()
    if ((span.ROOT/JOURNAL).read_bytes()!=journal or journal.count(PARSER)!=1
            or b"decode(&read_raw(path)?)" not in journal or source.count(SITE)!=1):
        raise ValueError("original ACK file owner or original full typed parser changed")
    changed=source.replace(SITE,SITE+ARM)
    if changed.count(ARM)!=1 or changed.replace(ARM,b"")!=source:
        raise ValueError("unexpected non-ACK change in original overlay")
    return changed+LEAF.read_bytes()+LEAF.with_name("rust_worker_persisted_ack_typed.rs").read_bytes()


def answer(native,raw,seconds):
    result=native.call("f0",(raw,OUT,WORK),timeout=seconds).require_returned()
    owned,out,work=result.arguments
    if owned!=raw or work!=WORK:
        raise ValueError("native journal framing changed source or scratch")
    if result.value==0xfffffffe and out==OUT:
        return b"\1"
    written=result.value
    if not 8<=written<=776 or out[written:]!=OUT[written:] or out[:4]!=b"WJF1":
        raise ValueError("native journal framing refused admitted input")
    count=int.from_bytes(out[4:8],"little")
    if count>64 or written!=8+12*count:
        raise ValueError("invalid exact native journal frame extent")
    return b"\0"+out[:written]


def verify(binary,root):
    from hia.tests import worker_persisted_ack_live as live
    cases=(*span.CASES,live.ERROR,CORRUPT,CAP)
    baseline=[live.original(binary,root,c,framing=True) for c in cases]
    if baseline[-3] or [m for m,_ in baseline[-2]]!=[MARK] or [
            m for m,_ in baseline[-1]]!=[MARK,FALLBACK] or baseline[-1][1][1]!=b"8193":
        raise ValueError("old ACK file error, full JSON refusal, or cap baseline differs")
    for stock in ("direct","selfhost"):
        receipt=sha256()
        actual=sha256()
        totals={b"F":0,b"S":0,b"L":0}
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as f, NativeModule(
                span.SOURCE,byte_exports=("f0",),backend=stock) as s, NativeModule(
                slots.SOURCE,byte_exports=("f0",),backend=stock) as l:
            for case,observed in zip(cases,baseline,strict=True):
                requests=live.serve(binary,root,case,observed,s,l,native_frame=f)
                wanted=([b"F"] if case in (CORRUPT,CAP) else [] if case==live.ERROR else None)
                if wanted is not None and [kind for kind,_,_ in requests]!=wanted:
                    raise ValueError("old whole-file boundary yielded extra native work")
                for kind,raw,response in requests:
                    totals[kind]+=1
                    size=len(raw).to_bytes(2,"little")
                    actual.update(kind+size+raw+response)
                    receipt.update(kind+size+(stable(raw) if kind==b"F" else raw)+response)
            if totals!={b"F":8,b"S":12,b"L":8}:
                raise ValueError("wrong exact ACK framing and lazy recovery counts")
            print(f"{stock} ack_frame={f.artifact_sha256} file_normal=6 framing=8 span=12 latch=8 "
                  f"nonregular=0 corrupt_frames=1 cap=8192 fallback=8193 stable_trace_sha256={receipt.hexdigest()} raw_trace_sha256={actual.hexdigest()}",
                  flush=True)
