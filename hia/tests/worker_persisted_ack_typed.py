"""Complete ACK1 typed row, with the original parser for wider lines."""
from hashlib import sha256
from pathlib import Path

from hia.tests.native_support import NativeModule
from hia.tests import worker_persisted_ack_frame as frame, worker_persisted_ack_span as span, worker_persisted_ack_slots as slots

SOURCE = span.SOURCE.with_name("journal_ack_typed.hepta")
LEAF = Path(__file__).with_name("rust_worker_persisted_ack_typed.rs")
MARK = b"HIA_ACK_TYPE "
PROFILE = "hia_worker_original_ack_typed_profiles"
OUT, WORK = b"\xa5"*2200,b"\xc7"*2200


def observe(data):
    raw,typed=data.split(b":")
    old_error=typed.startswith(b"!")
    return bytes.fromhex(raw.decode()),bytes.fromhex(typed[old_error:].decode()),old_error


def stable_event(data):
    raw,value,old_error=observe(data)
    old_value=value if old_error else frame.stable(value)
    return frame.stable(raw).hex().encode()+b":"+(b"!" if old_error else b"")+old_value.hex().encode()


def answer(native,raw,seconds):
    r=native.call("f0",(raw,OUT,WORK),timeout=seconds).require_returned()
    inp,out,_=r.arguments
    if inp!=raw:
        raise ValueError("native typed ACK changed actual borrowed bytes")
    if r.value==0xffffffff and out==OUT:
        return b"\1"
    size=r.value
    if not 35<=size<=2083 or out[:4]!=b"ACK1" or out[size:]!=OUT[size:]:
        raise ValueError("native typed ACK returned bad extent or wrote outside typed output")
    # In the admitted ordered profile the first decimal field is exact; bind
    # the raw timestamp independently despite cross-process old test clocks.
    observed_stamp=frame.STAMP.match(raw)
    if observed_stamp is None or int.from_bytes(out[4:12],"little")!=int(observed_stamp[2]):
        raise ValueError("native ACK timestamp differs from the exact actual input")
    return b"\0"+out[:size]


def verify(binary,root):
    from hia.tests import worker_persisted_ack_live as live
    cases=(*span.CASES,live.ERROR,frame.CORRUPT,PROFILE)
    reference=[live.original(binary,root,c,framing=True,typing=True) for c in cases]
    for stock in ("direct","selfhost"):
        receipt=sha256()
        counts={b"F":0,b"S":0,b"L":0,b"T":0}
        admitted=declined=0
        with NativeModule(frame.SOURCE,byte_exports=("f0",),backend=stock) as f, NativeModule(
                span.SOURCE,byte_exports=("f0",),backend=stock) as s, NativeModule(
                slots.SOURCE,byte_exports=("f0",),backend=stock) as l, NativeModule(
                SOURCE,byte_exports=("f0",),backend=stock) as t:
            for case,baseline in zip(cases,reference,strict=True):
                requests=live.serve(binary,root,case,baseline,s,l,native_frame=f,native_typed=t)
                typed=[response[0] for kind,_,response in requests if kind==b"T"]
                if case in span.CASES and (not typed or any(typed)):
                    raise ValueError("ordinary original journal did not use native typed objects")
                if case==live.ERROR and requests:
                    raise ValueError("old file error reached native typed parser")
                if case==frame.CORRUPT and ([k for k,_,_ in requests]!=[b"F",b"T"] or typed!=[1]):
                    raise ValueError("old invalid object did not terminate before S/L")
                if case==PROFILE and typed!=[0,1,1,1,1,1]:
                    raise ValueError("wrong bounded ACK contract admission vs original fallback")
                admitted+=typed.count(0);declined+=typed.count(1)
                for kind,raw,response in requests:
                    counts[kind]+=1
                    if kind==b"T":
                        normalized=frame.stable(raw)
                        view=response[:5]+b"\0"*8+response[13:] if response[0]==0 else response
                        receipt.update(len(raw).to_bytes(2,"little")+normalized+view)
            # Late ordinary refusal and small-cap controls must not publish a prefix.
            sample=b'{"ts_unix_ms":0,"task_id":1,"status":"ok","commit_tx_hash":null,"reveal_tx_hash":null,"reason_code":null,"run_id":null}'
            controls=((sample,OUT[:34],WORK,0xfffffffe),(sample,OUT,WORK[:2199],0xfffffffe),
                      (b" "*2049,OUT,WORK,0xfffffffe),(sample+b" trailing",OUT,WORK,0xffffffff))
            for (raw,out,work,status),test in zip(controls,t.call_many(
                    [("f0",(raw,out,work)) for raw,out,work,_ in controls]),strict=True):
                test.require_returned()
                if test.value!=status or test.arguments[0]!=raw or test.arguments[1]!=out:
                    raise ValueError("refused ACK1 published a typed prefix")
            if counts!={b"F":13,b"S":12,b"L":8,b"T":17} or (admitted,declined)!=(11,6):
                raise ValueError(f"unexpected ACK1 native/fallback path counts: {counts}/{admitted}/{declined}")
            print(f"{stock} ack1={t.artifact_sha256} actual_typed={admitted} old_fallback={declined} "
                  f"stable_typed_sha256={receipt.hexdigest()}",flush=True)
