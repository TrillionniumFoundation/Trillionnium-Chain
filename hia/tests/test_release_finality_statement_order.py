"""Exact original finality statement prefix on real HIA and Rust public readers."""
import hashlib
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

SOURCE = ROOT / "hia/src/consensus/release_finality_statement_order.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_statement_order_reference.rs"
SCRATCH = 17088
OUTPUT = 408


def identity(value):
    return hashlib.sha256(b"TRNM-RELEASE-FINALITY-V2\0"+canonical(value)).hexdigest()


def corpus():
    b, m, c = (p.read_bytes() for p in (FIXTURE, COMMITTEE, CONTEXT))
    original = json.loads(b)
    statement = original["statement"]
    original_context = json.loads(c)
    rows = []

    def s(**fields):
        return {**statement, **fields}

    def bo(**fields):
        return canonical({**original, **fields})

    def add(label, bundle, expected=None, committee=m, context=c):
        rows.append((label,frame(bundle,committee,context),expected))

    add("original public accepts", b, 0)
    add("prefix does not accept malformed availability",bo(availability=None),0)
    add("prefix does not accept malformed commit",bo(commit=None),0)
    for i, value in enumerate((None, True, [], 2.0, "x", {})):
        add(f"bundle shape {i}",canonical(value),25)
        add(f"statement shape {i}",bo(statement=value),25)
    for field in original:
        remaining = {k:v for k,v in original.items() if k!=field}
        add(f"missing bundle {field}",canonical(remaining),25)
        add(f"renamed bundle {field}",canonical({**remaining,field+"_":original[field]}),25)
    for field in statement:
        remaining = {k:v for k,v in statement.items() if k!=field}
        add(f"missing statement {field}",bo(statement=remaining),25)
        add(f"renamed statement {field}",
            bo(statement={**remaining,field+"_":statement[field]}),25)

    differing={**original_context,"parent":"77"*32}
    add("valid but differing embedded context before bad statement",
        bo(context=differing,statement=[]),18)
    add("statement shape does not shadow context mismatch",bo(context=[],statement=None),18)
    add("context and bundle spans must be byte-equal, not prefix-equal",
        bo(context={**original_context,"z":0},statement=None),18)
    add("trusted context shape before bundle load semantic",b"{}",25,context=b"{}")
    add("trusted context last load before bundle shape",b"{}",24,context=b"null ")
    add("committee shape before bundle shape",b"{}",25,committee=b"{}")
    add("committee header integer before bundle semantic",b"{}",16,
        committee=canonical({**json.loads(m),"quorum":0}))
    add("context profile mismatch before bundle shape",b"{}",18,
        context=canonical({**original_context,"profile":"bad"}))
    add("context digest precedes statement field",bo(statement=s(context="?",model="?")),26)
    add("valid but wrong statement context precedes model digest",
        bo(statement=s(context="f1"*32,model="?")),19)
    add("model field precedes retention",bo(statement=s(model="?",retention_height=False)),26)
    add("evaluation field precedes retention",bo(statement=s(evaluation="?",retention_height=False)),26)
    add("availability field precedes retention",bo(statement=s(availability="?",retention_height=False)),26)
    add("retention precedes state_root",bo(statement=s(retention_height=False,state_root="?")),16)
    add("state_root precedes next_committee",bo(statement=s(state_root="?",next_committee=False)),26)
    for field in ("context","model","evaluation","availability","state_root","next_committee"):
        for i,value in enumerate((True,[],{},0,"","A"*64,"a"*63,"a"*65)):
            add(f"invalid {field} {i}",bo(statement=s(**{field:value})),26)
    for i,value in enumerate((None, False, -1, 1.0, 0, 2**63,2**64-1)):
        add(f"invalid retention {i}",bo(statement=s(retention_height=value)),16)
    add("maximum retention",bo(statement=s(retention_height=2**63-1)),0)
    add("non-null next committee",bo(statement=s(next_committee="ca"*32)),0)
    add("present all-zero next committee",bo(statement=s(next_committee="00"*32)),0)
    add("explicit absent next committee",bo(statement=s(next_committee=None)),0)
    for height in (4,2**63-1):
        ctx={**original_context,"height":height}
        add(f"retention at trusted height {height}",
            bo(context=ctx,statement=s(context=identity(ctx),retention_height=height)),0,
            context=canonical(ctx))
        add(f"retention below trusted height {height}",
            bo(context=ctx,statement=s(context=identity(ctx),retention_height=height-1)),16,
            context=canonical(ctx))

    maximum=b'"'+b'x'*(LIMIT-2)+b'"'
    wide=[
        ("large canonical bundle rejected at shape",frame(maximum,m,c),25),
        ("large context load error before bundle shape",frame(b"{}",m,b"x"*(LIMIT+1)),23),
        ("large accepted bundle prefix with refused later certificate",
         frame(bo(availability="x"*(LIMIT-20000)),m,c),0),
    ]
    return rows,wide


class ReleaseFinalityStatementOrderTests(unittest.TestCase):
    def test_statement_differential_and_original_public_precedence(self):
        inputs=SOURCE,REFERENCE,ORIGINAL,WORKSPACE,LOCK,FIXTURE,COMMITTEE,CONTEXT
        frozen=tuple(map(sha,inputs))
        small,wide=corpus()
        with tempfile.TemporaryDirectory(prefix="trnm-finality-statement-order-") as folder:
            oracle,env,combined,deps=build_original(Path(folder),reference=REFERENCE)
            response=run([str(oracle)],env=env,timeout=60,
                         stdin="".join(raw.hex()+"\n" for _,raw,_ in small+wide))
            self.assertFalse(response.stderr)
        expected=[]
        for line in response.stdout.splitlines():
            stage,public,data=line.split()
            expected.append((int(stage),int(public),bytes.fromhex(data) if data!="-" else b""))
        self.assertEqual(len(expected),len(small)+len(wide))
        self.assertEqual({stage for stage,_,_ in expected},{0,16,18,19,23,24,25,26})
        self.assertEqual(expected[0][:2],(0,0))
        self.assertEqual(expected[1][:2],(0,25))
        self.assertEqual(expected[2][:2],(0,25))
        for (label,_,code),(stage,_,_) in zip(small+wide,expected,strict=True):
            if code is not None:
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
                                  "statement_prefix_does_not_accept_certificate":True,
                                  "original_source":frozen[2],"oracle_adapter":frozen[1],
                                  "combined_source":combined,"dependencies":deps},
                                 sort_keys=True),flush=True)
        self.assertEqual(frozen,tuple(map(sha,inputs)))


if __name__=="__main__":
    unittest.main()
