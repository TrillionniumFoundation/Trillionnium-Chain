"""Ordinary full-path observations and inert original/native readback."""
from pathlib import Path
import fcntl
import hashlib
import json
import os
import struct
import subprocess
import time
from . import contract, fixtures
from hia.platform.worker_journal_ack_decode.qualification import observe as ack_observe
from hia.platform.worker_journal_ingress_decode.qualification import observe as ingress_observe

U64=(1<<64)-1
ORIGINAL_MAGIC=int.from_bytes(b"WJTOR01\0","little")

def identity(path):
    raw=Path(path).read_bytes()
    return {"bytes":len(raw),"sha256":contract.digest(raw)}

def save(path,value):
    with Path(path).open("x") as stream:
        stream.write(json.dumps(value,sort_keys=True,indent=2)+"\n")

def request(kind,path):
    return struct.pack("<4Q",kind,len(path),0,0)+path

def execute(directory,label,binary,wire,*,args=()):
    directory=Path(directory);binary=Path(binary)
    before=identity(binary)
    argv=[str(binary),*args];started=time.monotonic()
    try:
        p=subprocess.run(argv,input=wire,capture_output=True,timeout=60,
                         cwd=directory,env={**os.environ,"LC_ALL":"C"})
        stdout,stderr,code,timed_out=p.stdout,p.stderr,p.returncode,False
    except subprocess.TimeoutExpired as error:
        stdout,stderr,code,timed_out=error.stdout or b"",error.stderr or b"",None,True
    for name,raw in (("stdin",wire),("stdout",stdout),("stderr",stderr)):
        (directory/(label+"."+name+".raw")).write_bytes(raw)
    proof={"argv":argv,"cwd":str(directory),"environment":{"LC_ALL":"C"},
        "timeout_seconds":60,"timed_out":timed_out,"exit_code":code,"seconds":time.monotonic()-started,
        "binary":before,"stdin":identity(directory/(label+".stdin.raw")),
        "stdout":identity(directory/(label+".stdout.raw")),"stderr":identity(directory/(label+".stderr.raw"))}
    save(directory/(label+".receipt.json"),proof)
    contract.require(identity(binary)==before,"Observed native/original executable changed")
    return stdout,stderr,proof

def original_stream(raw,kinds):
    at=0;rows=[]
    for kind in kinds:
        contract.require(at+32<=len(raw),"Short original frame")
        magic,observed_kind,phase,length=struct.unpack_from("<4Q",raw,at);at+=32
        contract.require(magic==ORIGINAL_MAGIC and observed_kind==kind and phase in (0,1,2)
                         and at+length<=len(raw),"Original frame differs")
        payload=raw[at:at+length];at+=length
        rows.append((phase,payload))
    contract.require(at==len(raw),"Original response trailing data")
    return rows

def native_stream(raw,kinds):
    at=0;rows=[]
    for kind in kinds:
        contract.require(at+352<=len(raw),"Short complete native frame")
        magic,status,observed_kind,length=struct.unpack_from("<4Q",raw,at);at+=32
        contract.require(magic==contract.NORMAL_MAGIC and observed_kind==kind and at+320+length<=len(raw),
                         "Native frame differs")
        error=raw[at:at+320];at+=320
        blob=raw[at:at+length];at+=length
        contract.require(status==0 or length==0,"Refused typed read published a partial vector")
        rows.append((status,error,blob))
    contract.require(at==len(raw),"Native response trailing data")
    return rows

