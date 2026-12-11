"""Ordinary isolated calls into exact original and genuine HIA ingress decoders."""
from __future__ import annotations
import base64,ctypes,gzip,hashlib,json,re,struct,sys
from pathlib import Path
U64=(1<<64)-1
HEADER=256
PRIVATE=2048
FIELDS=("request_id","task_id","channel","user_id","session_id","text","idempotency_key","status",
"created_at_unix_ms","assigned_worker","assigned_at_unix_ms","model_output","provider_request_id",
"provenance_schema_version","llm_provenance","result_hash","verifier_status","resolution_code",
"commit_tx_hash","reveal_tx_hash","adapter_error","reputation_delta")
PROVENANCE=("provider","model","adapter","agent_protocol","compliance_profile")
SYNTAX={"EOF while parsing a list":1,"EOF while parsing an object":2,"EOF while parsing a string":3,
"EOF while parsing a value":4,"expected ':'":5,"expected ',' or ']'":6,"expected ',' or '}'":7,
"expected ident":8,"expected value":9,"invalid escape":10,"invalid number":11,"number out of range":12,
"invalid unicode code point":13,"control character (\\u0000-\\u001F) found while parsing a string":14,
"key must be a string":15,"lone leading surrogate in hex escape":16,"trailing comma":17,
"trailing characters":18,"unexpected end of hex escape":19}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def normalize_original(value):
    if value["ok"]:return value
    text=value["message"].rsplit(" at line ",1)[0]
    code=SYNTAX.get(text.replace(chr(96),"'"));field=U64;length=0;record=0
    for prefix,candidate in (("missing field ",40),("duplicate field ",41)):
        if text.startswith(prefix):
            name=text[len(prefix):].strip(chr(96))
            assert name in FIELDS or name in PROVENANCE,text
            code=candidate;field=FIELDS.index(name) if name in FIELDS else 32+PROVENANCE.index(name)
    for name,count,index in (("MessageIngressRecord",22,0),("LlmProvenanceRecord",5,1)):
        match=re.fullmatch(r"invalid length (\d+), expected struct "+name+" with "+str(count)+" elements",text)
        if match:code,length,record=42,int(match[1]),index
    for prefix,suffix,candidate in (
        ("invalid type: ",", expected struct MessageIngressRecord",43),
        ("invalid type: ",", expected u64",44),("invalid value: ",", expected u64",45),
        ("invalid type: ",", expected a string",46),
        ("invalid type: ",", expected struct LlmProvenanceRecord",47),
        ("invalid type: ",", expected i32",48),("invalid value: ",", expected i32",49)):
        if text.startswith(prefix) and text.endswith(suffix):code=candidate
    assert code is not None,"Unmapped actual original diagnostic: "+text
    return {"ok":False,"line":value["line"],"column":value["column"],
            "category":{"Syntax":1,"Data":2,"Eof":3,"Io":4}[value["category"]],
            "code":code,"field":field,"length":length,"record":record}
def unexpected_original(value):
    if value["ok"]:return None
    text=value["message"].rsplit(" at line ",1)[0]
    if not (text.startswith("invalid type: ") or text.startswith("invalid value: ")):return None
    observed=text.split(": ",1)[1].rsplit(", expected ",1)[0].replace(chr(96),"'")
    if observed=="null":return 1,0
    if observed in ("boolean 'true'","boolean 'false'"):return 2,int("true" in observed)
    match=re.fullmatch(r"integer .(-?\d+).",observed)
    if match:
        value=int(match[1]);return (3 if value>=0 else 4),value&U64
    match=re.fullmatch(r"floating point .(.+).",observed)
    if match:return 5,struct.unpack("<Q",struct.pack("<d",float(match[1])))[0]
    if observed.startswith("string "):return 6,None
    if observed=="sequence":return 7,0
    if observed=="map":return 8,0
    raise AssertionError("Unexpected original diagnostic shape: "+observed)
def wire_value(raw):
    assert raw[:8]==b"WJINGE01" and len(raw)>=16 and int.from_bytes(raw[8:16],"little")==1
    at=16
    def integer(width,signed=False):
        nonlocal at
        assert at+width<=len(raw);value=int.from_bytes(raw[at:at+width],"little",signed=signed);at+=width;return value
    def string():
        nonlocal at
        length=integer(8);assert at+length<=len(raw)
        value=raw[at:at+length].decode("utf-8");at+=length;return value
    def option(read):
        tag=integer(1);assert tag in (0,1);return read() if tag else None
    value={}
    for i,name in enumerate(FIELDS):
        if i==1:value[name]=integer(8)
        elif i==8:value[name]=str(integer(16))
        elif i<9:value[name]=string()
        elif i==10:value[name]=option(lambda:str(integer(16)))
        elif i==14:value[name]=option(lambda:{n:option(string) for n in PROVENANCE})
        elif i==21:value[name]=option(lambda:integer(4,True))
        else:value[name]=option(string)
    assert at==len(raw),"Trailing private typed wire"
    return value
def wire_observation(raw):
    wire_value(raw)
    return {"ok":True,"wire_bytes":len(raw),"wire_sha256":sha(raw)}
def original_response(encoded):
    assert encoded[:8]==b"WJIORA01" and len(encoded)>=16
    status=int.from_bytes(encoded[8:16],"little")
    assert status in (0,1)
    observation=wire_observation(encoded[16:]) if status==0 else json.loads(encoded[16:])
    assert observation["ok"]==(status==0)
    return observation
