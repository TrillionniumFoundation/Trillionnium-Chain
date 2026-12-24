"""Exact original load/Shape/Integer/Digest values and refusal precedence."""
import copy
import json
from pathlib import Path
import random
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bundle import COMMITTEE,CONTEXT
from hia.tests.test_release_finality_vote_transcript import (
    ROOT,ORIGINAL,LOCK,WORKSPACE,FIXTURE,build_original,run,sha,
)

SOURCE=ROOT/'hia/src/consensus/release_finality_value_exact.hepta'
REFERENCE=ROOT/'hia/tests/rust_release_finality_value_exact_reference.rs'
FIELDS=[['epoch','fault_bound','genesis','members','quorum','schema'],
        ['committee','epoch','genesis','height','parent','parent_model','profile'],
        ['availability','commit','context','statement'],
        ['availability','context','evaluation','model','next_committee','retention_height','state_root'],
        ['context','phase','value','view'],['body','votes'],['body','signature','signer']]
LIMIT=2097152


def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()


def frame(kind,raw,minimum=0):
    return b'RLFJ0001'+struct.pack('<2Q',kind,minimum)+raw


def corpus():
    result=[]
    b=json.loads(FIXTURE.read_bytes())
    real=[json.loads(COMMITTEE.read_bytes()),json.loads(CONTEXT.read_bytes()),b,
          b['statement'],b['commit']['body'],b['commit'],b['commit']['votes'][0]]
    for kind,fields in enumerate(FIELDS):
        blank={key:0 for key in fields}
        samples=[real[kind],blank]
        for key in fields:
            missing=dict(blank);del missing[key];samples.append(missing)
            renamed=dict(blank);renamed['unknown_'+key]=renamed.pop(key);samples.append(renamed)
        extra=dict(blank);extra['zz_extra']=None;samples.append(extra)
        for scalar in (None,True,False,0,-1,1.0,'text',[],{}):samples.append(scalar)
        result.extend(frame(kind,canonical(value)) for value in samples)
        raw=canonical(blank)
        result.extend((frame(kind,b' '+raw),frame(kind,raw+b'\n'),
                       frame(kind,raw.replace(fields[0].encode(),b'\\u0061',1)),
                       frame(kind,b'{}'),frame(kind,b'{')))
        # Wrong types in a correct shape remain a shape success, not a semantic verdict.
        mixed={key:([None,True,'x',{},1.0] if i%2 else {'nested':[0,1.0]}) for i,key in enumerate(fields)}
        result.append(frame(kind,canonical(mixed)))
    numbers=[b'0',b'1',b'2',b'9',b'10',b'99',b'100',b'-1',b'-0',b'-0.0',b'0.0',b'1.0',
             b'1e19',b'1e+19',b'0e999',b'1e999',b'"1"',b'true',b'null',b'[]',b'{}',
             b'{"a":0,"a":1}',b'01',b' 1',b'1 ',b'',b'9223372036854775807',
             b'9223372036854775808',b'18446744073709551615',b'18446744073709551616']
    for minimum in (0,1,2,(1<<63)-1,1<<63,(1<<64)-1):
        result.extend(frame(7,raw,minimum) for raw in numbers)
    rng=random.Random(0x524c4650)
    for _ in range(96):
        value=rng.randrange(1<<64);minimum=rng.randrange(1<<64)
        result.append(frame(7,str(value).encode(),minimum))
    digest='ab'*32
    values=[None,True,False,0,1.0,[],{},['ab'],digest,'0'*64,'f'*64,digest.upper(),
            digest[:-1],digest+'a','x'*64,'é'+'a'*63,'\x00'+'a'*63]
    for i in range(64):
        values.append(digest[:i]+'g'+digest[i+1:])
        values.append(digest[:i]+'A'+digest[i+1:])
    result.extend(frame(8,canonical(value)) for value in values)
    result.extend((frame(8,b'"\\u0061'+digest[1:].encode()+b'"'),
                   frame(8,canonical(digest)+b' '),frame(8,b'{"x":0,"x":1}')))
    return list(dict.fromkeys(result))