def ack_semantic(encoded):
    w=struct.unpack("<32Q",encoded[:256])
    contract.require(w[0]==int.from_bytes(b"WJACKR01","little") and w[1]==len(encoded)
        and w[2:10]==(0,)*8 and w[10]==U64 and w[11]==0 and w[15]&1 and w[15]<32
        and w[1]==256+w[26] and w[27:]==(0,)*5,"Published AckRecord header differs")
    result=bytearray(b"WJACKO01"+struct.pack("<3Q",w[12],w[13],w[14]))
    spans=[]
    for index in range(5):
        at,length=w[16+2*index:18+2*index]
        present=(w[15]>>index)&1;result.append(present)
        if present:
            contract.require(at+length<=w[26],"Ack string exceeds immutable arena")
            value=encoded[256+at:256+at+length];value.decode("utf-8")
            result.extend(struct.pack("<Q",length));result.extend(value);spans.append((at,at+length))
        else:
            contract.require(at==length==0,"Absent Ack option published bytes")
    ordered=sorted(spans)
    contract.require(all(a[1]<=z[0] for a,z in zip(ordered,ordered[1:]))
                     and sum(z-a for a,z in spans)==w[26],"Ack arena ownership differs")
    return bytes(result)

def ingress_semantic(encoded):
    words,normal=ingress_observe.native_response(encoded,0)
    contract.require(normal["ok"] and words[13]==len(encoded)-256,"Ingress DTO wire differs")
    return encoded[256:]

def compare(case,original,native,raw):
    kind=case["kind"];phase,payload=original;status,error,blob=native
    outer=struct.unpack("<8Q",error[:64])
    contract.require(outer[0]==contract.ERROR_MAGIC and outer[1]==kind,"Outer typed diagnostic identity differs")
    if phase==0:
        contract.require(status==0 and outer[2:]==(0,)*6 and error[64:]==bytes(256),
                         "Original success/native refusal differs")
        header,records=contract.inspect_blob(blob,kind)
        spans=fixtures.physical_spans(raw) if case.get("mode")!="missing" else []
        expected_raw=len(raw) if case.get("mode")!="missing" else 0
        contract.require(header[3]==len(records)==len(spans) and header[4]==expected_raw
                         and header[5]==(raw.count(b"\n") if expected_raw else 0)
                         and header[15]==expected_raw and header[16]==int(case.get("mode")=="missing"),
                         "Original raw input/native snapshot bounds differ")
        observed=bytearray(struct.pack("<Q",len(records)))
        for (line,offset,length,encoded),span in zip(records,spans,strict=True):
            contract.require((line,offset,length)==span,"Original Rust-line coordinates differ")
            semantic=ack_semantic(encoded) if kind==1 else ingress_semantic(encoded)
            observed.extend(struct.pack("<Q",len(semantic)));observed.extend(semantic)
        contract.require(bytes(observed)==payload,"Complete original/native typed values differ: "+case["name"])
        return {"ok":True,"kind":kind,"records":len(records),"raw_bytes":expected_raw,
                "physical_lines":header[5],"blob_bytes":len(blob),"blob_sha256":contract.digest(blob),
                "complete_values_bytes":len(payload),"complete_values_sha256":contract.digest(payload),
                "missing_path":bool(header[16]),"read_calls":header[14]}
    value=json.loads(payload)
    contract.require(value["ok"] is False and value["phase"]==phase and outer[2]==phase and not blob,
                     "Original/native failure phase differs")
    if phase==1:
        contract.require(status==value["status"] and outer[3:6]==(0,0,0)
                         and outer[6]==value["utf8_valid_up_to"] and outer[7]==value["utf8_error_len"]
                         and error[64:]==bytes(256),"Complete reader precedence/detail differs")
        normal=None
    else:
        module=ack_observe if kind==1 else ingress_observe
        normal=module.normalize_original(value["observation"])
        words=struct.unpack("<32Q",error[64:])
        contract.require(status==(9<<32)|normal["code"] and words[1]==256 and words[5]==normal["code"]
            and words[0]==int.from_bytes(b"WJACKR01" if kind==1 else b"WJINGD01","little"),
            "Typed diagnostic identity/status differs")
        actual={"ok":False,"line":words[2],"column":words[3],"category":words[4],
                "code":words[5],"field":words[10],"length":words[11]}
        if kind==2:
            actual["record"]=words[15]
            contract.require(words[12:15]==(0,)*3 and words[16:]==(0,)*16,"Ingress error published values")
        else:
            contract.require(words[12:]==(0,)*20,"Ack error published values")
        contract.require(actual==normal and value["error_chain"][0]=="invalid worker journal record",
                         "Original complete typed error/context differs")
        contract.require(tuple(outer[3:6]) in fixtures.physical_spans(raw)
                         and outer[6:]==(0,0),"First typed error has an invalid physical span")
        if "expected_error_physical_line" in case:
            contract.require(outer[3]==case["expected_error_physical_line"],"First typed error order changed")
        contract.require(words[8]<=words[9]<=outer[5],"Typed token exceeds original line")
        unexpected=module.unexpected_original(value["observation"])
        if unexpected is not None:
            token_kind,bits=unexpected
            contract.require(words[6]==token_kind and (bits is None or words[7]==bits),
                             "Unexpected original typed token/numeric bits differ")
        if words[6]==6 and normal["code"]>=43:
            token=raw[outer[4]+words[8]:outer[4]+words[9]]
            decoded=json.loads(token)
            contract.require(isinstance(decoded,str) and len(decoded.encode("utf-8"))==words[7],
                             "Unexpected typed string length/span differs")
    return {"ok":False,"kind":kind,"phase":phase,"status":status,
            "outer_words":list(outer),"typed":normal,"original_error_chain":value["error_chain"]}

