"""Private frozen publication consumes stock receipt choices before real appends."""
import hashlib
import os
from pathlib import Path
import selectors
import subprocess
import time
from hia.tests.native_support import NativeModule

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/"hia/src/worker_agent/ack_publish_receipt.hepta"
VERDICT=SOURCE.with_name("ack_flush_verdict.hepta")
INGRESS=ROOT/"hia/src/types/request_status.hepta"
INGRESS_RUST=Path(__file__).with_name("rust_worker_ack_ingress.rs")
INGRESS_TEST="flush_submission::hia_worker_original_ack_ingress_owner"
RUST=Path(__file__).with_name("rust_worker_ack_publish_receipt.rs")
ACTUAL=Path("trillionnium/crates/trnm-worker-agent/src/flush_submission.rs")
TEST="flush_submission::hia_worker_original_ack_publication_owner"
PREFIX=b"HIA_ACK_PUB_"
REQ=b"HIA_ACK_LIVE_REQ "
OUT,WORK=b"\xa5"*9,b"\xc7"*11

def prepare(root):
    target=root/ACTUAL
    raw=target.read_bytes()
    if raw!=(ROOT/ACTUAL).read_bytes():
        raise ValueError("frozen original publication owner differs")
    start=raw.index(b"pub(crate) fn process_submission_record(")
    end=raw.index(b"\nfn submission_args(",start)
    frozen=raw[start:end]
    pairs=((b"run_adapter_with_retry_bounded(",b"hia_ack_fixture_run("),
           (b"let commit_tx_hash_for_ack = stage_tx_hash_for_ack(",
            b"let commit_tx_hash_for_ack = hia_ack_publish_stage("),
           (b"let reveal_tx_hash_for_ack = stage_tx_hash_for_ack(",
            b"let reveal_tx_hash_for_ack = hia_ack_publish_stage("))
    changed=frozen
    for (a,b),count in zip(pairs,(2,1,1),strict=True):
        if changed.count(a)!=count:
            raise ValueError("original postclassification callsite changed")
        changed=changed.replace(a,b)
    inverted=changed
    for a,b in reversed(pairs):
        inverted=inverted.replace(b,a)
    if inverted!=frozen:
        raise ValueError("unexpected original publication edit")
    first=raw.index(b"fn classify_flush_ack(")
    last=raw.index(b"\n#[cfg(test)]",first)
    classifier=raw[first:last]
    guard=b"    Ok(\n        if commit_idempotent_ok"
    if classifier.count(guard)!=1:
        raise ValueError("frozen original classification insertion changed")
    selector=b"""    let hia_verdict = hia_ack_fixture_verdict([
        commit_idempotent_ok, reveal_idempotent_ok,
        commit_hash_observed, reveal_hash_observed, commit_res.terminal, reveal_res.terminal,
    ]);
"""
    guards=(
        (b"commit_idempotent_ok\n            && reveal_idempotent_ok\n            && commit_hash_observed\n            && reveal_hash_observed",0),
        (b"commit_idempotent_ok\n            && reveal_idempotent_ok\n            && (!commit_hash_observed || !reveal_hash_observed)",1),
        (b"!commit_idempotent_ok && commit_res.terminal",2),
        (b"commit_res.terminal || reveal_res.terminal",3),
    )
    edited=classifier.replace(guard,selector+guard,1)
    undo=[]
    for predicate,tag in guards:
        if edited.count(predicate)!=1:
            raise ValueError("frozen original classification priority changed")
        replacement=(f"hia_verdict.map_or_else(|| {{ ".encode()+predicate+
                     f" }}, |code| code == {tag})".encode())
        edited=edited.replace(predicate,replacement,1)
        undo.append((replacement,predicate))
    inverse=edited
    for replacement,predicate in reversed(undo):
        inverse=inverse.replace(replacement,predicate,1)
    if inverse.replace(selector,b"",1)!=classifier:
        raise ValueError("unexpected frozen classification edit")
    # Only the three active ingress state transition invocations are overlaid.
    # File selection, old CAS and the prior two ACK snapshots remain original.
    ingress=changed.index(b"    if update_ingress {")
    after=changed.index(b"\n    append_event(",ingress)
    before,site,tail=changed[:ingress],changed[ingress:after],changed[after:]
    old=b"transition_request_status("
    new=b"hia_worker_ingress_transition("
    if site.count(old)!=3 or new in site:
        raise ValueError("frozen original ingress transition bindings changed")
    splice=site.replace(old,new)
    if splice.replace(new,old)!=site:
        raise ValueError("unexpected frozen ingress edit")
    target.write_bytes(raw[:start]+before+splice+tail+raw[end:first]+edited+raw[last:]+
                       RUST.read_bytes()+INGRESS_RUST.read_bytes())

