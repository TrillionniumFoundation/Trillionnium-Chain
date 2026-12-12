"""First real availability signature versus unchanged original Rust verifier."""
import copy
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bundle import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_committee_header_order import canonical
from hia.tests.test_release_finality_load_order import LIMIT, PROFILE, frame
from hia.tests.test_release_finality_vote_transcript import (
    FIXTURE, LOCK, ORIGINAL, ROOT, WORKSPACE, build_original, run, sha,
)

SOURCE = ROOT / "hia/src/consensus/release_finality_availability_first_vote.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_availability_first_vote_reference.rs"
SCRATCH = 17088
OUTPUT = 456


def corpus():
    b,m,c=(p.read_bytes() for p in (FIXTURE,COMMITTEE,CONTEXT))
    original=json.loads(b)
    avail=original["availability"]
    first=avail["votes"][0]
    others=avail["votes"][1:]
    first_body=first["body"]
    original_signature=first["signature"]
    outside="bc"*32
    rows=[]

    def bundle(*votes, **fields):
        return canonical({**original,
                          "availability":{**avail,"votes":[*votes]},
                          **fields})

    def replace(**fields):
        return {**first, **fields}

    def body(**fields):
        return {**first_body, **fields}

    def add(label,bundle_bytes,status,public=None,context=c):
        rows.append((label,frame(bundle_bytes,m,context),status,public))

    add("original four genuinely signed votes",b,0,0)
    add("first valid before malformed second and third",bundle(first,None,{},None),0,25)
    add("first valid before malformed commit",bundle(first,*others,commit=None),0,25)
    next_bad=copy.deepcopy(others[0]);next_bad["signature"]=None
    add("first valid before second invalid signature",bundle(first,next_bad,*others[1:]),0,22)
    add("first invalid signature before later invalid shape",
        bundle(replace(signature=None),None,{},None),22,22)
    add("first nonmember before signature",bundle(replace(signer=outside,signature=None),None,{},None),21,21)
    add("earlier context load precedes first invalid vote",bundle(None,*others),24,24,context=b"null ")
    add("earlier bundle shape precedes vote",b"{}",25,25)
    add("availability count precedes first invalid vote",bundle(None),21,21)
    add("availability body digest precedes first malformed vote",
        canonical({**original,"availability":{"body":{**first_body,"context":"bad"},"votes":[None]*4}}),
        26,26)
    for i,value in enumerate((None,[],0,"x",{})):
        add(f"first vote shape {i}",bundle(value,*others),25,25)
        add(f"nested body shape {i}",bundle(replace(body=value,signature=None),*others),25,25)
    for key in first:
        missing={k:v for k,v in first.items() if k!=key}
        add(f"missing vote {key}",bundle(missing,*others),25,25)
        add(f"unknown vote {key}",bundle({**missing,key+"_":first[key]},*others),25,25)
    for i,value in enumerate((None,False,-1,1.0,2**63)):
        add(f"nested view integer before bad phase {i}",
            bundle(replace(body=body(view=value,phase="wrong"),signer=None,signature=None),*others),16,16)
    for i,value in enumerate((None,0,"wrong","commit","Availability")):
        add(f"nested phase before context digest {i}",
            bundle(replace(body=body(phase=value,context="bad"),signer=None),*others),20,20)
    for path in ("context","value"):
        for i,value in enumerate((None,[],0,"bad","A"*64,"c"*63)):
            add(f"nested {path} digest before nonmember {i}",
                bundle(replace(body=body(**{path:value}),signer=outside),*others),26,26)
    add("nested context contradiction before bad statement digest",
        bundle(replace(body=body(context="f0"*32,value=None),signature=None),*others),20,20)
    add("nested value contradiction before nonzero view",
        bundle(replace(body=body(value="f0"*32,view=1),signature=None),*others),20,20)
    add("nested nonzero view before signature",
        bundle(replace(body=body(view=1),signature=None),*others),20,20)
    for i,value in enumerate((None,[],False,0,"",outside,"A"*64,"a"*63,"a"*65)):
        add(f"not an original roster signer {i}",bundle(replace(signer=value,signature=None),*others),21,21)
    for i,value in enumerate((None,[],{},False,0,"","a"*127,"a"*129,"A"*128,"x"*128,
                               "0"*128,"f"*128)):
        add(f"strict signature format or point rejection {i}",
            bundle(replace(signature=value),None,{},None),22,22)
    for index in (0,1,31,32,63,64,65,95,96,127):
        nibble="0" if original_signature[index]!="0" else "1"
        modified=original_signature[:index]+nibble+original_signature[index+1:]
        add(f"original signed case with signature nibble changed {index}",
            bundle(replace(signature=modified),None,{},None),22,22)
    add("real different roster key cannot authorize original signature",
        bundle(replace(signer=others[0]["signer"]),None,{},None),22,22)
    add("real member and same original body with its actual signature",
        bundle(others[0],None,{},None),0,25)
    add("first valid ignores a later early signer",
        bundle(others[-1],first,None,None),0,21)

    maximum=b'"'+b'x'*(LIMIT-2)+b'"'
    wide=[
       ("large canonical wrong bundle shape",frame(maximum,m,c),25,25),
       ("large late malformed commit after real first signature",
        frame(bundle(first,*others,commit="x"*(LIMIT-20000)),m,c),0,25),
    ]
    return rows,wide


