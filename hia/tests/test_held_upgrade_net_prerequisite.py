"""Actual held utilities into the original pre-receipt cost/strict-margin boundary."""
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path

import struct
import subprocess
import sys
import tempfile
import unittest

from hia.tests import test_cell_source_train as cct
from hia.tests.native_support import NativeModule
from hia.tests.test_cct_ordinary_input_reader import READER, wire
from hia.tests.test_cell_cct_trained_model_held_forward import (
    exact_decode, ordinary_packet, packed_i64, reference,
)
from hia.tests.test_cell_train_held_paired_score import held_sets, invoke, training
from hia.tests.test_held_fixed_dataset_value import (
    FROZEN as FORMAL, ORACLE as VALUE_ORACLE, ORDER, one_row,
)
from hia.tests.test_routed_int257_ordinary import ORIGINAL, PIN, SOURCE, locked_ordinary, records

ROOT = Path(__file__).resolve().parents[2]
MODULE=ROOT/"hia/src/model/held_upgrade_net_prerequisite.hepta"
MODELS=("candidate","current","best_single","mean_merge","pooled")
BUCKETS=("compute","evaluation","availability","serving")
UPGRADE="8d34ba29233b5ebbf28495d9269f1d46a9805c9f013ba97c2c63ec922330affa"
FROZEN_FORMAL={**FORMAL,"formal/pon-nakamoto-v1/upgrade_policy.py":UPGRADE}
REFERENCE = VALUE_ORACLE.split("for case in json.load(sys.stdin):",1)[0] + r"""
import ast, inspect
upgrade=sys.modules['upgrade_policy']
from hashlib import sha256
def token(x): return sha256(x.encode()).hexdigest()
def observe(case):
    artifact=case['artifacts']; rows=case['rows']; fixed=case['overhead']
    names=upgrade.MODELS
    def costs(value):
        return dict(zip(upgrade.COST_PARTS,value,strict=True))
    context=token('fixture context')
    owner=token('not an authorization key')
    policy=upgrade.UpgradePolicy(context=context,owner_key=owner,alpha=[1,20],bonus_cap=0)
    raw,plan=upgrade.freeze_plan(context=context,parent=artifact[1],candidate=artifact[0],
                controls=dict(zip(upgrade.CONTROLS,artifact[1:],strict=True)),
                window=token('fixture eval window'),canary_window=token('fixture canary window'),
                data_owner=token('fixture data declaration'),evaluation_protocol=token('fixture protocol'),
                independence_root=token('fixture not independent'),producer_control=token('fixture producer'),
                cost_unit=token('synthetic accounting'),cost_conversion=case['conversion'],
                overhead={m:costs(v) for m,v in zip(names,fixed,strict=True)},
                utility_cap=1,cluster_cost_cap=case['cap'],clusters=len(rows),
                freeze_height=1,future_height=2,evaluate_until=3,canary_until=4,
                margin=case['margin'],bet=[1,2],bonus_units=0)
    attempt=policy.begin(raw,plan,current_parent=artifact[1],height=1)
    observations=[dict(cluster=token('fixture cluster '+str(j)),content=token('fixture content '+str(j)),
                       height=2,models={m:dict(utility=int(p==label),costs=costs(v))
                                        for m,p,v in zip(names,pred,cost,strict=True)})
                  for j,(label,pred,cost) in enumerate(rows)]
    method=upgrade.UpgradePolicy.evaluate
    source,line=inspect.getsourcelines(method)
    import textwrap
    ast_func=ast.parse(textwrap.dedent(''.join(source))).body[0]
    gate,=[n for n in ast.walk(ast_func) if isinstance(n,ast.Call) and
          isinstance(n.func,ast.Attribute) and n.func.attr=='_receipt']
    halt=line+gate.lineno-1
    class StopBeforeReceipt(Exception): pass
    snapshot={}
    def trace(frame,event,arg):
        if event=='line' and frame.f_code is method.__code__ and frame.f_lineno==halt:
            env=frame.f_locals
            snapshot.update(sums={name:[value.numerator,value.denominator]
                            for name,value in env['sums'].items()},clusters=len(env['clusters']))
            snapshot['margins']={name:env['sums'][name]>env['margin']*len(rows) for name in upgrade.CONTROLS}
            raise StopBeforeReceipt
        return trace
    sys.settrace(trace)
    try:
        # No receipt is supplied or generated. The trace cuts off execution
        # before the original _receipt function is invoked.
        policy.evaluate(attempt,observations,None,current_parent=artifact[1],height=2)
    except StopBeforeReceipt:
        pass
    finally:
        sys.settrace(None)
    assert snapshot and policy._entries[attempt]['status']=='frozen'
    assert len(policy._events)==1 and not policy._clusters and not policy._contents
    snapshot['receipt_called']=False
    snapshot['original_phase_remains_frozen']=True
    return snapshot

for case in json.load(sys.stdin):
    if case['kind']=='controls':
        parent,candidate=public(case['parent']),public(case['candidate'])
        controls=bundle.control_models(parent,candidate,case['calibration'],parent['base'])
        print(json.dumps(dict(artifacts=[bundle.artifact_id(m) for m in [candidate,*controls.values()]],
                              controls=list(controls.values())),sort_keys=True))
    else:
        print(json.dumps(observe(case),sort_keys=True))
"""
PACK=struct.Struct("<QQ"+"qQ"*4)
RECORD=struct.Struct("<qqqBB")
UCAP=10**12


