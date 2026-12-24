"""Exact existing ln(3) native and MPFR constant/complete scratch readback."""
from pathlib import Path
import ctypes,ctypes.util,hashlib,json,os,struct
from hia.tests.native_support import NativeModule
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ["TRNM_M17_LN3_EVIDENCE"])
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
class MPFRValue(ctypes.Structure):
    _fields_=[("precision",ctypes.c_long),("sign",ctypes.c_int),("exponent",ctypes.c_long),("limbs",ctypes.POINTER(ctypes.c_ulong))]
def independent():
    lib=ctypes.CDLL(ctypes.util.find_library("mpfr"))
    pointer=ctypes.POINTER(MPFRValue)
    for name,args,ret in (("mpfr_init2",[pointer,ctypes.c_long],None),("mpfr_clear",[pointer],None),("mpfr_set_d",[pointer,ctypes.c_double,ctypes.c_int],ctypes.c_int),("mpfr_log",[pointer,pointer,ctypes.c_int],ctypes.c_int),("mpfr_get_d",[pointer,ctypes.c_int],ctypes.c_double),("mpfr_get_version",[],ctypes.c_char_p)):
        fn=getattr(lib,name);fn.argtypes=args;fn.restype=ret
    x,lo,hi=MPFRValue(),MPFRValue(),MPFRValue()
    for v in (x,lo,hi):lib.mpfr_init2(ctypes.byref(v),400)
    try:
        lib.mpfr_set_d(ctypes.byref(x),3.0,0)
        lib.mpfr_log(ctypes.byref(lo),ctypes.byref(x),3)
        lib.mpfr_log(ctypes.byref(hi),ctypes.byref(x),2)
        bits=[struct.unpack("<Q",struct.pack("<d",lib.mpfr_get_d(ctypes.byref(v),0)))[0] for v in (lo,hi)]
        assert bits[0]==bits[1]
        return bits[0],lib.mpfr_get_version().decode()
    finally:
        for v in (x,lo,hi):lib.mpfr_clear(ctypes.byref(v))
def run():
    source=ROOT/"hia/src/bench/logarithm.hepta"
    assert ident(source.read_bytes())=={"bytes":24593,"sha256":"91c1a032912e2ab39defdfd0c35b7c5a2ace3d8f2e667a4cddbaca231f77a73c"}
    bits,version=independent()
    frame=b"BLOG0001"+struct.pack("<Q",0x4008000000000000)
    patterns=[b"\x00"*1041,b"\xff"*1041,b"\xa5"*1041,bytes((i*37+19)&255 for i in range(1041))]
    roles={};footprint=None;calls=0
    for backend in ("direct","selfhost"):
        with NativeModule(source,backend=backend,byte_exports=("f0",)) as native:
            rows=[]
            for scratch in patterns:
                output=b"\xc3"*33
                result=native.call("f0",[frame,output,scratch]).require_returned()
                assert result.value==0 and result.arguments[0]==frame
                out=result.arguments[1];after=result.arguments[2]
                assert struct.unpack("<QQ",out[:16])==(bits,128) and out[16:]==output[16:]
                # Existing phase P=128 means S=40, exactly thirteen slots and two flags.
                assert after[520:992]==scratch[520:992] and after[1000:1008]==scratch[1000:1008] and after[1016:]==scratch[1016:]
                observed=after[:520]+after[992:1000]+after[1008:1016]
                if footprint is None:footprint=observed
                assert observed==footprint
                rows.append({"input_scratch":ident(scratch),"output":ident(out),"complete_scratch":ident(after)})
                calls+=1
            roles[backend]={"artifact_sha256":native.artifact_sha256,"actual_rows":rows}
    assert calls==8 and len(footprint)==536
    (OUT/"ln3-private-footprint.bin").write_bytes(footprint)
    report={"schema":"trnm.m17.bprof-ln3-existing-constant-footprint.v1","status":"PASS_EXISTING_NATIVE_CONSTANT_AND_EXACT_FOOTPRINT","actual_calls":calls,"ln3_binary64_bits":f"{bits:016x}","actual_precision":128,"independent_mpfr_version":version,"independent_directed_400bit_endpoints_round_equal":True,"source":ident(source.read_bytes()),"footprint":ident(footprint),"footprint_ranges":[[0,520],[992,1000],[1008,1016]],"untouched_bytes_exact_all_calls":True,"all_four_initial_scratch_patterns_actual_both_backends":True,"roles":roles,"production_activation":False,"scope":"ordinary numeric existing ln(3) constant only. No new HIA program or stock compiler mutation. A future isolated constant fold must replay the complete exact scratch footprint and preserve untouched ranges."}
    p=OUT/"ln3-footprint-observation.json";p.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"identity":ident(p.read_bytes()),"bits":report["ln3_binary64_bits"],"footprint":report["footprint"],"calls":calls},sort_keys=True))
if __name__=="__main__":run()
