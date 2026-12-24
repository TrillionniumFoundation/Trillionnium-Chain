"""Actual b/m/c load precedence, with original public API observations."""
import itertools
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bundle import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_vote_transcript import (
    ROOT, ORIGINAL, LOCK, WORKSPACE, FIXTURE, build_original, run, sha,
)

SOURCE=ROOT/'hia/src/consensus/release_finality_load_order.hepta'
REFERENCE=ROOT/'hia/tests/rust_release_finality_load_order_reference.rs'
LIMIT=2097152
PROFILE=3*(LIMIT+1)+32


def frame(bundle,committee,context):
    return b'RLFL0001'+struct.pack('<3Q',len(bundle),len(committee),len(context))+bundle+committee+context


def corpus():
    original=[p.read_bytes() for p in (FIXTURE,COMMITTEE,CONTEXT)]
    choices=[(raw,b'{',b'null ',b'[]',b'1.0',b'') for raw in original]
    small=[frame(*documents) for documents in itertools.product(*choices)]
    invalid_committee=json.loads(original[1])
    invalid_committee['schema']='wrong'
    wrong=json.dumps(invalid_committee,sort_keys=True,separators=(',',':')).encode()
    small.extend((frame(original[0],wrong,b'{'),frame(b'[]',wrong,b'{'),
                  frame(b'"a',b'"',original[2]),frame(b'{"x":0',b'}',original[2])))
    correct=frame(*original)
    for movement in (-1,1):
        lengths=list(struct.unpack_from('<3Q',correct,8))
        lengths[0]+=movement;lengths[1]-=movement
        small.append(correct[:8]+struct.pack('<3Q',*lengths)+correct[32:])
    maximum=b'"'+b'x'*(LIMIT-2)+b'"'
    oversize=b'x'*(LIMIT+1)
    expands=b'['+b','.join([b'-0']*699000)+b']'
    b,m,c=original
    wide=[frame(maximum,m,c),frame(maximum,maximum,maximum),
          frame(maximum,oversize,b'{'),frame(b'{',oversize,oversize),
          frame(oversize,b'{',b'{'),frame(b,m,oversize),frame(b,b'{',oversize),
          frame(b,expands,b'{'),frame(b,'"é"'.encode(),oversize),
          frame(b'[]',wrong,oversize),frame(expands,b'{',b'{'),
          frame('"é"'.encode(),expands,b''),frame(maximum,maximum,b'{')]
    return small,wide


def original_results(executable,env,cases):
    result=run([str(executable)],env=env,timeout=60,stdin=''.join(x.hex()+'\n' for x in cases))
    if result.stderr:
        raise AssertionError(result.stderr)
    rows=[tuple(map(int,line.split())) for line in result.stdout.splitlines()]
    if len(rows)!=len(cases) or any(len(row)!=2 for row in rows):
        raise AssertionError('Incomplete original observations')
    return rows


class ReleaseFinalityLoadOrderTests(unittest.TestCase):
    def test_original_public_multiple_error_precedence(self):
        inputs=(SOURCE,REFERENCE,ORIGINAL,LOCK,WORKSPACE,FIXTURE,COMMITTEE,CONTEXT)
        frozen=tuple(map(sha,inputs))
        small,wide=corpus()
        with tempfile.TemporaryDirectory(prefix='trnm-finality-load-order-') as folder:
            oracle,env,combined,dependencies=build_original(Path(folder),reference=REFERENCE)
            expected=original_results(oracle,env,small+wide)
            self.assertTrue(any(stage==0 and public!=0 for stage,public in expected))
            self.assertTrue(any(stage==23 for stage,_ in expected))
            self.assertTrue(any(stage==24 for stage,_ in expected))
            output=b'V'*41;scratch=b'J'*16397
            for backend in ('selfhost','direct'):
                cases=small+wide if backend=='selfhost' else small
                options={'max_input_extent':PROFILE} if backend=='selfhost' else {}
                with NativeModule(SOURCE,byte_exports=('f0',),backend=backend,**options) as native:
                    # Independent calls in bounded groups keep startup overhead small.
                    observations=[]
                    for start in range(0,len(small),16):
                        batch=small[start:start+16]
                        observations.extend(native.call_many([('f0',[raw,output,scratch]) for raw in batch],timeout=60))
                    if backend=='selfhost':
                        observations.extend(native.call('f0',[raw,output,scratch],timeout=60) for raw in wide)
                    for i,(raw,(stage,public),call) in enumerate(zip(cases,expected,observations)):
                        result=call.require_returned()
                        with self.subTest(backend=backend,index=i):
                            self.assertEqual(result.value,stage)
                            if stage:
                                self.assertEqual(result.value,public)
                            value=raw[8:32] if stage==0 else b''
                            self.assertEqual(result.arguments[:2],[raw,value+output[len(value):]])
                            self.assertEqual(result.arguments[2][16384:],scratch[16384:])
                    valid=small[0]
                    invalid=[b'',valid[:31],b'X'+valid[1:],valid[:-1],valid+b'x',
                             valid[:8]+struct.pack('<Q',(1<<64)-1)+valid[16:]]
                    for raw in invalid:
                        got=native.call('f0',[raw,output,scratch]).require_returned()
                        self.assertEqual((got.value,got.arguments),(1,[raw,output,scratch]))
                    for args,code in (([valid,output[:23],scratch],2),([valid,output,scratch[:16383]],3)):
                        got=native.call('f0',args).require_returned()
                        self.assertEqual((got.value,got.arguments),(code,args))
                    print(json.dumps({'backend':backend,'artifact_sha256':native.artifact_sha256,
                        'three_document_original_comparisons':len(cases),'frame_and_capacity_controls':8,
                        'actual_full_size_envelopes':len(wide) if backend=='selfhost' else 0,
                        'unchanged_public_verifier_observed':True,'load_success_is_not_certificate_acceptance':True,
                        'original_source':frozen[2],'adapter':frozen[1],'combined_source':combined,
                        'dependencies':dependencies},sort_keys=True),flush=True)
        self.assertEqual(frozen,tuple(map(sha,inputs)))


if __name__=='__main__':
    unittest.main()