def original_results(executable,env,cases):
    done=run([str(executable)],env=env,timeout=60,stdin=''.join(x.hex()+'\n' for x in cases))
    if done.stderr:raise AssertionError(done.stderr)
    result=[]
    for line in done.stdout.splitlines():
        fields=line.split();code=int(fields[0])
        if len(fields)!=1+int(code==0):raise AssertionError(fields)
        result.append((code,bytes.fromhex(fields[1]) if code==0 else b''))
    if len(result)!=len(cases):raise AssertionError('Incomplete original results')
    return result


class ReleaseFinalityValueExactTests(unittest.TestCase):
    def test_original_shape_number_digest_and_values(self):
        inputs=(SOURCE,REFERENCE,ORIGINAL,LOCK,WORKSPACE,FIXTURE,COMMITTEE,CONTEXT)
        frozen=tuple(map(sha,inputs))
        cases=corpus()
        string=b'"'+b'x'*(LIMIT-2)+b'"'
        expands=b'['+b','.join([b'-0']*699000)+b']'
        wide=[frame(8,string),frame(7,string),frame(0,string),frame(8,b'x'*(LIMIT+1)),
              frame(7,expands),frame(0,expands)]
        with tempfile.TemporaryDirectory(prefix='trnm-finality-value-') as folder:
            oracle,env,combined,dependencies=build_original(Path(folder),reference=REFERENCE)
            expected=original_results(oracle,env,cases+wide)
            self.assertEqual({code for code,_ in expected},{0,16,23,24,25,26})
            output=b'Z'*137;scratch=b'Y'*16653
            for backend in ('selfhost','direct'):
                selected=cases+wide if backend=='selfhost' else cases
                options={'max_input_extent':LIMIT+25} if backend=='selfhost' else {}
                with NativeModule(SOURCE,byte_exports=('f0',),backend=backend,**options) as native:
                    calls=[]
                    for i in range(0,len(cases),16):
                        calls.extend(native.call_many([('f0',[raw,output,scratch]) for raw in cases[i:i+16]],timeout=60))
                    if backend=='selfhost':calls.extend(native.call('f0',[raw,output,scratch],timeout=60) for raw in wide)
                    for i,(raw,(code,value),observation) in enumerate(zip(selected,expected,calls)):
                        got=observation.require_returned()
                        with self.subTest(backend=backend,index=i):
                            self.assertEqual(got.value,code)
                            self.assertEqual(got.arguments[:2],[raw,value+output[len(value):]])
                            self.assertEqual(got.arguments[2][16640:],scratch[16640:])
                    good=frame(7,b'1')
                    controls=[(b'',1),(good[:23],1),(b'X'+good[1:],1),
                              (good[:8]+struct.pack('<Q',9)+good[16:],1),
                              (good[:8]+struct.pack('<Q',(1<<64)-1)+good[16:],1)]
                    for raw,code in controls:
                        got=native.call('f0',[raw,output,scratch]).require_returned()
                        self.assertEqual((got.value,got.arguments),(code,[raw,output,scratch]))
                    for args,code in (([good,output[:119],scratch],2),([good,output,scratch[:16639]],3)):
                        got=native.call('f0',args).require_returned()
                        self.assertEqual((got.value,got.arguments),(code,args))
                    print(json.dumps({'backend':backend,'artifact_sha256':native.artifact_sha256,
                        'original_comparisons':len(selected),'local_abi_controls':7,
                        'full_size_selfhost_cases':len(wide) if backend=='selfhost' else 0,
                        'original_source':frozen[2],'adapter':frozen[1],'combined_source':combined,
                        'dependencies':dependencies,'whole_public_error_equivalence':False},sort_keys=True),flush=True)
        self.assertEqual(frozen,tuple(map(sha,inputs)))


if __name__=='__main__':unittest.main()
