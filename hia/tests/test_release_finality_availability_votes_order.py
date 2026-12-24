"""Ordered native availability votes versus unchanged original Rust verifier."""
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

SOURCE = ROOT / "hia/src/consensus/release_finality_availability_votes_order.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_availability_votes_order_reference.rs"
SCRATCH = 17088
OUTPUT = 456


def corpus(generated):
    from hia.tests.test_release_finality_availability_first_vote import corpus as first_corpus
    b,m,c=(p.read_bytes() for p in (FIXTURE,COMMITTEE,CONTEXT))
    original=json.loads(b)
    avail=original["availability"]
    votes=avail["votes"]
    small,wide=first_corpus()
    early_reframes={
        "first valid before malformed second and third":25,
        "first valid before second invalid signature":22,
        "real member and same original body with its actual signature":25,
        "first valid ignores a later early signer":21,
    }
    small=[(label,raw,early_reframes.get(label,phase),public) for label,raw,phase,public in small]

    def add(label,entries,status,commit=original["commit"],public=None):
        raw=canonical({**original,"availability":{**avail,"votes":entries},"commit":commit})
        small.append((label,frame(raw,m,c),status,status if public is None else public))

    add("exact retained quorum (three actual signatures)",votes[:3],0)
    add("ordered quorum can skip first roster member",votes[1:],0)
    add("actual quorum three then bad fourth is not success",votes[:3]+[None],25)
    add("actual quorum three then invalid fourth signature",votes[:3]+[{**votes[3],"signature":None}],22)
    add("equal second signer before malformed signature",[votes[0],{**votes[0],"signature":None},*votes[2:]],21)
    add("real decreasing second signer before malformed signature",
        [votes[1],{**votes[0],"signature":None},*votes[2:]],21)
    add("bad second signature before decreasing third",
        [votes[0],{**votes[2],"signature":None},votes[1],votes[3]],22)
    add("nested bad second body before duplicated signer",
        [votes[0],{**votes[0],"body":None,"signature":None},*votes[2:]],25)
    add("four ordered signatures before bad commit",votes,0,commit=None,public=25)
    for index in (1,2,3):
        for label,modify,code in (
            ("shape",lambda v: {"signature":v["signature"]},25),
            ("body digest",lambda v: {**v,"body":{**v["body"],"value":"bad"}},26),
            ("body view",lambda v: {**v,"body":{**v["body"],"view":2}},20),
            ("nonmember",lambda v: {**v,"signer":"bc"*32,"signature":None},21),
            ("signer/signature mismatch",lambda v: {**v,"signature":votes[0]["signature"]},22),
        ):
            changed=[*votes]
            changed[index]=modify(votes[index])
            add(f"vote {index+1} {label}",changed,code)

    gb,gm,gc=generated
    g=json.loads(gb)
    gv=g["availability"]["votes"]
    assert len(gv)==32
    small.append(("original-generated 32 valid votes",frame(gb,gm,gc),0,0))
    for label,vs,code in (
        ("original-generated exact quorum 22",gv[:22],0),
        ("original-generated below quorum 21",gv[:21],21),
        ("original-generated over roster 33",gv+[gv[-1]],21),
        ("original-generated bad 32nd signature after quorum",
         gv[:-1]+[{**gv[-1],"signature":None}],22),
        ("original-generated duplicate 32nd signer after quorum",
         gv[:-1]+[{**gv[-2],"signature":None}],21),
    ):
        raw=canonical({**g,"availability":{**g["availability"],"votes":vs}})
        small.append((label,frame(raw,gm,gc),code,code))
    return small,wide


class ReleaseFinalityAvailabilityVotesOrderTests(unittest.TestCase):
    def test_strict_full_availability_serial_order(self):
        inputs=SOURCE,REFERENCE,ORIGINAL,WORKSPACE,LOCK,FIXTURE,COMMITTEE,CONTEXT
        frozen=tuple(map(sha,inputs))
        with tempfile.TemporaryDirectory(prefix="trnm-finality-availability-votes-order-") as folder:
            oracle,env,combined,deps=build_original(Path(folder),reference=REFERENCE)
            generated=run([str(oracle),"--generated"],env=env,timeout=60)
            self.assertFalse(generated.stderr)
            small,wide=corpus(tuple(bytes.fromhex(s) for s in generated.stdout.splitlines()))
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
                                  "strict_all_availability_signatures":True,
                                  "original_source":frozen[2],"oracle_adapter":frozen[1],
                                  "combined_source":combined,"dependencies":deps},
                                 sort_keys=True),flush=True)
        self.assertEqual(frozen,tuple(map(sha,inputs)))


if __name__=="__main__":
    unittest.main()
