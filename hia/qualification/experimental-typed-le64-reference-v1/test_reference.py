"""Actual independent experimental interpreter vs Rust stdlib fixtures."""
from pathlib import Path
from collections import Counter
import copy,hashlib,json,os,random,subprocess
from reference import SCHEMA,PARAMETERS,MAX_U64,MAX_OPERATIONS,View,execute,verify,decode,ProgramRejected

ROOT=Path(__file__).parent
OUT=Path(os.environ["TRNM_EXPERIMENTAL_LE64_EVIDENCE"])
def ident(path):
    raw=path.read_bytes()
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def program(operations,effects,ret):
    return {"schema":SCHEMA,"views":{"source":"read","destination":"write"},"parameters":list(PARAMETERS),"effects":effects,"operations":operations,"return":ret}
def load(offset="read_offset",name="v"):
    return {"op":"load_le64","view":"source","offset":offset,"out":name}
def store(offset="write_offset",value="scalar"):
    return {"op":"store_le64","view":"destination","offset":offset,"value":value}
def add(left="v",right="delta",out="sum"):
    return {"op":"add_wrap_u64","left":left,"right":right,"out":out}
PROGS={"load":program([load()],["read"],"v"),"store":program([store()],["write"],"scalar"),"transform":program([load(),add(),store(value="sum")],["read","write"],"sum")}
def call(p,s,o,r,w,scalar,delta,*,alias=False):
    src=View("a","read",s);dst=View("a" if alias else "b","write",o)
    result=execute(p,src,dst,dict(zip(PARAMETERS,(r,w,scalar,delta))))
    assert result.source==s and src.data==s and dst.data==o
    if result.status!="OK":
        assert result.value is None and result.destination==o
    return result
def cases():
    # Each possible byte at each significance, all source and output alignments.
    for pos in range(8):
        for octet in range(256):
            value=octet<<(8*pos)
            r=(pos+octet)%8;w=(7*pos+octet)%8
            src=b"p"*r+value.to_bytes(8,"little")+b"tail"
            out=b"\xa5"*(w+8+5)
            for kind in PROGS:
                yield kind,src,out,r,w,value,17,"byte-significance"
    edges=(0,1,15,16,17,255,256,65535,65536,2**32-1,2**32,2**63-1,2**63,MAX_U64-1,MAX_U64)
    for align in range(8):
        for v in edges:
            for delta in (0,1,17,MAX_U64):
                s=b"X"*align+v.to_bytes(8,"little")
                o=b"Y"*(8+align)
                yield "transform",s,o,align,align,v,delta,"carry-and-end-boundary"
    # All ordinary short/end/one-short boundaries and extreme unsigned offsets.
    for n in range(18):
        for off in (*range(19),MAX_U64-7,MAX_U64):
            data=bytes(range(n))
            yield "load",data,b"Z"*12,off,0,0,0,"read-geometry"
            yield "store",b"",data,0,off,MAX_U64,0,"write-geometry"
            yield "transform",data,b"Z"*8,off,0,1,1,"transform-read"
            yield "transform",b"12345678",data,0,off,1,1,"transform-write"
    # Both errors must pick the first source operation.
    yield "transform",b"",b"",MAX_U64,MAX_U64,0,0,"both-invalid"
    rng=random.Random(723)
    for i in range(512):
        r=rng.randrange(0,8);w=rng.randrange(0,8)
        v=rng.getrandbits(64);d=rng.getrandbits(64)
        s=bytes(rng.getrandbits(8) for _ in range(r))+v.to_bytes(8,"little")+b"end"
        o=bytes(rng.getrandbits(8) for _ in range(w+8+3))
        yield "transform",s,o,r,w,v,d,"random"
def reject(p,label):
    try:
        verify(p)
    except ProgramRejected as err:
        assert str(err)==label,(str(err),label)
    else:
        raise AssertionError("malformed document admitted: "+label)
