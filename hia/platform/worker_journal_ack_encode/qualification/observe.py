"""Isolated ordinary calls into exact original and genuine HIA Ack serializers."""
from __future__ import annotations
import base64,ctypes,gzip,hashlib,json,struct,sys
from pathlib import Path
def sha(raw):return hashlib.sha256(raw).hexdigest()
def original_response(encoded):
    assert len(encoded)>=16 and encoded[:8]==b"WJACKO01"
    status=int.from_bytes(encoded[8:16],"little");assert status in (0,102)
    if status:
        assert len(encoded)==16;return {"status":status}
    payload=encoded[16:]
    return {"status":0,"json_bytes":len(payload),"json_sha256":sha(payload)}
def native_response(encoded,status):
    assert status==0 and len(encoded)>=16 and encoded[:8]==b"WJACKJ01"
    length=int.from_bytes(encoded[8:16],"little")
    assert len(encoded)==16+length
    return {"status":0,"json_bytes":length,"json_sha256":sha(encoded[16:])}
def original_call(function,raw):
    source=ctypes.create_string_buffer(raw,max(1,len(raw)));capacity=max(4096,len(raw)+256)
    attempts=[]
    while True:
        out=ctypes.create_string_buffer(b"\xa7"*(capacity+16),capacity+16)
        needed=function(source,len(raw),out,capacity);attempts.append({"capacity":capacity,"needed":needed})
        assert source.raw[:len(raw)]==raw and out.raw[capacity:]==b"\xa7"*16
        if needed<=capacity:break
        assert out.raw==b"\xa7"*(capacity+16) and needed<=6*len(raw)+4096
        capacity=needed
    encoded=out.raw[:needed]
    return {"normalized":original_response(encoded),"attempts":attempts,
            "result_base64":base64.b64encode(encoded).decode(),"result_sha256":sha(encoded)}
def native_call(function,raw,output_capacity,scratch_capacity):
    source=ctypes.create_string_buffer(raw,max(1,len(raw)))
    out=ctypes.create_string_buffer(b"\xa7"*(output_capacity+16),output_capacity+16)
    scratch=ctypes.create_string_buffer(b"\xa7"*(scratch_capacity+16),scratch_capacity+16)
    result=function(source,len(raw),out,output_capacity,scratch,scratch_capacity)
    assert result>>32==0,"Native foreign ABI status differs"
    assert source.raw[:len(raw)]==raw and out.raw[output_capacity:]==b"\xa7"*16
    assert scratch.raw[scratch_capacity:]==b"\xa7"*16
    status=result&0xffffffff
    assert status in (0,100,101,102,103)
    if scratch_capacity>=128:assert scratch.raw[128:]==b"\xa7"*(scratch_capacity+16-128)
    if status:
        assert out.raw==b"\xa7"*(output_capacity+16)
        if status in (100,102):assert scratch.raw==b"\xa7"*(scratch_capacity+16)
        return {"status":status,"normalized":{"status":status},"output_preserved":True,
                "scratch_preserved":scratch.raw==b"\xa7"*(scratch_capacity+16)}
    length=int.from_bytes(out.raw[8:16],"little")
    assert 16+length<=output_capacity
    encoded=out.raw[:16+length];normalized=native_response(encoded,status)
    assert out.raw[16+length:]==b"\xa7"*(output_capacity+16-16-length)
    return {"status":status,"normalized":normalized,"result_base64":base64.b64encode(encoded).decode(),
            "result_sha256":sha(encoded),"suffix_preserved":True}
def decoder_call(function,raw):
    source=ctypes.create_string_buffer(raw,max(1,len(raw)));capacity=len(raw)+1024
    output=ctypes.create_string_buffer(b"\xa7"*(capacity+16),capacity+16)
    scratch=ctypes.create_string_buffer(b"\xa7"*(len(raw)+16),len(raw)+16)
    result=function(source,len(raw),output,capacity,scratch,len(raw))
    assert result==0 and source.raw[:len(raw)]==raw
    assert output.raw[capacity:]==b"\xa7"*16 and scratch.raw[len(raw):]==b"\xa7"*16
    length=int.from_bytes(output.raw[8:16],"little");assert 256<=length<=capacity
    encoded=output.raw[:length]
    assert encoded[:8]==b"WJACKR01" and int.from_bytes(encoded[40:48],"little")==0
    return encoded
def text_file(path,mode):
    path=Path(path)
    return gzip.open(path,mode+"t",encoding="utf-8",compresslevel=3) if path.name.endswith(".gz") else path.open(mode,encoding="utf-8")
def worker():
    request=json.load(sys.stdin);kind=request["kind"]
    assert kind in ("original","direct","selfhost","pipeline")
    library=Path(request["library"]);assert sha(library.read_bytes())==request["library_sha256"]
    module=ctypes.CDLL(str(library));function=module.f0;function.restype=ctypes.c_uint64
    function.argtypes=[ctypes.c_void_p,ctypes.c_size_t]*(2 if kind=="original" else 3)
    decoder=None
    if kind=="pipeline":
        lib=Path(request["decoder_library"]);assert sha(lib.read_bytes())==request["decoder_library_sha256"]
        decoder_module=ctypes.CDLL(str(lib));decoder=decoder_module.f0;decoder.restype=ctypes.c_uint64
        decoder.argtypes=[ctypes.c_void_p,ctypes.c_size_t]*3
    corpus=Path(request["corpus"]);assert sha(corpus.read_bytes())==request["corpus_sha256"]
    count=0
    with text_file(corpus,"r") as inputs,text_file(request["output"],"w") as output:
        for line in inputs:
            case=json.loads(line);raw=base64.b64decode(case["base64"],validate=True)
            assert len(raw)==case["bytes"] and sha(raw)==case["sha256"]
            capacity=case["output_capacity"];scratch=case["scratch_capacity"]
            if kind=="direct" and max(len(raw),capacity,scratch)>1<<20:continue
            if kind=="pipeline" and "decoder_json" not in case:continue
            if kind=="original":
                row=original_call(function,raw)
            elif kind=="pipeline":
                source=base64.b64decode(case["decoder_json"],validate=True)
                decoded=decoder_call(decoder,source)
                row=native_call(function,decoded,capacity,scratch)
                row.update({"decoder_json_sha256":sha(source),"encoder_input_sha256":sha(decoded),
                            "decoder_result_base64":base64.b64encode(decoded).decode()})
            else:
                row=native_call(function,raw,capacity,scratch)
            row.update({"name":case["name"],"input_sha256":case["sha256"]})
            output.write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n");count+=1
    print(json.dumps({"status":"COMPLETE","kind":kind,"cases":count},sort_keys=True))
if __name__=="__main__":worker()
