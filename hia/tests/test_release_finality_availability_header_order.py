"""Exact availability certificate header prefix, with votes left unverified."""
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

SOURCE = ROOT / "hia/src/consensus/release_finality_availability_header_order.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_availability_header_order_reference.rs"
SCRATCH = 17088
OUTPUT = 424


def corpus():
    b, m, c = (p.read_bytes() for p in (FIXTURE, COMMITTEE, CONTEXT))
    original = json.loads(b)
    avail = original["availability"]
    body = avail["body"]
    original_votes = avail["votes"]
    original_statement = original["statement"]
    rows = []

    def avail_body(**fields):
        return {**body, **fields}

    def ab(**fields):
        return canonical({**original,"availability":{**avail, **fields}})

    def bund(**fields):
        return canonical({**original, **fields})

    def add(label, bundle, expected, context=c, committee=m):
        rows.append((label,frame(bundle,committee,context),expected))

    add("complete original fixture",b,0)
    add("later invalid commit not reached",bund(commit=None),0)
    add("individual vote shape not read",ab(votes=[None]+original_votes[1:]),0)
    changed=json.loads(b)
    changed["availability"]["votes"][0]["signature"]=None
    add("individual vote signature not read",canonical(changed),0)
    changed["availability"]["votes"][1]=None
    add("first vote signature failure precedes next vote shape",canonical(changed),0)
    add("header accepts length at quorum",ab(votes=[None]*3),0)
    add("header accepts length at roster",ab(votes=[None]*4),0)
    add("earlier load before malformed certificate",bund(availability=None),24,context=b"null ")
    add("earlier context shape before malformed certificate",bund(availability=None),25,context=b"{}")
    add("earlier bundle shape",b"{}",25)
    add("earlier statement error before malformed certificate",
        bund(availability=None,statement={**original_statement,"context":"88"*32}),19)
    for i,a in enumerate((None,[],0,1.0,"x",{})):
        add(f"availability certificate shape {i}",bund(availability=a),25)
        add(f"availability body shape {i}",ab(body=a,votes=False),25)
    for field in avail:
        other={k:v for k,v in avail.items() if k!=field}
        add(f"missing certificate field {field}",bund(availability=other),25)
        add(f"renamed certificate field {field}",bund(availability={**other,field+"_":avail[field]}),25)
    for field in body:
        other={k:v for k,v in body.items() if k!=field}
        add(f"missing body field {field}",ab(body=other),25)
        add(f"renamed body field {field}",ab(body={**other,field+"_":body[field]}),25)
    for i,a in enumerate((None,False,-1,1.0,2**63,2**64-1)):
        add(f"view integer before phase/digest {i}",
            ab(body=avail_body(view=a,phase="wrong",context="bad"),votes=False),16)
    for i,a in enumerate((None,[],0,"","availabilit","availabilityx","commit","Availability")):
        add(f"phase before digest {i}",ab(body=avail_body(phase=a,context="bad",value="bad")),20)
    for field in ("context","value"):
        for i,a in enumerate((None,[],{},False,0,"","A"*64,"a"*63,"a"*65)):
            add(f"{field} digest before nonzero view {i}",
                ab(body=avail_body(view=1,**{field:a}),votes=False),26)
    add("context mismatch before value digest",ab(body=avail_body(context="33"*32,value="?")),20)
    add("value mismatch before votes",ab(body=avail_body(value="33"*32),votes=False),20)
    add("nonzero view after both digests",ab(body=avail_body(view=2),votes=False),20)
    add("max legal uint still invalid availability view",ab(body=avail_body(view=2**63-1)),20)
    for i,a in enumerate((None,{},False,0,"",[],[None],[None]*2,[None]*5,[None]*33)):
        add(f"votes array/count without element rules {i}",ab(votes=a),21)
    add("malformed commit cannot mask availability header",bund(commit={},availability=None),25)
    maximum=b'"'+b'x'*(LIMIT-2)+b'"'
    wide=[
        ("large canonical bundle fails Shape before availability",frame(maximum,m,c),25),
        ("large accepted bundle with malformed later commit",
         frame(bund(commit="x"*(LIMIT-20000)),m,c),0),
    ]
    return rows,wide


class ReleaseFinalityAvailabilityHeaderOrderTests(unittest.TestCase):
    def test_original_availability_header_short_circuit(self):
        inputs=SOURCE,REFERENCE,ORIGINAL,WORKSPACE,LOCK,FIXTURE,COMMITTEE,CONTEXT
        frozen=tuple(map(sha,inputs))
        small,wide=corpus()
        with tempfile.TemporaryDirectory(prefix="trnm-finality-availability-header-") as folder:
            oracle,env,combined,deps=build_original(Path(folder),reference=REFERENCE)
            response=run([str(oracle)],env=env,timeout=60,
                         stdin="".join(raw.hex()+"\n" for _,raw,_ in small+wide))
            self.assertFalse(response.stderr)
        expected=[]
        for line in response.stdout.splitlines():
            stage,public,data=line.split()
            expected.append((int(stage),int(public),bytes.fromhex(data) if data!="-" else b""))
        self.assertEqual(len(expected),len(small)+len(wide))
        self.assertEqual({stage for stage,_,_ in expected},{0,16,19,20,21,24,25,26})
        self.assertEqual([item[:2] for item in expected[:5]],[(0,0),(0,25),(0,25),(0,22),(0,22)])
        for (label,_,code),(stage,_,_) in zip(small+wide,expected,strict=True):
            self.assertEqual(stage,code,label)

        output,scratch=b"O"*(OUTPUT+11),b"W"*(SCRATCH+19)
        for backend in ("direct","selfhost"):
            options={"max_input_extent":PROFILE} if backend=="selfhost" else {}
            with NativeModule(SOURCE,byte_exports=("f0",),backend=backend,**options) as native:
                calls=[]
                for start in range(0,len(small),8):
                    calls+=native.call_many([("f0",[raw,output,scratch])
                                             for _,raw,_ in small[start:start+8]],timeout=60)
                cases=small
                if backend=="selfhost":
                    calls += [native.call("f0",[raw,output,scratch],timeout=60)
                              for _,raw,_ in wide]
                    cases=small+wide
                self.assertEqual(len(calls),len(cases))
                for (label,raw,_),call,(stage,public,data) in zip(cases,calls,expected):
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
                                  "individual_votes_not_validated":True,
                                  "original_source":frozen[2],"oracle_adapter":frozen[1],
                                  "combined_source":combined,"dependencies":deps},
                                 sort_keys=True),flush=True)
        self.assertEqual(frozen,tuple(map(sha,inputs)))


if __name__=="__main__":
    unittest.main()