def malformed():
    base=PROGS["transform"];rows=[]
    def changed(key,value,label):
        p=copy.deepcopy(base);p[key]=value;rows.append((p,label))
    changed("schema","hepta.hia.program.v8","SCHEMA")
    changed("schema","trnm.experimental.numeric-le64.program.v2","SCHEMA")
    changed("views",{"source":"write","destination":"write"},"VIEWS")
    changed("views",{"source":"read","destination":"write","extra":"read"},"VIEWS")
    changed("parameters",["read_offset","write_offset","delta","scalar"],"PARAMETERS")
    changed("effects",["write","read"],"EFFECTS")
    changed("effects",["read"],"EFFECTS")
    changed("effects",["read","read","write"],"EFFECTS")
    changed("effects",["read","unknown","write"],"EFFECTS")
    changed("operations",[],"OPERATION_EXTENT")
    changed("operations",[{}]*(MAX_OPERATIONS+1),"OPERATION_EXTENT")
    changed("operations",[{"op":"other"}],"OPCODE")
    changed("operations",[{"op":False}],"OPERATION")
    p=copy.deepcopy(base);p["extra"]=0;rows.append((p,"DOCUMENT_FIELDS"))
    p=copy.deepcopy(base);del p["return"];rows.append((p,"DOCUMENT_FIELDS"))
    for key,value,label in (("view","destination","LOAD_VIEW"),("offset",-1,"OFFSET"),("offset",MAX_U64+1,"OFFSET"),("offset",True,"OFFSET"),("offset","scalar","OFFSET"),("out","scalar","SSA_OUTPUT"),("out","read_offset","SSA_OUTPUT"),("out","BadName","SSA_OUTPUT")):
        p=copy.deepcopy(base);p["operations"][0][key]=value;rows.append((p,label))
    p=copy.deepcopy(base);p["operations"][0]["extra"]=0;rows.append((p,"LOAD_FIELDS"))
    p=copy.deepcopy(base);p["operations"][1]["left"]="missing";rows.append((p,"SSA_VALUE"))
    p=copy.deepcopy(base);p["operations"][1]["out"]="v";rows.append((p,"SSA_OUTPUT"))
    p=copy.deepcopy(base);p["operations"][2]["view"]="source";rows.append((p,"STORE_VIEW"))
    p=copy.deepcopy(base);p["operations"][2]["value"]="write_offset";rows.append((p,"SSA_VALUE"))
    p=copy.deepcopy(base);p["operations"][2]["out"]="unexpected";rows.append((p,"STORE_FIELDS"))
    changed("return","missing","RETURN")
    for p,label in rows:reject(p,label)
    for raw,label in (("{","DOCUMENT_JSON"),('{"schema":1,"schema":2}',"DUPLICATE_FIELD"),(" "*8193,"DOCUMENT_EXTENT")):
        try:decode(raw)
        except ProgramRejected as err:assert str(err)==label
        else:raise AssertionError(label)
    return len(rows)+3
def extra():
    s=b"12345678";o=b"z"*16;params=dict(zip(PARAMETERS,(0,0,1,2)))
    rejected=call(PROGS["transform"],s,o,0,0,1,2,alias=True)
    assert rejected.status=="ALIAS" and rejected.destination==o
    for val in (-1,MAX_U64+1,True,None):
        p={**params,"scalar":val}
        assert execute(PROGS["store"],View("a","read",s),View("b","write",o),p).status=="CALL_PARAMETERS"
    assert execute(PROGS["store"],View("a","read",s),View("b","write",o),{"scalar":1}).status=="CALL_PARAMETERS"
    for v in (View("a","write",s),View("a","read",bytearray(s))):
        try:execute(PROGS["store"],v,View("b","write",o),params)
        except ProgramRejected as err:assert str(err)=="CALL_VIEWS"
        else:raise AssertionError("bad view mode/type")
    # Two writes on one distinct destination, second short: no first write leaks.
    p=program([store(0),store(9)],["write"],"scalar")
    actual=call(p,s,o,0,0,1,0)
    assert actual.status=="WRITE_BOUNDS" and actual.destination==o
    # Instruction-order refusal after earlier valid store, then invalid source range.
    p=program([store(0),load(1)],["read","write"],"v")
    actual=call(p,s,o,0,0,1,0)
    assert actual.status=="READ_BOUNDS" and actual.destination==o
    # Overlap within the one logical destination is deterministic sequential writes.
    p=program([store(0),store(2,"delta")],["write"],"delta")
    actual=call(p,s,o,0,0,0x0102030405060708,0x1122334455667788)
    want=bytearray(o);want[0:8]=(0x0102030405060708).to_bytes(8,"little");want[2:10]=(0x1122334455667788).to_bytes(8,"little")
    assert actual.status=="OK" and actual.destination==bytes(want)
    # Equal contents are allowed when logical view identities are distinct.
    actual=call(PROGS["transform"],s,s,0,0,0,0)
    assert actual.status=="OK" and actual.destination==s
    # Literal unaligned offset and unsigned wrap.
    p=program([load(1),add(),store(3,"sum")],["read","write"],"sum")
    actual=call(p,b"X"+MAX_U64.to_bytes(8,"little"),o,MAX_U64,MAX_U64,1,1)
    assert actual.status=="OK" and actual.destination==o[:3]+b"\x00"*8+o[11:] and actual.value==0
    return 13
