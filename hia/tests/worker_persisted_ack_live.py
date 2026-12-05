"""Actual on-demand stock HIA after original journal load and task admission."""
import hashlib
import os
import selectors
import subprocess
import time

from hia.tests import worker_persisted_ack_frame as frame
from hia.tests import worker_persisted_ack_typed as ack1
from hia.tests import worker_persisted_ack_slots as slots
from hia.tests import worker_persisted_ack_span as span
from hia.tests.native_support import NativeModule

ERROR = "tests_journal_security::nonregular_ack_path_is_an_error_not_empty_history"
REQ = b"HIA_ACK_LIVE_REQ "
RESULT = (span.MARK,slots.ROW,slots.PARSE)
LIMIT = 128 * 1024


def command(binary,case,mode,*,framing=False,typing=False):
    allowed = (*span.CASES,ERROR,frame.CAP,frame.CORRUPT) if framing else (*span.CASES,ERROR)
    if typing:
        allowed=(*allowed,ack1.PROFILE)
    if case not in allowed:
        raise ValueError("not one frozen owned ACK fixture")
    environment={k:v for k,v in os.environ.items() if k not in ("TRNM_TEST_CAPTURE_TX_RECEIPT","TRNM_TEST_ACK_FRAME","TRNM_TEST_ACK_TYPED")}
    environment.update(TRNM_TEST_ACK_SPAN=mode,TRNM_TEST_ACK_SLOTS=mode)
    if framing:
        environment["TRNM_TEST_ACK_FRAME"]=mode
    if typing:
        environment["TRNM_TEST_ACK_TYPED"]="1"
    return [binary,"--exact",case,"--nocapture","--test-threads=1"],environment


def marker(line,case,labels):
    for mark in labels:
        left,present,right=line.partition(mark)
        if present:
            if left not in (b"",f"test {case} ... ".encode()):
                raise ValueError("original ACK fixture event origin changed")
            return mark,right
    return None


def passed(log):
    return b"running 1 test\n" in log and b"1 passed; 0 failed" in log


def original(binary,root,case,*,framing=False,typing=False):
    argv,env=command(binary,case,"capture",framing=framing,typing=typing)
    labels=(*RESULT,frame.MARK,frame.FALLBACK) if framing else RESULT
    if typing:
        labels=(*labels,ack1.MARK)
    result=subprocess.run(argv,cwd=root,env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=20)
    if (result.returncode or result.stderr or len(result.stdout)>LIMIT or not passed(result.stdout)
            or REQ in result.stdout):
        raise ValueError((result.stdout+result.stderr)[-2500:].decode(errors="replace"))
    return [v for line in result.stdout.splitlines() if (v:=marker(line,case,labels)) is not None]


def call_span(native,raw,seconds):
    raw.decode("utf-8",errors="strict")
    r=native.call("f0",(raw,span.OUT,span.WORK),timeout=seconds).require_returned()
    input_after,out,work=r.arguments
    if input_after!=raw or work!=span.WORK:
        raise ValueError("native ACK span changed held bytes")
    if r.value==1 and out==span.OUT:
        return bytes((1,0,0,0,0))
    if r.value!=0 or out[4:]!=span.OUT[4:]:
        raise ValueError("native ACK span refused a qualified string")
    start=int.from_bytes(out[:2],"little")
    length=int.from_bytes(out[2:4],"little")
    if not 0<length<=len(raw)-start:
        raise ValueError("native ACK span outside the actual original string")
    raw[:start].decode("utf-8")
    raw[start:start+length].decode("utf-8")
    return b"\0"+out[:4]


def call_latch(native,raw,seconds):
    r=native.call("f0",(raw,slots.OUT,slots.WORK),timeout=seconds).require_returned()
    input_after,out,work=r.arguments
    if r.value or input_after!=raw or out[3:]!=slots.OUT[3:] or work!=slots.WORK:
        raise ValueError("native ACK latch altered an input or refused a qualified state")
    if out[0]>3 or out[1]>3 or out[2]>1:
        raise ValueError("native ACK latch invalid output")
    return out[:3]


