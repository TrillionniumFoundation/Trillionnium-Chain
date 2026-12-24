"""Ordinary public ABI observations of the actual combined native library."""
from pathlib import Path
from collections import Counter
import argparse,ctypes as C,hashlib,json,struct,sys,time,traceback
ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT))
from hia.platform.pq_tuf_owner.qualification.api import load,Result,View,buffer,data
from hia.platform.execution_state.cases import tape

def run(image,image_sha256,corpus,output):
    out=Path(output).absolute();out.mkdir(mode=0o700)
    lib,pq,tuf=load(image,image_sha256)
    live={"pq":set(),"tuf":set()};counts=Counter();started=time.monotonic()
    report={"status":"FAIL","image_sha256":image_sha256,"original_executed":False,"cases":0,"variants":0}
    callfile=(out/"calls.jsonl").open("x");rowsfile=(out/"observations.jsonl").open("x")
    label="construct-keys"
    def call(family,name,*args):
        table=pq if family=="pq" else tuf
        result=table[name](*args);counts[family+"."+name]+=1
        entry={"case":label,"function":family+"."+name}
        if isinstance(result,Result):
            entry.update(status=result.status,value=result.value)
            if result.status==0:
                assert result.value and result.value not in live[family]
                live[family].add(result.value)
            else:assert not result.value
        elif isinstance(result,View):
            entry.update(size=result.size,pointer=result.data)
            if result.data:entry["sha256"]=hashlib.sha256(C.string_at(result.data,result.size)).hexdigest()
        else:entry["value"]=result
        callfile.write(json.dumps(entry,sort_keys=True)+"\n");callfile.flush()
        return result
    def owned(family,name,*args,kind=None):
        result=call(family,name,*args);assert result.status==0,(label,family,name,result.status)
        if kind is not None:assert call(family,"kind",result.value)==kind,(label,family,name)
        return result.value
    def view(family,name,value):
        result=call(family,name,value);assert result.data
        return C.string_at(result.data,result.size)
    def drop(family,value):
        assert value in live[family]
        assert call(family,"drop",value)==0
        live[family].remove(value)
    def key(seed):
        seed_handle=owned("pq","seed_copy",buffer(bytes([seed])*32),32,kind=1)
        identity=owned("pq","public_spki_from_seed",seed_handle,kind=100)
        spki=view("pq","identity_spki",identity);pin=view("pq","identity_key_id",identity)
        signing=owned("pq","signing_from_owned_seed",seed_handle,buffer(pin),kind=2)
        live["pq"].remove(seed_handle)
        verifier=owned("pq","verifier_from_pinned_spki",buffer(spki),len(spki),buffer(pin),kind=3)
        drop("pq",identity)
        return signing,verifier,pin
    def new_value(raw):
        incoming=buffer(raw);before=bytes(incoming)
        handle=owned("tuf","value_from_jvt1",incoming,len(raw),kind=1)
        assert bytes(incoming)==before
        # Ordinary lifetime check: constructor result owns a copy of its input.
        C.memset(C.addressof(incoming),0xA5,len(incoming))
        return handle
    def error(handle):
        code=call("tuf","error_code",handle)
        text=owned("tuf","error_display",handle,kind=5)
        display=view("tuf","error_text_bytes",text).decode()
        drop("tuf",text)
        crypto=None
        if code==5:
            crypto=[call("tuf",n,handle) for n in ("crypto_error_code","crypto_error_detail_a","crypto_error_detail_b")]
        drop("tuf",handle)
        return {"status":code,"display":display,"crypto":crypto}
    def verification(verifier,scheme,value,signature,owned_mode,normalized):
        method="verify_owned_v1" if owned_mode else "verify_borrowed_v1"
        handle=owned("tuf",method,verifier,buffer(scheme),len(scheme),value,buffer(signature),len(signature))
        kind=call("tuf","kind",handle)
        if kind==255:return error(handle)
        assert kind==(4 if owned_mode else 3)
        signed=call("tuf","observation_signed_value",handle)
        assert signed and ((signed!=value) if owned_mode else (signed==value))
        actual=view("tuf","value_jvt1",signed);assert actual==normalized
        result={"status":0,"signer_key_id":view("tuf","observation_signer_key_id",handle).hex(),
            "signed_value_matches_input":True}
        result["independent_clone" if owned_mode else "same_value_pointer"]=True
        drop("tuf",handle)
        return result
    try:
        signing,verifier,pin=key(177);other_signing,other_verifier,other_pin=key(178)
        with Path(corpus).open() as incoming:
            for line in incoming:
                row=json.loads(line);label=row["name"]
                raw=bytes.fromhex(row["request_hex"]);size=struct.unpack_from("<Q",raw)[0]
                scheme=raw[8:8+size];rawvalue=raw[8+size:]
                value=new_value(rawvalue);normalized=view("tuf","value_jvt1",value)
                signature_handle=owned("tuf","sign_v1",signing,buffer(scheme),len(scheme),value)
                if call("tuf","kind",signature_handle)==255:
                    sign=error(signature_handle);signature=b""
                else:
                    assert call("tuf","kind",signature_handle)==2
                    signature=view("tuf","signature_bytes",signature_handle)
                    sign={"status":0,"signature_hex":signature.hex()}
                    drop("tuf",signature_handle)
                variants=[]
                for mode in row["variants"]:
                    sig=signature;selected=value;selected_norm=normalized;v=verifier
                    if mode=="good":pass
                    elif mode=="empty":sig=b""
                    elif mode=="short":sig=sig[:-1]
                    elif mode=="long":sig+=b"\0"
                    elif mode=="flip":
                        sig=bytes([1]) if not sig else sig[:3]+bytes([sig[3]^1])+sig[4:]
                    elif mode=="zero":sig=bytes(3309)
                    elif mode=="wrong-key":v=other_verifier
                    elif mode=="wrong-value":
                        selected_norm=tape({"different":True});selected=new_value(selected_norm)
                    elif mode=="raw-message":
                        message=b"arbitrary non-TUF message"
                        s=owned("pq","sign_exact_message",signing,buffer(message),len(message),kind=101)
                        sig=view("pq","signature_bytes",s);drop("pq",s)
                    else:raise ValueError(mode)
                    borrowed=verification(v,scheme,selected,sig,False,selected_norm)
                    cloned=verification(v,scheme,selected,sig,True,selected_norm)
                    variants.append({"mode":mode,"borrowed":borrowed,"cloned":cloned})
                    if selected!=value:drop("tuf",selected)
                    report["variants"]+=1
                assert view("tuf","value_jvt1",value)==normalized
                result={"name":label,"normalized_hex":normalized.hex(),"sign":sign,"variants":variants,
                    "input_unchanged":True,"key_id":pin.hex(),"other_key_id":other_pin.hex()}
                rowsfile.write(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n");rowsfile.flush()
                drop("tuf",value);report["cases"]+=1
                print(json.dumps({"case":label,"sign":sign["status"],"variants":len(variants)}),flush=True)
        for value in (other_verifier,other_signing,verifier,signing):drop("pq",value)
        assert not any(live.values()),live
        report.update(status="PASS",owned_handles_remaining=0)
        return report
    except BaseException:
        report["traceback"]=traceback.format_exc();raise
    finally:
        callfile.close();rowsfile.close()
        report.update(seconds=time.monotonic()-started,calls=dict(counts),
            observations={"bytes":(out/"observations.jsonl").stat().st_size,
                "sha256":hashlib.sha256((out/"observations.jsonl").read_bytes()).hexdigest()})
        (out/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--image",type=Path,required=True);p.add_argument("--image-sha256",required=True)
    p.add_argument("--corpus",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();r=run(a.image,a.image_sha256,a.corpus,a.output)
    print(json.dumps({k:r[k] for k in ("status","cases","variants","seconds")},sort_keys=True))