def cfg(binary,mode,test=TEST):
    environment={k:v for k,v in os.environ.items() if k not in (
        "TRNM_TEST_ACK_FRAME","TRNM_TEST_ACK_TYPED","TRNM_TEST_ACK_SPAN","TRNM_TEST_ACK_SLOTS",
        "TRNM_TEST_CAPTURE_TX_RECEIPT")}
    environment["TRNM_TEST_ACK_PUBLISH"]=mode
    return [binary,"--exact",test,"--nocapture","--test-threads=1"],environment

def marker(line,prefix,test=TEST):
    before,found,body=line.partition(prefix)
    if not found:
        return None
    if before not in (b"",f"test {test} ... ".encode()):
        raise ValueError("wrong original publication marker")
    return body

def passed(stdout):
    return b"running 1 test\n" in stdout and b"1 passed; 0 failed" in stdout

def capture(binary,root,verdict=False,ingress=False):
    test=INGRESS_TEST if ingress else TEST
    argv,env=cfg(binary,"ingress-capture" if ingress else ("verdict-capture" if verdict else "capture"),test)
    got=subprocess.run(argv,cwd=root,env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=20)
    if got.returncode or got.stderr or len(got.stdout)>128*1024 or not passed(got.stdout):
        raise ValueError((got.stdout+got.stderr)[-4000:].decode(errors="replace"))
    if REQ in got.stdout:
        raise ValueError("frozen original baseline unexpectedly asked for native help")
    rows=[v for line in got.stdout.splitlines() if (v:=marker(line,PREFIX,test)) is not None]
    expected=[bytes.fromhex(x[3:].decode()) for x in rows if x.startswith(b"IN ")]
    own=[x for x in rows if x.startswith(b"OUT ")]
    details=[x for x in got.stdout.splitlines() if x.startswith(b"[ack] ")]
    frame_count,case_count,detail_count,fallback=(13,6,4,b"FALLBACK 78") if ingress else (
        (7,7,7,None) if verdict else (10,4,4,b"FALLBACK 8193"))
    fallbacks=[x for x in rows if x.startswith(b"FALLBACK ")]
    if (len(expected)!=frame_count or len(own)!=case_count or
            len(details)!=detail_count or fallbacks!=([fallback] if fallback else [])
            or any(not x for x in expected)):
        raise ValueError("fixed original publication counts mismatch")
    return rows,expected,details

def ask(native,raw,seconds):
    result=native.call("f0",(raw,OUT,WORK),timeout=seconds).require_returned()
    owned,out,work=result.arguments
    if result.value or owned!=raw or out[5:]!=OUT[5:] or work!=WORK:
        raise ValueError("native publication changed input/scratch or refused fixed request")
    kind=out[0];a=int.from_bytes(out[1:3],"little");n=int.from_bytes(out[3:5],"little")
    if raw[0]==0 and (kind>2 or a or n):
        raise ValueError("native publication selector malformed")
    if raw[0]==1:
        if not (kind==0 and a==n==0 or kind==3 and 0<n<=len(raw)-1-a):
            raise ValueError("native prior span malformed")
        raw[1+a:1+a+n].decode("utf-8")
    return out[:5]