def paired(directory,case,original_binary,native_binary):
    directory=Path(directory)
    supplied,path,before=fixtures.create(directory,case)
    metadata={key:value for key,value in case.items() if key!="raw"}
    metadata.update({"path_hex":supplied.hex(),"raw_bytes":len(case["raw"]),
                     "raw_sha256":contract.digest(case["raw"]),"filesystem_before":before})
    save(directory/"case.json",metadata)
    wire=request(case["kind"],supplied)
    holder=None
    try:
        if case.get("mode")=="locked":
            holder=open(path,"rb");fcntl.flock(holder,fcntl.LOCK_EX|fcntl.LOCK_NB)
        original,original_err,op=execute(directory,"original",original_binary,wire)
        native,native_err,np=execute(directory,"native",native_binary,wire)
    finally:
        if holder is not None:holder.close()
    contract.require(op["exit_code"]==np["exit_code"]==0 and not op["timed_out"] and not np["timed_out"]
                     and not original_err and not native_err,"Ordinary typed read execution failed: "+case["name"])
    after=fixtures.snapshot(path);save(directory/"filesystem-after.json",after)
    contract.require(after==before,"Read mutated fixture metadata/content")
    result=compare(case,original_stream(original,[case["kind"]])[0],
                   native_stream(native,[case["kind"]])[0],case["raw"])
    save(directory/"comparison.json",result)
    return result

def readback(directory):
    directory=Path(directory);case=json.loads((directory/"case.json").read_bytes())
    raw=(directory/"source.raw").read_bytes()
    contract.require(len(raw)==case["raw_bytes"] and contract.digest(raw)==case["raw_sha256"],
                     "Retained original journal bytes differ")
    kinds=[case["kind"]]
    for label in ("original","native"):
        proof=json.loads((directory/(label+".receipt.json")).read_bytes())
        contract.require(proof["exit_code"]==0 and proof["timed_out"] is False and proof["timeout_seconds"]==60,
                         "Retained ordinary run did not pass its fixed budget")
        for stream in ("stdin","stdout","stderr"):
            contract.require(identity(directory/(label+"."+stream+".raw"))==proof[stream],"Retained raw stream differs")
        contract.require(not (directory/(label+".stderr.raw")).read_bytes()
                         and (directory/(label+".stdin.raw")).read_bytes()==request(case["kind"],bytes.fromhex(case["path_hex"])),
                         "Retained request/error stream differs")
    actual=compare(case,original_stream((directory/"original.stdout.raw").read_bytes(),kinds)[0],
        native_stream((directory/"native.stdout.raw").read_bytes(),kinds)[0],raw)
    contract.require(actual==json.loads((directory/"comparison.json").read_bytes())
                     and case["filesystem_before"]==json.loads((directory/"filesystem-after.json").read_bytes()),
                     "Retained typed comparison/filesystem state differs")
    return actual
