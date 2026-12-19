"""Original finality load error order, including normalized Size and last wins."""
import hashlib
import json
from pathlib import Path
import random
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_vote_transcript import (
    ROOT, ORIGINAL, LOCK, WORKSPACE, FIXTURE, build_original, run, sha,
)

SOURCE = ROOT / "hia/src/consensus/release_finality_load_exact.hepta"
SEGMENTS = ROOT / "hia/src/consensus/release_finality_load_segments.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_load_exact_reference.rs"
LIMIT = 2097152


def corpus():
    values = [b"", b"null", b"true", b"false", b"0", b"-0", b"-0.0", b"1.0",
              b"1e19", b"1e+19", b"18446744073709551615", b"18446744073709551616",
              b"-9223372036854775809", b"1e999", b"0e999", b"0e-999", b"\"\"",
              b"[]", b"{}", b"{\"a\":0,\"a\":1}", b"{\"z\":0,\"a\":1}",
              b"{\"a\":0,\"\\u0061\":1}", b"[0,]", b"{\"a\":1,}",
              '"é"'.encode(), b'"\\u00e9"', b'"\\ud800"', b'"\\udc00"',
              b'{"a":"\\ud800","a":0}', b'{"a":1e999,"a":0}',
              b'{"a":"\\u00e9","a":0}', b'{"a":["\\u00e9"],"a":0}',
              b'{"a":{"x":"\\u00e9","x":0}}', b'{"\\u0061":0,"a":1}',
              FIXTURE.read_bytes()]
    for depth in (1, 2, 126, 127, 128):
        values.extend((b"["*depth+b"0"+b"]"*depth,
                       b'{"a":'*depth+b"0"+b"}"*depth))
    for number in (-1, 0, 1, 9, 10, (1 << 63)-1, 1 << 63, (1 << 64)-1):
        raw=str(number).encode()
        values.extend((raw, b" "+raw, raw+b"\n", b"["+raw+b"]"))
    for scalar in range(128):
        text=json.dumps(chr(scalar),ensure_ascii=True,separators=(",",":")).encode()
        values.extend((text, b'{"a":'+text+b',"a":0}',
                       b'{"a":0,"a":'+text+b'}'))
    for text in (b'"\\/"',b'"\\u0022"',b'"\\u005c"',b'"\\u000a"',
                 b'"\\u000A"',b'"\\u007f"',b'"a\\u0000b"',b'"a\\tb"'):
        values.extend((text, b'['+text+b']',b'{'+text+b':0}'))
    rng=random.Random(0x524c4c44)
    for i in range(100):
        parts=[]
        for j in range(rng.randrange(1,20)):
            key=rng.choice((b'"a"',b'"b"',b'"c"',b'"\\u0061"'))
            value=rng.choice((b'0',b'-0',b'1.0',b'"\\u00e9"',b'false',b'[]',b'{"x":0,"x":-0}'))
            parts.append(key+b':'+value)
        values.append(b'{'+b','.join(parts)+b'}')
    return list(dict.fromkeys(values))


def large_cases():
    # Canonical expansion is checked after last-key-wins and retained ASCII,
    # not after the first noncanonical token or the first large subtree.
    array=b'['+b','.join([b'-0']*699000)+b']'
    assert len(array)<LIMIT-100
    values=[array,b'{"a":'+array+b',"a":0}',
            b'{"a":"\\u00e9","a":'+array+b'}',
            b'{"a":"\\u00e9","\\u0061":'+array+b'}',
            b'{"a":'+array+b',"\\u0061":0}',
            b'{"a":{"q":"\\u00e9"},"a":0,"z":'+array+b'}',
            b'{"a":{"q":"\\u00e9","q":0},"z":'+array+b'}',
            b'{"a":'+array+b',"z":"\\u00e9"}',
            b'{"a":'+array+b',"\\u00e9":0}',
            b'{"a":"\xc3\xa9","a":'+array+b'}',
            b'"'+b'x'*(LIMIT-2)+b'"',b' '*LIMIT,b'x'*(LIMIT+1)]
    return values


