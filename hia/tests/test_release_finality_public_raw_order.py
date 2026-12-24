"""Native verifier of original raw two-phase certificate versus unchanged original Rust verifier."""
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

SOURCE = ROOT / "hia/src/consensus/release_finality_public_raw_order.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_public_raw_order_reference.rs"
SCRATCH = 17088
OUTPUT = 402


def corpus(generated, upper):
    from hia.tests.test_release_finality_availability_votes_order import corpus as availability_corpus
    b,m,c=(p.read_bytes() for p in (FIXTURE,COMMITTEE,CONTEXT))
    original=json.loads(b)
    av=original["availability"]
    commit=original["commit"]
    votes=commit["votes"]
    small,wide=availability_corpus(generated)
    small=[(label,raw,public) for label,raw,_,public in small]
    wide=[(label,raw,public) for label,raw,_,public in wide]

    def add(label,phase,status,availability=av):
        raw=canonical({**original,"availability":availability,"commit":phase})
        small.append((label,frame(raw,m,c),status))

    def body(**edits):
        return {**commit,"body":{**commit["body"],**edits}}

    def vote_list(*entries):
        return {**commit,"votes":[*entries]}

    add("valid exact commit quorum",vote_list(*votes[:3]),0)
    add("distinct availability/commit signer counts",commit,0,
        {**av,"votes":av["votes"][1:]})
    add("commit votes replace availability votes",commit,20,
        {**av,"votes":votes})
    add("wrong phase before bad hash",body(phase="availability",context="bad"),20)
    add("context digest before statement digest",body(context="bad",value=None),26)
    add("context binding before invalid statement digest",body(context="77"*32,value=None),20)
    add("commit body statement digest before vote shape",body(value=None),26)
    for v in (None,False,0,-1,1.0,2**63):
        add(f"commit view integer rejection ({v!r}) before phase/digest",body(view=v,phase=None,context=None),16)
    for index,v in enumerate((None,[],True,0,{},[None],[None]*5)):
        add(f"commit votes structural/quorum error before first vote {index}",{**commit,"votes":v},21)
    add("bad enclosing commit body before invalid votes", {**commit,"body":None,"votes":None},25)
    add("valid commit header but valid unequal-to-header positive signed view",
        body(view=commit["body"]["view"]+1),21)
    add("availability malformed vote before invalid commit integer",
        body(view=0),25,{**av,"votes":[None,*av["votes"][1:]]})
    add("availability bad fourth signature before invalid commit header",
        None,22,{**av,"votes":[*av["votes"][:3],{**av["votes"][3],"signature":None}]})
    add("availability fourth duplicated old signer before invalid commit digest",
        body(value=None),21,{**av,"votes":[*av["votes"][:3],{**av["votes"][2],"signature":None}]})
    add("commit duplicate before malformed signature",
        vote_list(votes[0],{**votes[0],"signature":None},*votes[2:]),21)
    add("commit decreasing before malformed signature",
        vote_list(votes[1],{**votes[0],"signature":None},*votes[2:]),21)
    add("commit invalid first signature before later vote shape",
        vote_list({**votes[0],"signature":None},None,*votes[2:]),22)
    add("commit matching member but signature of availability transcript",
        vote_list({**votes[0],"signature":av["votes"][0]["signature"]},*votes[1:]),22)
    for index in (0,1,2,3):
        for label,patch,code in (
            ("shape", None,25),
            ("zero nested view", {"body":{**commit["body"],"view":0,"phase":None}},16),
            ("actual unequal signed view", {"body":{**commit["body"],"view":commit["body"]["view"]+1}},21),
            ("body digest", {"body":{**commit["body"],"value":"bad"}},26),
            ("unknown signer", {"signer":"dd"*32,"signature":None},21),
            ("strict-signature failure", {"signature":"00"*64},22),
        ):
            changed=[*votes]
            changed[index] = {**votes[index],**patch} if patch is not None else None
            add(f"commit vote {index+1}: {label}",vote_list(*changed),code)

    for label, documents in (("original-signed max views and present next committee",upper),
                             ("original-signed max availability and commit votes",generated)):
        gb,gm,gc=documents
        g=json.loads(gb)
        gv=g["commit"]["votes"]
        assert len(gv)==32
        small.append((label,frame(gb,gm,gc),0))
        for description, vs, code in (
            ("exact quorum 22",gv[:22],0),
            ("below quorum 21",gv[:21],21),
            ("over roster 33",gv+[gv[-1]],21),
            ("bad 32nd signature after quorum",gv[:-1]+[{**gv[-1],"signature":None}],22),
            ("duplicate 32nd signer after quorum",gv[:-1]+[{**gv[-2],"signature":None}],21),
        ):
            raw=canonical({**g,"commit":{**g["commit"],"votes":vs}})
            small.append((f"{label}: {description}",frame(raw,gm,gc),code))
    mb,cb=json.loads(m),json.loads(c)
    mutated=canonical({**original,"availability":None,"commit":None})
    for label,bb,mm,cc,code in (
        ("committee schema before both certificate shapes",mutated,canonical({**mb,"schema":"bad"}),c,17),
        ("committee threshold before context shape",mutated,canonical({**mb,"quorum":2}),b"{}",17),
        ("trusted context profile before both certificates",mutated,m,canonical({**cb,"profile":"bad"}),18),
        ("embedded context before both certificates",
         canonical({**original,"context":{**cb,"parent":"fe"*32},"commit":None}),m,c,18),
        ("statement binding before both certificate shapes",
         canonical({**original,"statement":{**original["statement"],"context":"00"*32},"commit":None}),m,c,19),
        ("all document loads before committee schema",
         mutated,canonical({**mb,"schema":"bad"}),b"null ",24),
    ):
        small.append((label,frame(bb,mm,cc),code))
    wide.append(("oversize trusted context before malformed raw certificate",
                 frame(b"{}",m,b"x"*(LIMIT+1)),23))
    return small,wide