def ask_verdict(native,raw,seconds):
    if len(raw)!=6 or any(flag>1 for flag in raw):
        raise ValueError("invalid frozen original verdict input")
    result=native.call("f0",(raw,OUT,WORK),timeout=seconds).require_returned()
    owned,out,work=result.arguments
    if result.value or owned!=raw or out[0]>4 or out[1:]!=bytes(4)+OUT[5:] or work!=WORK:
        raise ValueError("native verdict changed input/scratch or returned an invalid selector")
    return out[:5]

def ask_ingress(native,raw,seconds):
    # Independent complete RQS1 bytes, including stable error strings, are checked
    # before the actual native output is returned to the original file owner.
    from hia.tests.test_request_status import expected_parse,expected_transition,request
    op,source,target=raw[4:7]
    if op==0 and 16<=len(raw)<=80:
        text=raw[16:].decode("utf-8")
        canonical=request(body=raw[16:])
        expected=expected_parse(text)
    elif op==2 and source<=6 and target in (3,4,6):
        canonical=request(2,source=source,target=target)
        expected=expected_transition(source,target)
    else:
        raise ValueError("not a bounded old ingress request")
    if raw!=canonical:
        raise ValueError("incorrect original ingress frame extent")
    backing=b"\xa5"*256
    result=native.call("f0",(raw,backing,WORK),timeout=seconds).require_returned()
    if (result.value,result.arguments)!=(0,[raw,expected+backing[len(expected):],WORK]):
        raise ValueError("native ingress result changed exact bytes or canaries")
    return result.arguments[1][:len(expected)]


def drive(binary,root,rows,expected,details,native,verdict=False,ingress=False):
    test=INGRESS_TEST if ingress else TEST
    argv,env=cfg(binary,"ingress-native" if ingress else ("verdict-native" if verdict else "native"),test)
    kind_expected=b"I" if ingress else (b"V" if verdict else b"P")
    native_ask=ask_ingress if ingress else (ask_verdict if verdict else ask)
    end=time.monotonic()+30
    def remaining():
        left=end-time.monotonic()
        if left<=0:
            raise TimeoutError("owned publication fixture expired")
        return left
    live=[];observed=[];partial=b"";log=bytearray()
    with subprocess.Popen(argv,cwd=root,env=env,stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE) as child:
        try:
            with selectors.DefaultSelector() as waits:
                waits.register(child.stdout,selectors.EVENT_READ,False)
                waits.register(child.stderr,selectors.EVENT_READ,True)
                os.set_blocking(child.stdin.fileno(),False)
                size=0
                while waits.get_map():
                    ready=waits.select(remaining())
                    if not ready:
                        raise TimeoutError("owned publication pipe expired")
                    for key,_ in ready:
                        raw=os.read(key.fd,4096)
                        if not raw:
                            waits.unregister(key.fileobj);continue
                        if key.data:
                            raise ValueError(f"retained original publication failed: {raw[:500]!r}")
                        size+=len(raw)
                        if size>128*1024:
                            raise ValueError("publication transcript too large")
                        lines=(partial+raw).split(b"\n");partial=lines.pop()
                        if len(partial)>17000:
                            raise ValueError("publication message too large")
                        for line in lines:
                            if len(line)>17000:
                                raise ValueError("publication line too large")
                            request=marker(line,REQ,test)
                            event=marker(line,PREFIX,test)
                            if request is not None:
                                seq,kind,length,digest,body=request.split(b":")
                                frame=bytes.fromhex(body.decode())
                                i=len(live)
                                if (i>=len(expected) or seq!=str(i).encode() or kind!=kind_expected
                                        or frame!=expected[i] or len(frame)>8193
                                        or length!=str(len(frame)).encode() or frame.hex().encode()!=body
                                        or hashlib.sha256(frame).hexdigest().encode()!=digest):
                                    raise ValueError("unexpected fresh publication request")
                                answer=native_ask(native,frame,min(3,remaining()))
                                remaining()
                                reply=b":".join((seq,kind,digest,answer.hex().encode()))+b"\n"
                                if os.write(child.stdin.fileno(),reply)!=len(reply):
                                    raise ValueError("short publication response")
                                live.append((frame,answer))
                            elif event is not None:
                                observed.append(event)
                            else:
                                log.extend(line+b"\n")
            if child.wait(timeout=remaining()) or partial or observed!=rows or len(live)!=len(expected) or not passed(log) or [x for x in log.splitlines() if x.startswith(b"[ack] ")]!=details:
                raise ValueError(f"retained actual file effects differ: {log[-2000:]!r}")
        finally:
            child.stdin.close()
            if child.poll() is None:
                try: child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
    return hashlib.sha256(b"".join(len(raw).to_bytes(2,"little")+raw+out
                                   for raw,out in live)).hexdigest()