def original_results(executable,env,cases):
    result=run([str(executable)],env=env,timeout=60,
               stdin=''.join(value.hex()+'\n' for value in cases))
    if result.stderr:
        raise AssertionError(result.stderr)
    rows=[]
    for line in result.stdout.splitlines():
        fields=list(map(int,line.split()))
        code=fields[0]
        if len(fields)!=1+int(code==0):
            raise AssertionError(fields)
        rows.append((code,struct.pack('<Q',fields[1]) if code==0 else b''))
    if len(rows)!=len(cases):
        raise AssertionError('Incomplete original result set')
    return rows


class ReleaseFinalityLoadExactTests(unittest.TestCase):
    def test_original_size_canonical_last_wins_and_full_limit(self):
        pins=(SOURCE,REFERENCE,ORIGINAL,LOCK,WORKSPACE,FIXTURE,SEGMENTS)
        frozen=tuple(map(sha,pins))
        with tempfile.TemporaryDirectory(prefix='trnm-finality-load-') as folder:
            oracle,env,combined,dependencies=build_original(Path(folder),reference=REFERENCE)
            small=corpus()
            wide=large_cases()
            expected=original_results(oracle,env,small+wide)
            output=b'P'*25
            scratch=b'W'*16397
            for backend in ('selfhost','direct'):
                with NativeModule(SOURCE,byte_exports=('f0',),backend=backend) as native:
                    tested=small
                    for i,(raw,(code,value)) in enumerate(zip(tested,expected)):
                        observed=native.call('f0',[raw,output,scratch],timeout=60).require_returned()
                        with self.subTest(backend=backend,index=i,raw_sha=hashlib.sha256(raw).hexdigest()):
                            self.assertEqual(observed.value,code)
                            self.assertEqual(observed.arguments[:2],[raw,value+output[len(value):]])
                            self.assertEqual(observed.arguments[2][16384:],scratch[16384:])
                    for args,code in (([b'null',output[:7],scratch],2),
                                      ([b'null',output,scratch[:16383]],3)):
                        observed=native.call('f0',args).require_returned()
                        self.assertEqual((observed.value,observed.arguments),(code,args))
                    print(json.dumps({'backend':backend,'artifact_sha256':native.artifact_sha256,
                        'raw_document_comparisons':len(tested),'abi_controls':2,
                        'original_source':frozen[2],'adapter':frozen[1],
                        'combined_source':combined,'dependencies':dependencies,
                        'full_2mib_profile_tested':False,
                        'public_verifier_semantics_claimed':False},sort_keys=True),flush=True)
            for backend in ('selfhost','direct'):
                with NativeModule(SEGMENTS,byte_exports=('f0',),backend=backend) as native:
                    tests=[b'null',b'',b'{"a":0,"a":-0}',*wide]
                    outcomes=original_results(oracle,env,tests)
                    for i,(raw,(code,value)) in enumerate(zip(tests,outcomes,strict=True)):
                        parts=[raw[:1048576],raw[1048576:2097152],raw[2097152:]]
                        observed=native.call('f0',parts,timeout=60).require_returned()
                        with self.subTest(segments=backend,index=i):
                            self.assertEqual(observed.value,code)
                            self.assertEqual(observed.arguments,parts)
                    # Empty segments, UTF-8 sequences and escapes can be cut at any byte.
                    split_raws=[b'{"a":[0,1.0],"b":"x"}',
                                b'{"a":"x\\u0000y","b":[1.0,-0.0]}',
                                '"é"'.encode(),b'"\\ud83d\\ude00"']
                    split_outcomes=original_results(oracle,env,split_raws)
                    splits=0
                    for raw,(code,value) in zip(split_raws,split_outcomes,strict=True):
                        for split in range(len(raw)+1):
                            parts=[raw[:split],b'',raw[split:]]
                            observed=native.call('f0',parts).require_returned()
                            self.assertEqual((observed.value,observed.arguments),(code,parts))
                            splits+=1
                    print(json.dumps({'backend':backend,'segments_artifact':native.artifact_sha256,
                        'full_size_original_comparisons':len(tests),'split_controls':splits,
                        'each_public_loan_limit':1048576,'native_original_document_limit':2097152,
                        'host_typed_frame_or_acceptance':False},sort_keys=True),flush=True)
        self.assertEqual(frozen,tuple(map(sha,pins)))


if __name__=='__main__':
    unittest.main()
