"""Isolated ordinary calls into trusted original and native SubmissionRecord libraries."""
from __future__ import annotations
import base64
import ctypes
import hashlib
import gzip
import json
from pathlib import Path
import re
import struct
import sys

FIELDS = ("ts_unix_ms","task_id","worker","nonce","commit_hash","result_hash",
          "salt_hex","commit_cmd","reveal_cmd")
U64 = (1 << 64)-1
HEADER = 256
PRIVATE = 1024
SYNTAX = {
    "EOF while parsing a list": 1, "EOF while parsing an object": 2,
    "EOF while parsing a string": 3, "EOF while parsing a value": 4,
    "expected ':'": 5, "expected ',' or ']'": 6, "expected ',' or '}'": 7,
    "expected ident": 8, "expected value": 9, "invalid escape": 10,
    "invalid number": 11, "number out of range": 12,
    "invalid unicode code point": 13,
    "control character (\\u0000-\\u001F) found while parsing a string": 14,
    "key must be a string": 15, "lone leading surrogate in hex escape": 16,
    "trailing comma": 17, "trailing characters": 18,
    "unexpected end of hex escape": 19,
}


def normalize_original(value):
    if value.get("private_utf8"):
        return {"ok":False,"private_utf8":True,"code":101}
    if value["ok"]:
        return {"ok":True,"value":value["value"]}
    text = value["message"].rsplit(" at line ", 1)[0]
    code = SYNTAX.get(text.replace(chr(96), "'"))
    field = U64
    length = 0
    for prefix, candidate in (("missing field ", 40), ("duplicate field ", 41)):
        if text.startswith(prefix):
            name = text[len(prefix):].strip(chr(96))
            assert name in FIELDS, text
            code, field = candidate, FIELDS.index(name)
    match = re.fullmatch(r"invalid length (\d+), expected struct SubmissionRecord with 9 elements", text)
    if match:
        code, length = 42, int(match[1])
    for prefix, suffix, candidate in (
        ("invalid type: ", ", expected struct SubmissionRecord", 43),
        ("invalid type: ", ", expected u64", 44),
        ("invalid value: ", ", expected u64", 45),
        ("invalid type: ", ", expected a string", 46),
    ):
        if text.startswith(prefix) and text.endswith(suffix):
            code = candidate
    assert code is not None, "Unmapped exact original diagnostic: "+text
    result = {"ok": False, "line": value["line"], "column": value["column"],
              "category": {"Syntax":1,"Data":2,"Eof":3,"Io":4}[value["category"]],
              "code": code, "field": field, "length": length}
    return result


def unexpected_original(value):
    if value["ok"] or value.get("private_utf8"):
        return None
    text = value["message"].rsplit(" at line ",1)[0]
    if not (text.startswith("invalid type: ") or text.startswith("invalid value: ")):
        return None
    observed = text.split(": ",1)[1].rsplit(", expected ",1)[0].replace(chr(96),"'")
    if observed == "null":
        return 1, 0
    if observed in ("boolean 'true'","boolean 'false'"):
        return 2, int("true" in observed)
    match = re.fullmatch(r"integer .(-?\d+).",observed)
    if match:
        n=int(match[1]);return (3 if n >= 0 else 4), n & U64
    match = re.fullmatch(r"floating point .(.+).",observed)
    if match:
        return 5, struct.unpack("<Q",struct.pack("<d",float(match[1])))[0]
    if observed.startswith("string "):
        return 6, None
    if observed == "sequence":
        return 7, 0
    if observed == "map":
        return 8, 0
    raise AssertionError("Unexpected original diagnostic shape: "+observed)


def native_call(function,raw,*,output_capacity=None,scratch_capacity=None,keep_output=False):
    output_capacity=PRIVATE+len(raw) if output_capacity is None else output_capacity
    scratch_capacity=len(raw) if scratch_capacity is None else scratch_capacity
    source=ctypes.create_string_buffer(raw,max(1,len(raw)))
    out=ctypes.create_string_buffer(b"\xa7"*(output_capacity+16),output_capacity+16)
    scratch=ctypes.create_string_buffer(b"\xa7"*(scratch_capacity+16),scratch_capacity+16)
    status=function(source,len(raw),out,output_capacity,scratch,scratch_capacity)
    assert status>>32==0,"Native foreign ABI failure"
    assert source.raw[:len(raw)]==raw
    assert out.raw[output_capacity:]==b"\xa7"*16 and scratch.raw[scratch_capacity:]==b"\xa7"*16
    code=status&0xffffffff
    if code in (100,101):
        assert out.raw==b"\xa7"*(output_capacity+16) and scratch.raw==b"\xa7"*(scratch_capacity+16)
        value={"status":code,"preserved":True}
        if code==101:value["normalized"]={"ok":False,"private_utf8":True,"code":101}
        assert not keep_output
        return value
    assert output_capacity>=PRIVATE+len(raw) and scratch_capacity>=len(raw)
    words=struct.unpack("<32Q",out.raw[:HEADER]);assert HEADER<=words[1]<=output_capacity
    if code:
        assert words[0]==int.from_bytes(b"WJSUBD01","little") and words[5]==code
        assert words[1]==HEADER and words[12:]==(0,)*20 and words[8]<=words[9]<=len(raw)
        value={"ok":False,"line":words[2],"column":words[3],"category":words[4],
               "code":code,"field":words[10],"length":words[11]}
    else:
        assert words[0]==int.from_bytes(b"WJLOGR01","little") and words[2]==3
        assert words[1]==HEADER+words[28] and words[15]==63
        assert all(words[i]==0 for i in (3,4,*range(7,12),*range(29,32)))
        assert words[5] in (0,1) and (words[5] or words[6]==0)
        strings=[];spans=[]
        for i in range(6):
            at,length=words[16+2*i:18+2*i];assert at+length<=words[28]
            strings.append(out.raw[HEADER+at:HEADER+at+length].decode("utf-8"));spans.append((at,at+length))
        ordered=sorted((a,z) for a,z in spans if a!=z)
        assert all(a[1]<=z[0] for a,z in zip(ordered,ordered[1:]))
        assert sum(z-a for a,z in spans)==words[28]
        dto={"ts_unix_ms":str(words[12]|words[13]<<64),"task_id":words[14],
             "worker":strings[0],"nonce":words[6] if words[5] else None}
        dto.update(zip(FIELDS[4:],strings[1:],strict=True));value={"ok":True,"value":dto}
    encoded=out.raw[:words[1]]
    row={"status":code,"normalized":value,"words":list(words),
         "result_base64":base64.b64encode(encoded).decode("ascii"),
         "result_sha256":hashlib.sha256(encoded).hexdigest()}
    if keep_output:
        assert code==0
        return row,out
    return row