def run():
    schema=json.loads((ROOT/"schema.json").read_text())
    assert schema["schema"]==SCHEMA and schema["fixed_parameters"]==list(PARAMETERS)
    assert schema["max_operations"]==MAX_OPERATIONS and schema["stock_hia_core"] is False
    for p in PROGS.values():assert decode(json.dumps(p))==p and verify(p)
    rejects=malformed();extra_count=extra()
    rows=list(cases());lines=[];expected=[];counts=Counter();status_counts=Counter()
    for kind,s,o,r,w,scalar,delta,category in rows:
        answer=call(PROGS[kind],s,o,r,w,scalar,delta)
        lines.append("|".join((kind,s.hex(),o.hex(),str(r),str(w),str(scalar),str(delta))))
        expected.append("|".join((answer.status,str(answer.value) if answer.value is not None else "-",answer.destination.hex())))
        counts[category]+=1;status_counts[answer.status]+=1
    rustc=os.environ["RUSTC"]
    version=subprocess.check_output([rustc,"--version"],text=True).strip()
    assert version.split()[1]=="1.95.0"
    binary=OUT/"rust-reference"
    subprocess.run([rustc,"--edition=2021","-C","opt-level=3",str(ROOT/"rust_reference.rs"),"-o",str(binary)],check=True)
    fixture=("\n".join(lines)+"\n").encode()
    original=subprocess.run([str(binary)],input=fixture,capture_output=True,check=True,timeout=20)
    assert not original.stderr
    answers=original.stdout.decode().splitlines()
    assert answers==expected,"Rust fixture parity mismatch"
    (OUT/"public-synthetic-fixture.txt").write_bytes(fixture)
    (OUT/"rust-reference-results.txt").write_bytes(original.stdout)
    report={"schema":"trnm.experimental.numeric-le64.reference-observation.v1","status":"PASS_EXPERIMENTAL_REFERENCE_ONLY","actual_independent_rust_fixture_cases":len(rows),"interpreter_by_category":dict(counts),"actual_outcomes":dict(status_counts),"malformed_program_and_json_refusals":rejects,"additional_interpreter_controls":extra_count,"all_complete_destination_and_scalar_outputs_match_rust":True,"all_input_views_unchanged":True,"all_ordinary_refusals_destination_unchanged":True,"source_identities":{p:ident(ROOT/p) for p in ("reference.py","schema.json","rust_reference.rs","test_reference.py")},"fixture_identity":ident(OUT/"public-synthetic-fixture.txt"),"rust_result_identity":ident(OUT/"rust-reference-results.txt"),"rust_native_reference_binary":ident(binary),"rust_version":version,"authority":"HOLD_EXPERIMENTAL_LANGUAGE_CAPABILITY","stock_hia_core_changed":False,"native_hia_direct_qualified":False,"native_hia_selfhost_qualified":False,"production_activation":False,"whole_chain_native":False,"scope":"closed independent experimental schema and reference interpreter; fixed immutable view roles; no native addresses or general borrow graph; actual Rust standard-library numeric oracle only"}
    p=OUT/"public-observation.json";p.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"identity":ident(p),"result":report},sort_keys=True))
if __name__=="__main__":run()