class ReleaseFinalityPublicRawOrderTests(unittest.TestCase):
    def test_raw_both_phases_original_public_result(self):
        inputs=SOURCE,REFERENCE,ORIGINAL,WORKSPACE,LOCK,FIXTURE,COMMITTEE,CONTEXT
        frozen=tuple(map(sha,inputs))
        with tempfile.TemporaryDirectory(prefix="trnm-finality-public-raw-order-") as folder:
            oracle,env,combined,deps=build_original(Path(folder),reference=REFERENCE)
            generated=run([str(oracle),"--generated"],env=env,timeout=60)
            upper=run([str(oracle),"--generated-upper"],env=env,timeout=60)
            self.assertFalse(generated.stderr or upper.stderr)
            small,wide=corpus(*(tuple(bytes.fromhex(s) for s in r.stdout.splitlines())
                                for r in (generated,upper)))
            response=run([str(oracle)],env=env,timeout=60,
                         stdin="".join(raw.hex()+"\n" for _,raw,_ in small+wide))
            self.assertFalse(response.stderr)
        expected=[]
        for line in response.stdout.splitlines():
            public,data=line.split()
            expected.append((int(public),bytes.fromhex(data) if data!="-" else b""))
        self.assertEqual(len(expected),len(small)+len(wide))
        self.assertEqual({code for code,_ in expected},{0,*range(16,27)})
        for (label,_,code),(public,_) in zip(small+wide,expected,strict=True):
            self.assertEqual(public,code,label)

        output,scratch=b"O"*(OUTPUT+11),b"W"*(SCRATCH+19)
        for backend in ("direct","selfhost"):
            options={"max_input_extent":PROFILE} if backend=="selfhost" else {}
            with NativeModule(SOURCE,byte_exports=("f0",),backend=backend,**options) as native:
                # A max-roster case may execute 64 strict native checks.
                # Keep these independently observable under the same fixed
                # process cap; never bundle several full certificates into
                # a single opaque timeout batch.
                calls=[]
                pending=[]
                for _,raw,_ in small:
                    item=("f0",[raw,output,scratch])
                    if len(raw)>8192:
                        if pending:
                            calls+=native.call_many(pending,timeout=60)
                            pending=[]
                        calls.append(native.call(*item,timeout=60))
                    else:
                        pending.append(item)
                        if len(pending)==8:
                            calls+=native.call_many(pending,timeout=60)
                            pending=[]
                if pending:
                    calls+=native.call_many(pending,timeout=60)
                cases=small
                if backend=="selfhost":
                    calls += [native.call("f0",[raw,output,scratch],timeout=60)
                              for _,raw,_ in wide]
                    cases=small+wide
                self.assertEqual(len(calls),len(cases))
                for (label,raw,_),call,(public,data) in zip(cases,calls,expected):
                    with self.subTest(backend=backend,label=label):
                        got=call.require_returned()
                        self.assertEqual(got.value,public)
                        if public == 0:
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
                                  "strict_both_phases_from_original_bytes":True,
                                  "original_source":frozen[2],"oracle_adapter":frozen[1],
                                  "combined_source":combined,"dependencies":deps},
                                 sort_keys=True),flush=True)
        self.assertEqual(frozen,tuple(map(sha,inputs)))


if __name__=="__main__":
    unittest.main()
