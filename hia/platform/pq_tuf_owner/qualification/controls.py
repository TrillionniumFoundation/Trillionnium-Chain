"""Normal live-memory, public protocol, concurrent-call and C ABI checks."""
from pathlib import Path
import argparse,concurrent.futures,ctypes as C,hashlib,json,struct,subprocess,sys,time,traceback
ROOT=Path(__file__).resolve().parents[4]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from hia.platform.pq_tuf_owner.qualification.api import load,buffer,data
from hia.platform.execution_state.cases import node,object_pairs,primitive,tape
from hia.platform.pq_auth.build_owned import identity

def run(image,image_sha256,output):
    out=Path(output).absolute();out.mkdir(mode=0o700)
    image=Path(image).absolute()
    lib,pq,tuf=load(image,image_sha256)
    started=time.monotonic();rows=[]
    report={"status":"FAIL","image_sha256":image_sha256,"normal_calls_only":True,"fault_injection":False,"rows":rows}
    def note(name,**extra):
        rows.append({"name":name,"status":"PASS",**extra})
        (out/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    def owned(table,method,*args,kind):
        result=table[method](*args);assert result.status==0 and result.value
        assert table["kind"](result.value)==kind
        return result.value
    def value(raw):
        return owned(tuf,"value_from_jvt1",buffer(raw),len(raw),kind=1)
    def refused(method,*args):
        result=tuf[method](*args);assert result.status==104 and not result.value
    def checked_error(method,*args,code):
        h=owned(tuf,method,*args,kind=255);assert tuf["error_code"](h)==code
        assert tuf["drop"](h)==0
    def command(name,args,limit):
        start=time.monotonic()
        with (out/(name+".stdout.raw")).open("xb") as stdout,(out/(name+".stderr.raw")).open("xb") as stderr:
            p=subprocess.run(list(map(str,args)),cwd=ROOT,stdout=stdout,stderr=stderr,timeout=limit,check=False)
        receipt={"argv":list(map(str,args)),"exit_code":p.returncode,"seconds":time.monotonic()-start,
            "timeout_seconds":limit,"stdout":identity(out/(name+".stdout.raw")),"stderr":identity(out/(name+".stderr.raw"))}
        (out/(name+".receipt.json")).write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
        assert p.returncode==0,name
        return receipt
    try:
        command("preflight",["bash","scripts/project-preflight.sh","--audit"],30)
        normal=tape({"a":[1,True,None],"z":"immutable λ"})
        raw=buffer(normal);v=owned(tuf,"value_from_jvt1",raw,len(normal),kind=1)
        assert bytes(raw)==normal
        C.memset(C.addressof(raw),0xA5,len(raw))
        assert data(tuf["value_jvt1"],v)==normal
        note("constructor-independent-input")
        malformed=[
            b"",b"JVT1",b"JVT1"+node(9),b"BAD!"+node(0),tape(None)+b"x",
            b"JVT1"+node(0,b"x"),b"JVT1"+node(1,b"x"),b"JVT1"+node(2,b"x"),
            b"JVT1"+node(3,b"x"*7),b"JVT1"+node(4,b"x"*9),
            b"JVT1"+node(5,struct.pack("<d",float("inf"))),
            b"JVT1"+node(5,struct.pack("<d",float("-inf"))),
            b"JVT1"+node(5,struct.pack("<d",float("nan"))),
            b"JVT1"+node(6,b"\xc0\x80"),b"JVT1"+node(6,b"\xed\xa0\x80"),
            b"JVT1"+node(6,b"\xf4\x90\x80\x80"),
            b"JVT1"+node(7,struct.pack("<I",1)),
            b"JVT1"+node(7,struct.pack("<I",0)+node(0)),
            b"JVT1"+node(8,struct.pack("<I",1)),
            b"JVT1"+node(8,struct.pack("<I",1)+struct.pack("<I",1)+b"\xff"+node(0)),
        ]
        for i,b in enumerate(malformed):
            incoming=buffer(b);before=bytes(incoming)
            refused("value_from_jvt1",incoming,len(b));assert bytes(incoming)==before
            note("malformed-value-"+str(i),bytes=len(b))
        refused("value_from_jvt1",None,0);note("null-constructor-input")
        for i in range(9):
            incoming=normal[:i];refused("value_from_jvt1",buffer(incoming),len(incoming))
        note("all-short-constructor-inputs",count=9)
        seed=owned(pq,"seed_copy",buffer(bytes([177])*32),32,kind=1)
        identity_owner=owned(pq,"public_spki_from_seed",seed,kind=100)
        pin=data(pq["identity_key_id"],identity_owner);spki=data(pq["identity_spki"],identity_owner)
        key=owned(pq,"signing_from_owned_seed",seed,buffer(pin),kind=2)
        verifier=owned(pq,"verifier_from_pinned_spki",buffer(spki),len(spki),buffer(pin),kind=3)
        assert pq["drop"](identity_owner)==0
        scheme=b"ml-dsa-65/1";s=buffer(scheme)
        refused("sign_v1",None,s,len(scheme),v);refused("sign_v1",v,s,len(scheme),v)
        refused("sign_v1",key,s,len(scheme),key);refused("sign_v1",key,s,len(scheme),None)
        refused("sign_v1",key,None,1,v)
        note("live-handle-and-pointer-argument-refusals",count=5)
        refused("sign_v1",key,buffer(b"\xff"),1,v)
        checked_error("sign_v1",key,None,0,v,code=1)
        note("scheme-transport-and-business-distinction")
        for method in ("verify_borrowed_v1","verify_owned_v1"):
            refused(method,key,s,len(scheme),v,None,0)
            refused(method,verifier,s,len(scheme),v,None,1)
            refused(method,verifier,s,len(scheme),key,None,0)
            checked_error(method,verifier,s,len(scheme),v,None,0,code=5)
            checked_error(method,verifier,None,0,v,None,0,code=1)
        note("borrowed-owned-argument-and-ordered-errors",count=10)
        assert tuf["kind"](None)==0 and tuf["drop"](None)==0
        assert tuf["error_code"](v)==(1<<64)-1 and not tuf["signature_bytes"](v).data
        assert not tuf["observation_signed_value"](v) and not tuf["observation_signer_key_id"](v).data
        assert tuf["drop"](key)==104 and pq["kind"](key)==2
        note("wrong-live-kind-accessors-and-nonconsuming-drop")
        signature_owner=owned(tuf,"sign_v1",key,s,len(scheme),v,kind=2)
        signature=data(tuf["signature_bytes"],signature_owner)
        assert tuf["drop"](signature_owner)==0
        def thread_case(index):
            mode="verify_borrowed_v1" if index%2==0 else "verify_owned_v1"
            owner=owned(tuf,mode,verifier,buffer(scheme),len(scheme),v,buffer(signature),len(signature),kind=3 if index%2==0 else 4)
            child=tuf["observation_signed_value"](owner)
            assert child and (child==v if index%2==0 else child!=v)
            assert data(tuf["value_jvt1"],child)==normal
            assert data(tuf["observation_signer_key_id"],owner)==pin
            assert tuf["drop"](owner)==0
            return index
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            assert sorted(pool.map(thread_case,range(32)))==list(range(32))
        assert data(tuf["value_jvt1"],v)==normal
        note("concurrent-immutable-shared-inputs",calls=32,threads=8,borrowed=16,owned=16)
        retained=[]
        for _ in range(8):
            h=owned(tuf,"verify_owned_v1",verifier,s,len(scheme),v,buffer(signature),len(signature),kind=4)
            child=tuf["observation_signed_value"](h);assert child!=v
            retained.append((h,child))
        assert len({p for _,p in retained})==8
        assert tuf["drop"](v)==0 and pq["drop"](key)==0 and pq["drop"](verifier)==0
        for h,child in reversed(retained):
            assert data(tuf["value_jvt1"],child)==normal and data(tuf["observation_signer_key_id"],h)==pin
            assert tuf["drop"](h)==0
        note("eight-independent-owned-results-outlive-all-inputs",results=8)
        tools={}
        for name in ("cc","c++"):
            p=Path("/usr/bin",name).resolve(strict=True);tools[name]={"path":str(p),**identity(p)}
        source=HERE/"consumer.c";header=HERE.parent/"pq_tuf_owner.h";source_before={str(p):identity(p) for p in (source,header)}
        shutil_source=out/"consumer.c";shutil_source.write_bytes(source.read_bytes())
        binary=out/"consumer"
        command("compile-c",[tools["cc"]["path"],"-std=c11","-Wall","-Wextra","-Werror","-O2",
            "-I",ROOT,source,"-L",image.parent,"-l:"+image.name,"-Wl,-rpath,"+str(image.parent),"-o",binary],60)
        command("execute-c",[binary],60)
        assert (out/"execute-c.stdout.raw").read_bytes()==b"normal_c_abi_lifetimes=PASS\n"
        note("ordinary-compiled-c-abi-and-owner-lifetimes",binary=identity(binary))
        cpp=out/"header.cpp";cpp.write_text('#include "hia/platform/pq_tuf_owner/pq_tuf_owner.h"\nint main(){return int(TRNM_TUF_VALUE)-1;}\n')
        command("compile-cxx-header",[tools["c++"]["path"],"-std=c++17","-Wall","-Wextra","-Werror","-fsyntax-only","-I",ROOT,cpp],30)
        note("cxx-public-header-admitted")
        assert all(identity(Path(p))==value for p,value in source_before.items())
        assert identity(image)["sha256"]==image_sha256
        for tool in tools.values():assert identity(Path(tool["path"]))=={k:tool[k] for k in ("bytes","sha256")}
        report.update(status="PASS",source_after="PASS",tools=tools)
        return report
    except BaseException:
        report["traceback"]=traceback.format_exc();raise
    finally:
        report["seconds"]=time.monotonic()-started
        (out/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--image",type=Path,required=True);p.add_argument("--image-sha256",required=True)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    r=run(a.image,a.image_sha256,a.output)
    print(json.dumps({"status":r["status"],"groups":len(r["rows"]),"seconds":r["seconds"]},sort_keys=True))