def verify(binary,root):
    rows,expected,details=capture(binary,root)
    vr,vf,vd=capture(binary,root,True)
    ir,ifr,idetail=capture(binary,root,ingress=True)
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            evidence=drive(binary,root,rows,expected,details,native)
            # Separate pure caps include an unmodified escaped wrapper string
            # and all-blank prior. Neither turns into a parser normalization.
            direct=[(b"\1 \\\"ordinary\\\" ",0,bytes((3,1,0,12,0))),
                    (b"\1 \t",0,b"\0"*5),(b"\0",1,b""),(b"\1"+b"x"*8193,1,b"")]
            for (raw,code,out),r in zip(direct,native.call_many(
                    [("f0",(raw,OUT,WORK)) for raw,_,_ in direct],timeout=20),strict=True):
                r.require_returned()
                if (r.value,r.arguments)!=(code,[raw,out+OUT[len(out):],WORK]):
                    raise ValueError("publication pure bounded reference differs")
            print(f"{stock} ack_publish={native.artifact_sha256} own_file_cases=4 typed_adapter_fixture=1 "
                  f"native_requests=10 fallback=1 ack_event_progress_sha256={evidence}",flush=True)
        with NativeModule(VERDICT,byte_exports=("f0",),backend=stock) as native:
            evidence=drive(binary,root,vr,vf,vd,native,True)
            matrix=[bytes((i>>j)&1 for j in range(6)) for i in range(64)]
            invalid=[(b"",OUT),(bytes(5),OUT),(bytes(7),OUT),(bytes(6),bytes(4))]
            invalid += [(bytes([0]*j+[2]+[0]*(5-j)),OUT) for j in range(6)]
            cases=[(frame,OUT) for frame in matrix]+invalid
            for (frame,out),result in zip(cases,native.call_many(
                    [("f0",(frame,out,WORK)) for frame,out in cases],timeout=20),strict=True):
                result.require_returned()
                if (frame,out) in invalid:
                    want=(1,[frame,out,WORK])
                else:
                    c,r,h,j,t,u=frame
                    tag=(0 if h and j else 1) if c and r else (2 if not c and t else (3 if t or u else 4))
                    want=(0,[frame,bytes([tag])+bytes(4)+out[5:],WORK])
                if (result.value,result.arguments)!=want:
                    raise ValueError("native verdict matrix or refusal differs")
            print(f"{stock} ack_verdict={native.artifact_sha256} own_file_cases=7 typed_adapter_fixture=1 "
                  f"native_requests=7 native_matrix=64 refused=10 outcome_sha256={evidence}",flush=True)
        with NativeModule(INGRESS,byte_exports=("f0",),backend=stock) as native:
            evidence=drive(binary,root,ir,ifr,idetail,native,ingress=True)
            print(f"{stock} ack_ingress={native.artifact_sha256} own_file_cases=6 "
                  f"native_requests=13 fallback=1 durable_prefix_errors=2 trace_sha256={evidence}",flush=True)
