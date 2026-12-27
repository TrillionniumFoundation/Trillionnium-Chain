"""Standalone Binary64 byte-interface differential with exact frozen tests.

The only emitted native source is the numerical component. This is not the
Chain-wide admission path, original Selfhost test backend or production gate.
"""
import argparse
import ctypes
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import unittest
from collections import Counter
from types import SimpleNamespace

PIN='f33d8da316de8fdf27b504371f1a5310997ff548'
MATH_BLOB='41c31d06178483a4181f07b95426b88b6dc3b43d'
MANIFEST_BLOB='c90fc158da92ac97bf57b749a66a949882e62005'
TEST_BLOB='6c53d5700fcead1cd0a4fa10e8b8873f7cb2aa4a'
SCALAR_SCRIPT_SHA='5fae5f2745870d9221ce13283a65688fd69da45f999fcc416d67106ec85418c6'

def sha(data):return hashlib.sha256(data).hexdigest()
def git_blob(p):return subprocess.check_output(['git','hash-object',str(p)],text=True).strip()
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

class MathOnlyAdapter:
    """Use the emitted standalone public byte wrapper, never Node or Worker."""
    def __init__(self,library):
        self.lib=ctypes.CDLL(str(library))
        self.f=self.lib.f0
        self.f.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3
        self.f.restype=ctypes.c_uint64
        self.count=0
    def call(self,raw,out,scratch):
        buffers=[ctypes.create_string_buffer(x,max(1,len(x))) for x in (raw,out,scratch)]
        lengths=list(map(len,(raw,out,scratch)))
        value=self.f(buffers[0],lengths[0],buffers[1],lengths[1],buffers[2],lengths[2])
        self.count+=1
        copied=[x.raw[:n] for x,n in zip(buffers,lengths)]
        return SimpleNamespace(value=value&0xffffffff,abi_status=value>>32,arguments=copied,
                               require_returned=lambda: None if value>>32==0 else self.fail_abi(value>>32))
    @staticmethod
    def fail_abi(code):raise AssertionError("Unexpected wrapper ABI status "+str(code))
    def call_many(self,cases):
        results=[]
        for name,args in cases:
            if name!='f0' or len(args)!=3:raise ValueError("Only exact math f0 source is admitted")
            results.append(self.call(*args))
        return results

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--chain-root',type=Path,required=True)
    cli.add_argument('--upstream-root',type=Path,required=True)
    cli.add_argument('--output-dir',type=Path,required=True)
    a=cli.parse_args()
    root,upstream,d=a.chain_root.resolve(),a.upstream_root.resolve(),a.output_dir.resolve()
    source=root/'hia/src/math/binary64.hepta';manifest=root/'hia/components.json';test=root/'hia/tests/test_binary64.py'
    scalar=root/'hia/qualification/binary64-standalone-twelve-scalar-v1-20261227/replay.py'
    assert git_blob(source)==MATH_BLOB and git_blob(manifest)==MANIFEST_BLOB and git_blob(test)==TEST_BLOB
    assert 'src/math/binary64.hepta' not in json.loads(manifest.read_text())['includes']
    assert sha(scalar.read_bytes())==SCALAR_SCRIPT_SHA
    assert subprocess.check_output(['git','-C',str(upstream),'rev-parse','HEAD'],text=True).strip()==PIN
    assert not subprocess.check_output(['git','-C',str(upstream),'status','--porcelain=v1','--untracked-files=no'])
    library=d/'standalone-f0.so';result_path=d/'observation.json'
    if not d.is_dir() or library.exists() or result_path.exists():raise ValueError("Use a fresh existing output directory")
    sys.path.insert(0,str(root));sys.path.insert(0,str(upstream))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    receipt=build_program_machine(assemble_program(source.read_bytes()),library,kind='shared',linker='ld',foreign_buffer_exports=(('f0',1<<20),))
    exports=sorted(receipt['exports']);assert 'f0' in exports
    adapter=MathOnlyAdapter(library)
    frozen=load('frozen_original_math_tests',test)
    fresh=load('frozen_scalar_reference',scalar)
    class StandaloneMathTests(frozen.Binary64NativeTests):
        @classmethod
        def setUpClass(cls):
            cls.invocations=0;cls.native=adapter
        @classmethod
        def tearDownClass(cls): pass
    results=unittest.TextTestRunner(stream=io.StringIO(),verbosity=0).run(unittest.defaultTestLoader.loadTestsFromTestCase(StandaloneMathTests))
    historical_rows=adapter.count
    counts=Counter();failures=Counter();expected=hashlib.sha256();observed=hashlib.sha256()
    out=b'\xa7'*19;scratch=b'unchanged'
    op_codes={'from_u64':0,'add':1,'mul':2,'div':3}
    for op,x,y,want in fresh.rows():
        raw=frozen.frame(op_codes[op],x,0 if y is None else y)
        r=adapter.call(raw,out,scratch)
        good=(r.value==0 and r.abi_status==0 and r.arguments[0]==raw and r.arguments[1][:8]==struct.pack('<Q',want) and r.arguments[1][8:]==out[8:] and r.arguments[2]==scratch)
        counts[op]+=1
        expected.update(fresh.enc([op,x,y,want]))
        observed.update(fresh.enc([op,x,y,struct.unpack('<Q',r.arguments[1][:8])[0]]))
        if not good: failures[op]+=1
    assert git_blob(source)==MATH_BLOB and git_blob(manifest)==MANIFEST_BLOB and git_blob(test)==TEST_BLOB and sha(scalar.read_bytes())==SCALAR_SCRIPT_SHA
    passed=results.wasSuccessful() and not failures and expected.digest()==observed.digest()
    report={'schema':'trnm.binary64.standalone-byte-f0-rational.v1','chain_context_commit':subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip(),'source_blob':MATH_BLOB,'source_sha256':sha(source.read_bytes()),'manifest_blob':MANIFEST_BLOB,'original_test_blob':TEST_BLOB,'scalar_replay_sha256':SCALAR_SCRIPT_SHA,'upstream_revision':PIN,'artifact_sha256':sha(library.read_bytes()),'exports':exports,'backend':'upstream standalone x86_64 Direct byte wrapper','original_test_methods':results.testsRun,'original_test_failures':len(results.failures),'original_test_errors':len(results.errors),'original_test_rows':historical_rows,'additional_exact_corpus':{'counts':dict(counts),'mismatches':dict(failures),'expected_sha256':expected.hexdigest(),'actual_sha256':observed.hexdigest()},'total_native_calls':adapter.count,'status':'PASS' if passed else 'FAIL','limitations':{'chain_manifest_admission':False,'selfhost':False,'physical_arm64':False,'original_rust_oracle':False,'full_signed_ieee754':False,'whole_chain_native':False,'production_activation':False}}
    result_path.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:report[k] for k in ('original_test_methods','original_test_failures','original_test_errors','original_test_rows','additional_exact_corpus','total_native_calls','status')}))
    return int(not passed)
if __name__=='__main__':raise SystemExit(main())