class ReleaseFinalityAvailabilityFirstVoteTests(unittest.TestCase):
    def test_strict_first_signature_without_later_vote_semantics(self):
        inputs=SOURCE,REFERENCE,ORIGINAL,WORKSPACE,LOCK,FIXTURE,COMMITTEE,CONTEXT
        frozen=tuple(map(sha,inputs))
        small,wide=corpus()
        with tempfile.TemporaryDirectory(prefix="trnm-finality-first-availability-vote-") as folder:
            oracle,env,combined,deps=build_original(Path(folder),reference=REFERENCE)
            response=run([str(oracle)],env=env,timeout=60,
                         stdin="".join(raw.hex()+"\n" for _,raw,_,_ in small+wide))
            self.assertFalse(response.stderr)
        expected=[]
        for line in response.stdout.splitlines():
            stage,public,data=line.split()
            expected.append((int(stage),int(public),bytes.fromhex(data) if data!="-" else b""))
        self.assertEqual(len(expected),len(small)+len(wide))
        self.assertEqual({stage for stage,_,_ in expected},{0,16,20,21,22,24,25,26})
        for (label,_,code,full),(stage,public,_) in zip(small+wide,expected,strict=True):
            self.assertEqual((stage,public),(code,full),label)

        output,scratch=b"O"*(OUTPUT+11),b"W"*(SCRATCH+19)
        for backend in ("direct","selfhost"):
            options={"max_input_extent":PROFILE} if backend=="selfhost" else {}
            with NativeModule(SOURCE,byte_exports=("f0",),backend=backend,**options) as native:
                calls=[]
                for start in range(0,len(small),8):
                    calls+=native.call_many([("f0",[raw,output,scratch])
                                             for _,raw,_,_ in small[start:start+8]],timeout=60)
                cases=small
                if backend=="selfhost":
                    calls += [native.call("f0",[raw,output,scratch],timeout=60)
                              for _,raw,_,_ in wide]
                    cases=small+wide
                self.assertEqual(len(calls),len(cases))
                for (label,raw,_,_),call,(stage,public,data) in zip(cases,calls,expected):
                    with self.subTest(backend=backend,label=label):
                        got=call.require_returned()
                        self.assertEqual(got.value,stage)
                        if stage:
                            self.assertEqual(got.value,public)
                        else:
                            self.assertEqual(len(data),OUTPUT)
                        self.assertEqual(got.arguments[:2],[raw,data+output[len(data):]])
                        self.assertEqual(got.arguments[2][SCRATCH:],scratch[SCRATCH:])
                valid=small[0][1]
                for args,code in [
                    ([valid,output[:OUTPUT-1],scratch],2),([valid,output,scratch[:SCRATCH-1]],3),
                    ([valid[:-1],output,scratch],1),([valid+b"x",output,scratch],1),
                    ([valid[:8]+struct.pack("<Q",(1<<64)-1)+valid[16:],output,scratch],1),
                ]:
                    got=native.call("f0",args).require_returned()
                    self.assertEqual((got.value,got.arguments),(code,args))
                print(json.dumps({"backend":backend,"functions":len(native.functions),
                                  "artifact_sha256":native.artifact_sha256,
                                  "original_public_comparisons":len(calls),"abi_controls":5,
                                  "strict_first_signature_only":True,
                                  "original_source":frozen[2],"oracle_adapter":frozen[1],
                                  "combined_source":combined,"dependencies":deps},
                                 sort_keys=True),flush=True)
        self.assertEqual(frozen,tuple(map(sha,inputs)))


if __name__=="__main__":
    unittest.main()
