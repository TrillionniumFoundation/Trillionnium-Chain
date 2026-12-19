"""Exact original held e-value prerequisite; no receipt or disposition."""
from fractions import Fraction
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from hia.tests import test_cell_source_train as cct
from hia.tests import test_held_upgrade_net_prerequisite as net
from hia.tests.native_support import NativeModule
from hia.tests.test_cct_ordinary_input_reader import READER, wire
from hia.tests.test_cell_cct_trained_model_held_forward import (
    exact_decode, ordinary_packet, packed_i64, reference,
)
from hia.tests.test_cell_train_held_paired_score import held_sets, invoke, training
from hia.tests.test_held_fixed_dataset_value import ORDER, one_row
from hia.tests.test_routed_int257_ordinary import ORIGINAL, PIN, SOURCE, locked_ordinary, records

MODULE=net.ROOT/"hia/src/model/held_upgrade_evalue_prerequisite.hepta"
BITS=struct.Struct("<4Q")


def original_cases(cases):
    # Only instrument the fixture, never the pinned original source. The
    # tracer stops before the original _receipt and reads its accumulators.
    reference=net.REFERENCE
    changes=[
        ("    policy=upgrade.UpgradePolicy(context=context,owner_key=owner,alpha=[1,20],bonus_cap=0)",
         "    seq=case.get('sequence',1)\n    policy=upgrade.UpgradePolicy(context=context,owner_key=owner,alpha=case.get('alpha',[1,20]),bonus_cap=0,max_attempts=1024)"),
        ("    raw,plan=upgrade.freeze_plan(context=context,parent=artifact[1],candidate=artifact[0],",
         "    frozen_inputs=dict(context=context,parent=artifact[1],candidate=artifact[0],"),
        ("margin=case['margin'],bet=[1,2],bonus_units=0)\n    attempt=policy.begin(raw,plan,current_parent=artifact[1],height=1)",
         """margin=case['margin'],bet=case.get('bet',[1,2]),bonus_units=0)
    for index in range(1,seq):
        pending=dict(frozen_inputs,candidate=token('earlier cancelled inert attempt '+str(index)))
        r,d=upgrade.freeze_plan(**pending)
        previous=policy.begin(r,d,current_parent=artifact[1],height=1)
        policy.cancel(previous,reason='cancelled',height=1)
    raw,plan=upgrade.freeze_plan(**frozen_inputs)
    attempt=policy.begin(raw,plan,current_parent=artifact[1],height=1)"""),
        ("            snapshot['margins']={name:", """            snapshot['products']={name:[p.numerator,p.denominator]
                                  for name,p in env['evalues'].items()}
            snapshot['allowance']=[env['entry']['alpha'].numerator,env['entry']['alpha'].denominator]
            snapshot['clears']={name:p*env['entry']['alpha']>=len(upgrade.CONTROLS)
                                for name,p in env['evalues'].items()}
            snapshot['margins']={name:"""),
        ("    assert len(policy._events)==1 and not policy._clusters and not policy._contents",
         "    assert len(policy._events)==2*(seq-1)+1 and not policy._clusters and not policy._contents"),
    ]
    for old,new in changes:
        assert reference.count(old)==1
        reference=reference.replace(old,new)
    def current():
        return {path:net.sha((net.ROOT/path).read_bytes()) for path in net.FROZEN_FORMAL}
    assert current()==net.FROZEN_FORMAL
    request=json.dumps(cases,separators=(",",":")).encode()
    run=subprocess.run([sys.executable,"-IB","-c",reference,str(net.ROOT),*ORDER,"upgrade_policy"],
                       input=request,capture_output=True,timeout=45,check=True,cwd=net.ROOT)
    assert not run.stderr and current()==net.FROZEN_FORMAL
    return list(map(json.loads,run.stdout.splitlines())),dict(request=net.sha(request),
                      stdout=net.sha(run.stdout),pins=net.FROZEN_FORMAL)


def framed(case, native_net_input):
    return struct.pack("<8s5Q",b"UPEV0001",*case["bet"],*case["alpha"],case["sequence"])+native_net_input


def limb_value(digits):
    assert len(digits)==1024 and max(digits)<16
    value=0
    for digit in reversed(digits):
        value=(value<<4)|digit
    return value