def serve(binary,root,case,expected,native_span,native_slots,*,native_frame=None,native_typed=None):
    framing=native_frame is not None
    labels=(*RESULT,frame.MARK,frame.FALLBACK) if framing else RESULT
    typing=native_typed is not None
    if typing:
        labels=(*labels,ack1.MARK)
    argv,env=command(binary,case,"ondemand",framing=framing,typing=typing)
    deadline=time.monotonic()+25
    requests=[]; observed=[]; buffered=b""; log=bytearray()
    request_kind={span.MARK:b"S",slots.ROW:b"L"}
    if framing:
        request_kind[frame.MARK]=b"F"
    if typing:
        request_kind[ack1.MARK]=b"T"
    expected_requests=[]
    for mark,line in expected:
        if mark in request_kind:
            raw=bytes.fromhex(line.split(b":",1)[0].decode())
            if mark!=ack1.MARK or len(raw)<=2048:
                expected_requests.append((request_kind[mark],raw))

    def remaining():
        delta=deadline-time.monotonic()
        if delta<=0:
            raise TimeoutError("owned ACK fixture deadline expired")
        return delta

    with subprocess.Popen(argv,cwd=root,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as child:
        try:
            with selectors.DefaultSelector() as sel:
                sel.register(child.stdout,selectors.EVENT_READ,"out")
                sel.register(child.stderr,selectors.EVENT_READ,"err")
                os.set_blocking(child.stdin.fileno(),False)
                seen_bytes=0
                while sel.get_map():
                    ready=sel.select(remaining())
                    if not ready:
                        raise TimeoutError("owned ACK pipe timed out")
                    for key,_ in ready:
                        chunk=os.read(key.fd,4096)
                        if not chunk:
                            sel.unregister(key.fileobj)
                            continue
                        if key.data=="err":
                            raise ValueError(f"unexpected retained Worker fixture stderr: {chunk[:250]!r}")
                        seen_bytes+=len(chunk)
                        if seen_bytes>LIMIT:
                            raise ValueError("retained ACK trace extent exceeded")
                        lines=(buffered+chunk).split(b"\n")
                        buffered=lines.pop()
                        if len(buffered)>(18000 if framing else 17000):
                            raise ValueError("retained ACK request extent exceeded")
                        for line in lines:
                            v=marker(line,case,(REQ,*labels))
                            limit=18000 if framing and v is not None and v[0]==frame.MARK else 17000
                            if len(line)>limit:
                                raise ValueError("retained ACK response extent exceeded")
                            if v is None:
                                log.extend(line+b"\n")
                                continue
                            mark,data=v
                            if mark!=REQ:
                                observed.append((mark,data))
                                if len(observed)>len(expected):
                                    raise ValueError("unexpected extra original normalization or row")
                                continue
                            raw_id,kind,count,digest,encoded=data.split(b":")
                            raw=bytes.fromhex(encoded.decode("ascii"))
                            ordinal=len(requests)
                            if (ordinal>=len(expected_requests) or raw_id!=str(ordinal).encode()
                                    or kind!=expected_requests[ordinal][0]
                                    or (frame.stable(raw) if framing and kind in (b"F",b"T") else raw)
                                    != (frame.stable(expected_requests[ordinal][1])
                                        if framing and kind in (b"F",b"T") else expected_requests[ordinal][1])
                                    or count!=str(len(raw)).encode()
                                    or hashlib.sha256(raw).hexdigest().encode()!=digest
                                    or encoded!=raw.hex().encode()
                                    or not (kind==b"S" and len(raw)<=8192 or kind==b"L" and len(raw)==3
                                            or framing and kind==b"F" and len(raw)<=8192
                                            or typing and kind==b"T" and len(raw)<=2048)):
                                raise ValueError("owned ACK request has wrong bounded identity")
                            # The response is computed from the actual fresh request, not
                            # a replay or the captured old comparison output.
                            if typing and kind==b"T":
                                response=ack1.answer(native_typed,raw,min(3,remaining()))
                            elif framing and kind==b"F":
                                response=frame.answer(native_frame,raw,min(3,remaining()))
                            elif kind==b"S":
                                response=call_span(native_span,raw,min(3,remaining()))
                            else:
                                response=call_latch(native_slots,raw,min(3,remaining()))
                            remaining()
                            reply=b":".join((raw_id,kind,digest,response.hex().encode()))+b"\n"
                            if os.write(child.stdin.fileno(),reply)!=len(reply):
                                raise ValueError("short retained ACK response")
                            requests.append((kind,raw,response))
            if framing:
                actual_frames=[frame.observation(record) for mark,record in observed if mark==frame.MARK]
                if actual_frames!=[(raw,response[1:]) for kind,raw,response in requests
                                   if kind==b"F" and response[0]==0]:
                    raise ValueError("original owner did not consume the same fresh framed bytes")
            if typing:
                actual_typed=[ack1.observe(record)[0] for mark,record in observed if mark==ack1.MARK]
                if [raw for raw in actual_typed if len(raw)<=2048]!=[
                        raw for kind,raw,_ in requests if kind==b"T"]:
                    raise ValueError("original typed ACK consumer changed the current raw row")
                def normalize(events):
                    return [(mark,ack1.stable_event(record) if mark==ack1.MARK else record)
                            for mark,record in frame.stable_trace(events)]
                events_exact=normalize(observed)==normalize(expected)
            else:
                events_exact=(frame.stable_trace(observed)==frame.stable_trace(expected)
                              if framing else observed==expected)
            if (child.wait(timeout=remaining()) or buffered or not events_exact
                    or len(requests)!=len(expected_requests) or not passed(log)):
                raise ValueError(f"actual native ACK consumption differs from original: {log[-1000:]!r}")
        finally:
            child.stdin.close()
            if child.poll() is None:
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
    return requests


def verify(binary,root):
    cases=(*span.CASES,ERROR)
    old=[original(binary,root,c) for c in cases]
    totals=[sum(mark==label for trace in old for mark,_ in trace) for label in RESULT]
    if totals!=[12,8,14] or old[-1]:
        raise ValueError("wrong exact ACK baseline counts or original error accepted")
    for stock in ("direct","selfhost"):
        digest=hashlib.sha256()
        counts={b"S":0,b"L":0}
        with NativeModule(span.SOURCE,byte_exports=("f0",),backend=stock) as s, NativeModule(
                slots.SOURCE,byte_exports=("f0",),backend=stock) as l:
            for case,expected in zip(cases,old,strict=True):
                for kind,raw,reply in serve(binary,root,case,expected,s,l):
                    counts[kind]+=1
                    digest.update(kind+len(raw).to_bytes(2,"little")+raw+reply)
            if counts!={b"S":12,b"L":8}:
                raise ValueError("owned ACK on-demand receipt counts differ")
            print(f"{stock} ack_live_span={s.artifact_sha256} ack_live_slots={l.artifact_sha256} "
                  f"cases=6 original_error=1 lazy_calls=14 spans=12 latch=8 "
                  f"ack_live_sha256={digest.hexdigest()}",flush=True)
