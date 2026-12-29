"""Existing BTXT0001 operation zero against original Rust basename text."""
import argparse
import ctypes
import hashlib
import json
import struct
import subprocess
from pathlib import Path

A5=b"\xa5"
MAX=(1<<64)-1
OUT=64
WORK=16

def corpus():
    values=list(range(10000))
    for base in (2,10):
        for n in range(1,65 if base==2 else 20):
            for delta in (-2,-1,0,1,2):
                value=base**n+delta
                if 0<=value<=MAX: values.append(value)
    values.extend([MAX-d for d in range(128)])
    x=0x6a09e667f3bcc909
    for _ in range(8192):
        x^=(x<<13)&MAX;x^=x>>7;x^=(x<<17)&MAX
        values.append(x)
    return values

def request(value):
    return b"BTXT0001"+struct.pack("<4Q",0,value,0,0)

def bind(p):
    f=ctypes.CDLL(str(p.resolve())).f0
    f.restype=ctypes.c_uint32
    f.argtypes=[ctypes.c_void_p,ctypes.c_size_t]*3
    return f

def call(f,data,offset=16,out=OUT,work=WORK):
    i=ctypes.create_string_buffer(A5*offset+data+A5*16)
    o=ctypes.create_string_buffer(A5*(offset+out+16))
    w=ctypes.create_string_buffer(A5*(offset+work+16))
    before=i.raw
    status=f(ctypes.byref(i,offset),len(data),ctypes.byref(o,offset),out,ctypes.byref(w,offset),work)
    assert i.raw==before
    assert o.raw[:offset]==A5*offset and o.raw[offset+out:]==A5*16+b"\0"
    assert w.raw==A5*(offset+work+16)+b"\0"
    return status,o.raw[offset:offset+out]

def decode(status,reply,val):
    assert status==0 and len(reply)>=28
    count=struct.unpack("<Q",reply[:8])[0]
    assert 1<=count<=20
    text=reply[8:8+count]
    assert text.isdigit() and (len(text)==1 or text[0]!=48)
    assert int(text)==val and reply[8+count:]==A5*(len(reply)-8-count)
    return b"executor-profile-summary-"+text+b".txt"

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("original","direct","selfhost","output"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    values=corpus()
    raw="".join(str(v)+"\n" for v in values).encode()
    original=subprocess.check_output([str(a.original.resolve())],input=raw)
    expected=original.splitlines()
    assert len(expected)==len(values)
    report={"schema":"trnm.bench.profile-epoch-basename.differential.v1",
        "cases":len(values),"distinct_values":len(set(values)),
        "original_input_sha256":hashlib.sha256(raw).hexdigest(),
        "original_output_bytes":len(original),"original_output_sha256":hashlib.sha256(original).hexdigest(),
        "original_executable_sha256":sha(a.original),"backends":{}}
    exemplar=request(MAX)
    invalid=[(exemplar[:-1],OUT,WORK,1),(exemplar+b"x",OUT,WORK,1),
             (b"X"+exemplar[1:],OUT,WORK,2),
             (exemplar[:8]+struct.pack("<Q",4)+exemplar[16:],OUT,WORK,3),
             (exemplar[:24]+struct.pack("<Q",1)+exemplar[32:],OUT,WORK,3),
             (exemplar[:32]+struct.pack("<Q",41),OUT,WORK,3),
             (exemplar,47,WORK,100)]
    for name in ("direct","selfhost"):
        path=getattr(a,name);f=bind(path)
        for idx,(value,want) in enumerate(zip(values,expected)):
            status,reply=call(f,request(value),16+idx%8)
            assert decode(status,reply,value)==want,(name,idx)
        for data,out,work,code in invalid:
            status,reply=call(f,data,out=out,work=work)
            assert status==code and reply==A5*out,(name,status,code)
        status,reply=call(f,bytes((1<<20)+1))
        # The direct borrowed ABI may return zero before entering HIA. A
        # positive declared length and exact text are mandatory, not status alone.
        assert status in (0,1) and reply==A5*OUT
        report["backends"][name]={"matched":len(values),"abi_refusals":len(invalid)+1,
              "oversize_raw_status":status,"alignment_residues":8,
              "input_output_scratch_guarded":True,"artifact_sha256":sha(path)}
    report["filesystem_authority"]=False
    report["production_activation"]=False
    a.output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps(report,sort_keys=True))

if __name__=="__main__":main()


# Exact discovery bridge; the original CLI above remains byte-for-byte intact.
if __name__ != "__main__":
    import copy as _copy
    import unittest as _unittest

    class BenchProfileEpochBasenameDifferential(_unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            from hia.tests import bench_epoch_basename_unittest_v1 as bridge
            cls.bridge = bridge
            cls.values = corpus()
            cls.receipt = bridge.execute_original_cli(Path(__file__), cls.values)

        def test_original_cli_runs_both_real_native_backends(self):
            self.assertEqual(self.receipt["status"], "PASS_REAL_ORIGINAL_CLI_BOTH_NATIVE_BACKENDS")
            self.bridge.validate_report(self.receipt["differential"], self.values,
                                        self.receipt["artifacts"])
            self.assertEqual(set(self.receipt["builds"]), {"direct", "selfhost"})

        def test_exact_original_cli_prefix_and_discovery_suffix_are_bound(self):
            raw = Path(__file__).read_bytes()
            self.bridge.checked_cli(raw)
            for invalid in (b"\n" + raw, raw + b"\n", raw.replace(b"def corpus():", b"def changed_corpus():", 1)):
                with self.subTest(bytes=len(invalid)), self.assertRaises(ValueError):
                    self.bridge.checked_cli(invalid)

        def test_real_report_refuses_missing_duplicate_or_relabelled_observations(self):
            changes = (
                lambda value: value["backends"].pop("direct"),
                lambda value: value["backends"].__setitem__("foreign", value["backends"]["direct"]),
                lambda value: value["backends"]["direct"].__setitem__("matched", value["cases"] - 1),
                lambda value: value["backends"]["selfhost"].__setitem__("abi_refusals", 0),
                lambda value: value["backends"]["direct"].__setitem__("artifact_sha256", "0" * 64),
                lambda value: value.__setitem__("cases", True),
                lambda value: value.__setitem__("original_executable_sha256", "0" * 64),
                lambda value: value.__setitem__("original_input_sha256", "0" * 64),
                lambda value: value.__setitem__("production_activation", True),
            )
            for index, change in enumerate(changes):
                value = _copy.deepcopy(self.receipt["differential"])
                change(value)
                with self.subTest(mutation=index), self.assertRaises(ValueError):
                    self.bridge.validate_report(value, self.values, self.receipt["artifacts"])