def original_call(function,raw):
    source=ctypes.create_string_buffer(raw,max(1,len(raw)));capacity=max(4096,len(raw)+PRIVATE)
    attempts=[]
    while True:
        out=ctypes.create_string_buffer(b"\xa7"*(capacity+16),capacity+16)
        needed=function(source,len(raw),out,capacity);attempts.append({"capacity":capacity,"needed":needed})
        assert source.raw[:len(raw)]==raw and out.raw[capacity:]==b"\xa7"*16
        if needed<=capacity:break
        assert out.raw==b"\xa7"*(capacity+16) and needed<=16*len(raw)+65536
        capacity=needed
    encoded=out.raw[:needed];observation=original_response(encoded)
    return {"observation":observation,"normalized":normalize_original(observation),
            "unexpected":unexpected_original(observation),"attempts":attempts,
            "result_base64":base64.b64encode(encoded).decode("ascii"),"result_sha256":sha(encoded)}
def native_response(encoded,status):
    assert len(encoded)>=HEADER
    words=struct.unpack("<32Q",encoded[:HEADER])
    assert words[0]==int.from_bytes(b"WJINGD01","little") and words[1]==len(encoded) and words[5]==status
    assert words[16:]==(0,)*16
    if status:
        assert len(encoded)==HEADER and words[12:15]==(0,)*3 and words[15] in (0,1)
        value={"ok":False,"line":words[2],"column":words[3],"category":words[4],
               "code":status,"field":words[10],"length":words[11],"record":words[15]}
    else:
        assert words[2:10]==(0,)*8 and words[10]==U64 and words[11]==0 and words[15]==0
        assert words[12]==HEADER and words[13]==len(encoded)-HEADER and words[14]==1
        value=wire_observation(encoded[HEADER:])
    return list(words),value
def native_call(function,raw,*,output_capacity=None,scratch_capacity=None):
    output_capacity=len(raw)+PRIVATE if output_capacity is None else output_capacity
    scratch_capacity=len(raw)+PRIVATE if scratch_capacity is None else scratch_capacity
    source=ctypes.create_string_buffer(raw,max(1,len(raw)))
    out=ctypes.create_string_buffer(b"\xa7"*(output_capacity+16),output_capacity+16)
    scratch=ctypes.create_string_buffer(b"\xa7"*(scratch_capacity+16),scratch_capacity+16)
    result=function(source,len(raw),out,output_capacity,scratch,scratch_capacity)
    assert result>>32==0,"Native foreign ABI status differs"
    assert source.raw[:len(raw)]==raw and out.raw[output_capacity:]==b"\xa7"*16 and scratch.raw[scratch_capacity:]==b"\xa7"*16
    code=result&0xffffffff
    if code==100:
        assert out.raw==b"\xa7"*(output_capacity+16) and scratch.raw==b"\xa7"*(scratch_capacity+16)
        return {"status":100,"preserved":True}
    assert output_capacity>=len(raw)+PRIVATE and scratch_capacity>=len(raw)+PRIVATE
    encoded_length=struct.unpack_from("<Q",out.raw,8)[0]
    assert HEADER<=encoded_length<=output_capacity
    encoded=out.raw[:encoded_length];words,value=native_response(encoded,code)
    if code:
        assert words[8]<=words[9]<=len(raw)
        if code>=43 and words[6]==6:
            observed=json.loads(raw[words[8]:words[9]])
            assert isinstance(observed,str) and len(observed.encode("utf-8"))==words[7]
    return {"status":code,"words":words,"normalized":value,
            "result_base64":base64.b64encode(encoded).decode("ascii"),"result_sha256":sha(encoded)}
def text_file(path,mode):
    path=Path(path)
    return gzip.open(path,mode+"t",encoding="utf-8",compresslevel=3) if path.name.endswith(".gz") else path.open(mode,encoding="utf-8")
def worker():
    request=json.load(sys.stdin);kind=request["kind"];library=Path(request["library"])
    assert kind in ("original","direct","selfhost") and sha(library.read_bytes())==request["library_sha256"]
    module=ctypes.CDLL(str(library));function=module.f0;function.restype=ctypes.c_uint64
    function.argtypes=[ctypes.c_void_p,ctypes.c_size_t]* (2 if kind=="original" else 3)
    if "capacity_cases" in request:
        assert kind!="original";count=0
        with text_file(request["output"],"w") as output:
            for case in request["capacity_cases"]:
                raw=base64.b64decode(case["base64"],validate=True)
                row=native_call(function,raw,output_capacity=case["output_capacity"],scratch_capacity=case["scratch_capacity"])
                row.update({"name":case["name"],"input_sha256":sha(raw)})
                output.write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n");count+=1
        print(json.dumps({"status":"COMPLETE","kind":kind,"capacity_cases":count},sort_keys=True));return
    corpus=Path(request["corpus"]);assert sha(corpus.read_bytes())==request["corpus_sha256"]
    count=0
    with text_file(corpus,"r") as inputs,text_file(request["output"],"w") as output:
        for line in inputs:
            case=json.loads(line);raw=base64.b64decode(case["base64"],validate=True)
            assert len(raw)==case["bytes"] and sha(raw)==case["sha256"]
            if kind=="direct" and len(raw)+PRIVATE>1<<20:continue
            row=original_call(function,raw) if kind=="original" else native_call(function,raw)
            row.update({"name":case["name"],"input_sha256":case["sha256"]})
            output.write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n");count+=1
    print(json.dumps({"status":"COMPLETE","kind":kind,"cases":count},sort_keys=True))
if __name__=="__main__":worker()