def sha(raw):
    return sha256(raw).hexdigest()


def original_policy(cases):
    def verify():
        return {name:sha((ROOT/name).read_bytes()) for name in FROZEN_FORMAL}==FROZEN_FORMAL
    if not verify():
        raise ValueError("retained formal modules changed")
    request=json.dumps(cases,separators=(",",":")).encode()
    p=subprocess.run([sys.executable,"-IB","-c",REFERENCE,str(ROOT),*ORDER,"upgrade_policy"],
                     input=request,capture_output=True,timeout=30,check=True,cwd=ROOT)
    if p.stderr or not verify():
        raise ValueError("retained formal modules changed or unexpected oracle stderr")
    return list(map(json.loads,p.stdout.splitlines())),dict(request=sha(request),stdout=sha(p.stdout),pins=FROZEN_FORMAL)


def complete_costs(n, row, *, add=0):
    # Explicit inert metering schedule exercising the four distinct source
    # buckets; it is not a report of actual deployed GPU, custody or cash cost.
    return ((n+row)%3+add,(n+row)%2, n%3, (2*n+row)%3)


def policy_case(labels, outputs, artifacts, k):
    assert len(outputs)==5 and len(labels)>=20
    overhead=[complete_costs(model,7,add=(k==1 and model==0)*91) for model in range(5)]
    model_predictions=[list(RECORD.iter_unpack(p)) for p in outputs]
    case=dict(kind="net",artifacts=artifacts,overhead=overhead,cap=16,
              conversion=((1,16),(3,16),(2,15))[k],margin=((0,1),(0,1),(1,8))[k],rows=[])
    for i,label in enumerate(labels):
        pred=[p[i][4] for p in model_predictions]
        # In the middle schedule only, the fixed candidate overhead dominates.
        costs=[complete_costs(j,i,add=(k==1 and j==0)*4) for j in range(5)]
        case["rows"].append((label,pred,costs))
    return case


def native_input(case, outputs):
    head=struct.pack("<8s6Q",b"UPNET001",len(case["rows"]),*case["conversion"],*case["margin"],case["cap"])
    fixed=b"".join(struct.pack("<4Q",*costs) for costs in case["overhead"])
    joined=bytearray(head+fixed)
    for index,(label,_,row_costs) in enumerate(case["rows"]):
        joined.extend(struct.pack("<Q",label))
        for predictions,costs in zip(outputs,row_costs,strict=True):
            joined.extend(predictions[26*index:26*(index+1)])
            joined.extend(struct.pack("<4Q",*costs))
    assert len(joined)==216+298*len(case["rows"])
    return bytes(joined)