def exact_native(test, module, frame, oracle):
    out=b"\xca"*41
    arena=b"\xe7"*2051
    ret=module.call("f0",[frame,out,arena]).require_returned()
    raw,after,scratch=ret.arguments
    want=tuple(int(oracle["clears"][name]) for name in net.MODELS[1:])
    test.assertEqual((ret.value,raw,after,scratch[2048:]),(0,frame,BITS.pack(*want)+out[32:],arena[2048:]))
    # Unreduced exact cross-product ratio, independently expected from
    # original Fraction evaluation, for the last control (pooled).
    left,right=limb_value(scratch[:1024]),limb_value(scratch[1024:2048])
    ratio=Fraction(*oracle["products"]["pooled"])*Fraction(*oracle["allowance"])/4
    test.assertEqual(Fraction(left,right),ratio)
    return want


class HeldUpgradeEvaluePrerequisiteTests(unittest.TestCase):
    def test_original_allowance_with_exact_equality_late_sequence_and_zero_factors(self):
        def build(rows,pred,overhead,buckets,*,cap=1,conv=(1,16),margin=(0,1),
                  bet=(1,1),alpha=(1,131072),sequence=1):
            rec=lambda p: net.RECORD.pack(*(1 if i==p else 0 for i in range(3)),0,p)
            outputs=[rec(p)*rows for p in pred]
            case=dict(kind="net",artifacts=[net.sha(f"fixture artifact {j}".encode()) for j in range(5)],
                      rows=[(1,pred,buckets)]*rows,overhead=overhead,cap=cap,
                      conversion=conv,margin=margin,bet=bet,alpha=alpha,sequence=sequence)
            return case,outputs
        zero=(0,0,0,0)
        one=(1,0,0,0)
        group=[zero,one,one,one,one]
        cases=[
            build(20,[1,0,0,0,0],group,group,alpha=(1,131072)),
            build(20,[1,0,0,0,0],group,group,alpha=(1,131073)),
            build(20,[1,0,0,0,0],group,group,alpha=(1,131071)),
            build(20,[0,1,1,1,1],[one,zero,zero,zero,zero],[one,zero,zero,zero,zero]),
            build(64,[1,0,0,1,0],[(net.UCAP,)*4]*5,
                  [zero,(net.UCAP,0,0,0),zero,zero,(0,net.UCAP,0,0)],
                  cap=net.UCAP,conv=(16,15),margin=(16,15),bet=(15,16),
                  alpha=(1,10**9),sequence=1024),
        ]
        observed,_=original_cases([case for case,_ in cases])
        self.assertEqual(observed[0]["products"]["pooled"],[1<<20,1])
        self.assertEqual(observed[3]["products"]["pooled"],[0,1])
        self.assertEqual(observed[4]["allowance"],[1,10**9*1024*1025])
        inp=[framed(case,net.native_input(case,outputs)) for case,outputs in cases]
        pole=inp[0]; out=b"\x97"*35; work=b"\xeb"*2050
        edit=lambda raw,i,new: raw[:i]+new+raw[i+len(new):]
        bad=[(pole[:-1],out,work,100),(pole+b"x",out,work,100),
             (edit(pole,8,struct.pack("<2Q",2,1)),out,work,100),
             (edit(pole,24,struct.pack("<2Q",1,19)),out,work,100),
             (edit(pole,24,struct.pack("<2Q",2,40)),out,work,100),
             (edit(pole,40,struct.pack("<Q",0)),out,work,100),
             (edit(pole,40,struct.pack("<Q",1025)),out,work,100),
             (edit(pole,48,b"BAD!"),out,work,100),
             (edit(pole,264+8+25,bytes([2])),out,work,103),
             (edit(pole,len(pole)-8,struct.pack("<Q",net.UCAP+1)),out,work,103),
             (pole,out[:31],work,102),(pole,out,work[:2047],102)]
        for mode in ("direct","selfhost"):
            with NativeModule(MODULE,backend=mode,byte_exports=("f0",)) as module:
                got=[exact_native(self,module,frame,answer) for frame,answer in zip(inp,observed,strict=True)]
                self.assertEqual(got[:4],[(1,)*4,(0,)*4,(1,)*4,(0,)*4])
                for raw,o,w,code in bad:
                    ret=module.call("f0",[raw,o,w]).require_returned()
                    self.assertEqual((ret.value,ret.arguments),(code,[raw,o,w]))

    def test_genuine_margin_stream_and_all_four_exact_evidence_controls(self):
        named=training()
        trained,train_proof=reference(named)
        canonical=[trained[0][4],trained[0][3]]
        (controls,),controls_proof=net.original_policy([dict(kind="controls",candidate=json.loads(canonical[0]),
                        parent=json.loads(canonical[1]),calibration=one_row("evalue-calibration"))])
        models=canonical+[net.encoded(value) for value in controls["controls"][1:]]
        cohorts=held_sets()[:3]
        packets=[ordinary_packet(model,packed_i64(exact_decode(model)),held)
                 for _,_,held,*_ in cohorts for model in models]
        exact_request=b"".join(struct.pack("<I",len(p))+p for p in packets)
        self.assertEqual(net.sha(ORIGINAL.read_bytes()),PIN)
        with tempfile.TemporaryDirectory(prefix="trnm-exact-held-evalue-") as tmp:
            original=locked_ordinary(Path(tmp),exact_request)
        original_reports=list(records(original,len(packets)))
        self.assertEqual([s for s,_ in original_reports],[0]*len(packets))
        input_cases=[]
        for j,(_,rows,_,*_) in enumerate(cohorts):
            outs=[report for _,report in original_reports[5*j:5*j+5]]
            profile=net.policy_case([x["label"] for x in rows],outs,controls["artifacts"],j)
            profile.update(kind="evalue",bet=(1,1) if j<2 else (3,8),alpha=(1,20),sequence=(1,4,8)[j])
            input_cases.append(profile)
        formal,formal_proof=original_cases(input_cases)
        traces={}; images={}
        for backend in ("direct","selfhost"):
            with (NativeModule(cct.MODULE,backend=backend,byte_exports=("f0",)) as train,
                  NativeModule(READER,backend=backend,byte_exports=("f0",)) as reader,
                  NativeModule(SOURCE,backend=backend,byte_exports=("f0",)) as infer,
                  NativeModule(net.MODULE,backend=backend,byte_exports=("f0",)) as margins,
                  NativeModule(MODULE,backend=backend,byte_exports=("f0",)) as evidence):
                images[backend]={name:mod.artifact_sha256 for name,mod in
                                 (("train",train),("reader",reader),("infer",infer),
                                  ("margins",margins),("evidence",evidence))}
                reports=[]
                for (_,source),(_,expected,*_) in zip(named,trained,strict=True):
                    out=b"\x98"*(len(expected)+7)
                    ret=train.call("f0",[source,out,b"\xee"*cct.ARENA]).require_returned()
                    self.assertEqual((ret.value,ret.arguments[0],ret.arguments[1]),
                                     (0,source,expected+out[len(expected):]))
                    reports.append((ret.arguments[0],ret.arguments[1][:len(expected)]))
                traces[backend]=[]
                for j,((_,rows,held,*_),case,e) in enumerate(zip(cohorts,input_cases,formal,strict=True)):
                    start=j*5
                    wires=[invoke(self,reader,wire(*r,held),len(packets[start+k]))
                           for k,r in enumerate(reports)]+packets[start+2:start+5]
                    self.assertEqual(wires,packets[start:start+5])
                    preds=[invoke(self,infer,q,26*len(rows)) for q in wires]
                    self.assertEqual(preds,[q for _,q in original_reports[start:start+5]])
                    actual_input=net.native_input(case,preds)
                    actual_margins=invoke(self,margins,actual_input,80)
                    self.assertEqual(actual_margins,net.expected_packet(case,e))
                    ebits=exact_native(self,evidence,framed(case,actual_input),e)
                    mbits=net.PACK.unpack(actual_margins)[3::2]
                    # Compare exactly the numeric prerequisite vector, not
                    # an original receipt-authorized status transition.
                    both=tuple(int(m and v) for m,v in zip(mbits,ebits,strict=True))
                    expected=tuple(int(e["clears"][name] and e["margins"][name]) for name in net.MODELS[1:])
                    self.assertEqual(both,expected)
                    traces[backend].append(dict(input=net.sha(actual_input),evalue=ebits,margin=mbits,both=both))
        self.assertEqual(traces["direct"],traces["selfhost"])
        self.assertTrue(any(any(v["evalue"]) for v in traces["direct"]))
        proof=dict(native=images,traces=traces["direct"],original_formal=formal_proof,
                   original_train=train_proof,original_controls=controls_proof,original_ordinary=PIN,
                   original_ordinary_request=net.sha(exact_request),original_ordinary_stdout=net.sha(original),
                   receipt_called=False,synthetic_only=True)
        print(json.dumps(proof,sort_keys=True),flush=True)
        if dest:=os.getenv("HIA_HELD_UPGRADE_EVALUE_PROOF"):
            Path(dest).write_text(json.dumps(proof,sort_keys=True,indent=2)+"\n")