def serializer_call(function,decoder_output,length):
    before=decoder_output.raw
    capacity=6*length+1024
    output=ctypes.create_string_buffer(b"\xa7"*(capacity+16),capacity+16)
    scratch=ctypes.create_string_buffer(b"\xa7"*144,144)
    status=function(decoder_output,length,output,capacity,scratch,128)
    assert status==0 and decoder_output.raw==before
    assert output.raw[capacity:]==b"\xa7"*16 and scratch.raw[128:]==b"\xa7"*16
    assert output.raw[:8]==b"WJLOGJ01"
    size=int.from_bytes(output.raw[8:16],"little");assert 16+size<=capacity
    assert output.raw[16+size:]==b"\xa7"*(capacity+16-16-size)
    encoded=output.raw[:16+size]
    return {"serializer_status":0,"serializer_result_base64":base64.b64encode(encoded).decode(),
            "serializer_result_sha256":hashlib.sha256(encoded).hexdigest(),
            "serializer_input_sha256":hashlib.sha256(before[:length]).hexdigest(),
            "same_live_decoder_output_passed_directly":True}


def text_file(path,mode):
    path=Path(path)
    return gzip.open(path,mode+"t",encoding="utf-8",compresslevel=3) if path.name.endswith(".gz") else path.open(mode,encoding="utf-8")


def worker():
    request=json.load(sys.stdin);kind=request["kind"]
    assert kind in ("original","direct","selfhost","pipeline")
    lib=Path(request["library"])
    assert hashlib.sha256(lib.read_bytes()).hexdigest()==request["library_sha256"]
    corpus=Path(request["corpus"])
    assert hashlib.sha256(corpus.read_bytes()).hexdigest()==request["corpus_sha256"]
    library=ctypes.CDLL(str(lib))
    if kind=="original":
        fn=library.trnm_original_submission_record_v1
        fn.argtypes=(ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64)
    else:
        fn=library.f0;fn.argtypes=(ctypes.c_void_p,ctypes.c_uint64)*3
    fn.restype=ctypes.c_uint64
    serializer=None
    if kind=="pipeline":
        path=Path(request["serializer_library"])
        assert hashlib.sha256(path.read_bytes()).hexdigest()==request["serializer_library_sha256"]
        serializer_module=ctypes.CDLL(str(path));serializer=serializer_module.f0
        serializer.argtypes=(ctypes.c_void_p,ctypes.c_uint64)*3;serializer.restype=ctypes.c_uint64
    count=0
    if request.get("capacity_cases") is not None:
        result=[]
        for item in request["capacity_cases"]:
            raw=base64.b64decode(item["base64"],validate=True)
            observed=native_call(fn,raw,output_capacity=item["output_capacity"],scratch_capacity=item["scratch_capacity"])
            assert observed["status"]==item["expected_status"];result.append({"name":item["name"],**observed})
        with text_file(request["output"],"x") as output:
            for row in result:output.write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n")
        assert not any(name.startswith("hepta") for name in sys.modules)
        print(json.dumps({"status":"COMPLETE","kind":kind,"capacity_cases":len(result)},sort_keys=True));return
    with text_file(corpus,"r") as inputs,text_file(request["output"],"x") as output:
        for line in inputs:
            item=json.loads(line)
            if kind=="direct" and item["bytes"]+PRIVATE>1<<20:continue
            if kind=="pipeline" and not item.get("pipeline"):continue
            raw=base64.b64decode(item["base64"],validate=True)
            assert len(raw)==item["bytes"] and hashlib.sha256(raw).hexdigest()==item["sha256"]
            if kind=="original":
                source=ctypes.create_string_buffer(raw,max(1,len(raw)));length=fn(source,len(raw),None,0)
                assert 0<length<=8*len(raw)+8192
                out=ctypes.create_string_buffer(length)
                assert fn(source,len(raw),out,length)==length and source.raw[:len(raw)]==raw
                observed=json.loads(out.raw)
                result={"observation":observed,"normalized":normalize_original(observed),"unexpected":unexpected_original(observed)}
            elif kind=="pipeline":
                result,decoder_output=native_call(fn,raw,keep_output=True)
                result.update(serializer_call(serializer,decoder_output,result["words"][1]))
            else:result=native_call(fn,raw)
            output.write(json.dumps({"name":item["name"],"input_sha256":item["sha256"],**result},
                                    sort_keys=True,separators=(",",":"))+"\n");count+=1
    assert not any(name.startswith("hepta") for name in sys.modules)
    print(json.dumps({"status":"COMPLETE","kind":kind,"cases":count},sort_keys=True))
if __name__=="__main__":worker()