def expected_packet(case, original):
    denom=case["conversion"][1]
    words=[original["clusters"],denom]
    for name in MODELS[1:]:
        amount=Fraction(*original["sums"][name])*denom
        assert amount.denominator==1
        words.extend((amount.numerator,int(original["margins"][name])))
    assert original["receipt_called"] is False
    assert original["original_phase_remains_frozen"] is True
    return PACK.pack(*words)


def encoded(model):
    model={k:model[k] for k in ("base","deltas","router")}
    model["schema"]="pon-cell-stateful-native-int257-v1/model"
    return json.dumps(model,separators=(",",":")).encode()


class HeldUpgradeNetPrerequisiteTests(unittest.TestCase):
    def test_two_stock_held_observations_against_full_original_pre_receipt_cut(self):
        named=training()
        history,train=reference(named)
        canonical=[history[0][4],history[0][3]]
        self.assertNotEqual(*canonical)
        (controls,),control_proof=original_policy([dict(kind="controls",candidate=json.loads(canonical[0]),
                                   parent=json.loads(canonical[1]),calibration=one_row("net-calibration"))])
        self.assertEqual(encoded(controls["controls"][0]),canonical[1])
        original_models=canonical+[encoded(r) for r in controls["controls"][1:]]
        cohorts=held_sets()[:3]
        packets=[ordinary_packet(model,packed_i64(exact_decode(model)),held)
                 for _,_,held,*_ in cohorts for model in original_models]
        request=b"".join(struct.pack("<I",len(p))+p for p in packets)
        self.assertEqual(sha(ORIGINAL.read_bytes()),PIN)
        with tempfile.TemporaryDirectory(prefix="trnm-held-upgrade-net-") as tmp:
            raw=locked_ordinary(Path(tmp),request)
        original_outputs=list(records(raw,15))
        self.assertEqual([code for code,_ in original_outputs],[0]*15)
        prepared_cases=[]
        for k,(_,rows,_,*_) in enumerate(cohorts):
            outputs=[data for _,data in original_outputs[5*k:5*(k+1)]]
            prepared_cases.append(policy_case([r["label"] for r in rows],outputs,controls["artifacts"],k))
        oracle,policy_proof=original_policy(prepared_cases)
        want=[expected_packet(c,q) for c,q in zip(prepared_cases,oracle,strict=True)]
        self.assertEqual(tuple(PACK.unpack(want[1])[3::2]),(0,0,0,0))
        self.assertTrue(any(PACK.unpack(want[0])[3::2]))
        self.assertTrue(any(any(n<0 for n in PACK.unpack(x)[2::2]) for x in want))
        native_ids={}
        for mode in ("direct","selfhost"):
            with (NativeModule(cct.MODULE,backend=mode,byte_exports=("f0",)) as train_module,
                  NativeModule(READER,backend=mode,byte_exports=("f0",)) as read_model,
                  NativeModule(SOURCE,backend=mode,byte_exports=("f0",)) as infer,
                  NativeModule(MODULE,backend=mode,byte_exports=("f0",)) as native):
                native_ids[mode]={k:m.artifact_sha256 for k,m in
                                  (("train",train_module),("reader",read_model),("infer",infer),("net",native))}
                actual_reports=[]
                for (_,source),(_,want_report,_,_,_) in zip(named,history,strict=True):
                    fill=b"\x90"*(len(want_report)+7)
                    ret=train_module.call("f0",[source,fill,b"\x12"*cct.ARENA]).require_returned()
                    self.assertEqual((ret.value,ret.arguments[0],ret.arguments[1]),
                                     (0,source,want_report+fill[len(want_report):]))
                    actual_reports.append((ret.arguments[0],ret.arguments[1][:len(want_report)]))
                for k,((_,rows,held,*_),case,wanted) in enumerate(zip(cohorts,prepared_cases,want,strict=True)):
                    old_packets=packets[k*5:(k+1)*5]
                    in_native=[invoke(self,read_model,wire(*actual,held),len(old_packets[index]))
                               for index,actual in enumerate(actual_reports)] + old_packets[2:]
                    self.assertEqual(in_native,old_packets)
                    outs=[invoke(self,infer,q,len(rows)*26) for q in in_native]
                    self.assertEqual(outs,[data for _,data in original_outputs[k*5:(k+1)*5]])
                    got=invoke(self,native,native_input(case,outs),80)
                    self.assertEqual(got,wanted)
        proof=dict(native=native_ids,original_train=train,original_ordinary=PIN,
                   original_ordinary_request=sha(request),original_ordinary_stdout=sha(raw),
                   original_controls=control_proof,original_policy=policy_proof,
                   net_values=[PACK.unpack(w) for w in want],synthetic_only=True,receipt_called=False)
        print(json.dumps(proof,sort_keys=True),flush=True)
        if path:=os.getenv("HIA_HELD_UPGRADE_NET_PROOF"):
            Path(path).write_text(json.dumps(proof,sort_keys=True,indent=2)+"\n")

    def test_exact_margin_boundary_and_refuses_bad_samples_before_writing(self):
        labels=[1]*20
        record=lambda p: RECORD.pack(*(1 if i==p else 0 for i in range(3)),0,p)
        outputs=[record(p)*20 for p in (1,0,1,0,0)]
        bogus_artifacts=[sha(f"inert artifact {k}".encode()) for k in range(5)]
        zeros=[(0,0,0,0)]*5
        case=dict(kind="net",artifacts=bogus_artifacts,overhead=zeros,cap=UCAP,
                  conversion=(1,16),margin=(1,1),
                  rows=[(label,(1,0,1,0,0),zeros) for label in labels])
        large=dict(case,overhead=[(UCAP,)*4]*5,conversion=(16,1),margin=(0,1),
                   rows=[(label,(1,0,1,0,0),[(UCAP,0,0,0)]*5) for label in labels])
        answers,_=original_policy([case,large])
        positive=[native_input(q,outputs) for q in (case,large)]
        result=[expected_packet(q,a) for q,a in zip((case,large),answers,strict=True)]
        self.assertEqual(PACK.unpack(result[0]),(20,16,320,0,0,0,320,0,320,0))
        self.assertEqual(PACK.unpack(result[1]),(20,1,20,1,0,0,20,1,20,1))
        pole=positive[0]
        dest=b"\x75"*91
        scratch=b"\x81"*28
        def change(raw,i,part):
            return raw[:i]+part+raw[i+len(part):]
        negative=[(b"",dest,100),(pole[:-1],dest,100),(pole+b"x",dest,100),
                  (change(pole,8,struct.pack("<Q",19)),dest,100),
                  (change(pole,8,struct.pack("<Q",65)),dest,100),
                  (change(pole,16,struct.pack("<2Q",2,2)),dest,100),
                  (change(pole,48,struct.pack("<Q",0)),dest,100),
                  (pole,dest[:79],102),(change(pole,56+16,struct.pack("<Q",UCAP+1)),dest,103),
                  (change(pole,216,struct.pack("<Q",3)),dest,103),
                  (change(pole,216+8+25,bytes([2])),dest,103),
                  (change(pole,len(pole)-16,struct.pack("<2Q",UCAP,1)),dest,103)]
        for mode in ("direct","selfhost"):
            with NativeModule(MODULE,backend=mode,byte_exports=("f0",)) as native:
                for inp,want in zip(positive,result,strict=True):
                    self.assertEqual(invoke(self,native,inp,80),want)
                for raw,out,code in negative:
                    ret=native.call("f0",[raw,out,scratch]).require_returned()
                    self.assertEqual((ret.value,ret.arguments),(code,[raw,out,scratch]))
