"""Native fixed-dataset rational observation, not an adoption verdict."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest

from hia.tests import test_cell_source_train as cct
from hia.tests import test_paired_evaluation_score as paired
from hia.tests.native_support import NativeModule
from hia.tests.test_cct_ordinary_input_reader import READER, wire
from hia.tests.test_cell_cct_trained_model_held_forward import (
    exact_decode, ordinary_packet, packed_i64, reference,
)
from hia.tests.test_cell_train_held_paired_score import (
    BRIDGE, held_sets, invoke, placeholder, training,
)
from hia.tests.test_routed_int257_ordinary import ORIGINAL, PIN, SOURCE, features, locked_ordinary, records

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "hia/src/model/held_fixed_dataset_value.hepta"
PACK = struct.Struct("<QQQQQqQQQQ")
ORDER = ("contract_wire","strict_signature","work_oracle","bounded_process","work_backend",
         "ledger","model_contract","evaluation","evaluation_bundle")
FROZEN = {**paired.PINS, **{f"formal/pon-nakamoto-v1/{name}.py": pin for name,pin in {
    "strict_signature":"73bc57699d1104d568130d565a090a555bfb13e9c70748cc77a84f3594e2a49e",
    "work_oracle":"2b90584fc4f102e9eb40ed5ab138746f4a4b3748544cd287f076a8804c955c18",
    "bounded_process":"823cd4f915b359207b6fe6f92a5a12fde7da71d55b2c5c49ce420b6ff808f95e",
    "work_backend":"cdda8a8ee3cc6fa280dbb7bce2e7527527f26602ea7056173d7e7e31ec4d1e27",
    "ledger":"129e64be6e26a97f0bfbbc698fee573c6d5b8fea2ef361e9e7ab2fe0ddd0333e",
    "model_contract":"e09bc14470c4115803fbb831700078f9b050d5c36d3b19693565e5047d5531bd",
    "evaluation_bundle":"69468989c22369f812a866fde48ed4c8dd16f15306620a222527d4e645f5699f",
}.items()}}
ORACLE = r"""
import json, pathlib, sys, types
root = pathlib.Path(sys.argv[1])
for name in sys.argv[2:]:
    source = root / 'formal/pon-nakamoto-v1' / (name+'.py')
    mod = types.ModuleType(name)
    mod.__file__ = str(source)
    sys.modules[name] = mod
    exec(compile(source.read_bytes(),str(source),'exec'),mod.__dict__)
bundle = sys.modules['evaluation_bundle']
evaluation = sys.modules['evaluation']
ledger = sys.modules['ledger']
contract = sys.modules['model_contract']
from fractions import Fraction
def ratio(x): return (x.numerator,x.denominator)
def public(view):
    model = {k:view[k] for k in ('base','deltas','router')}
    return dict(model,schema='hepta-source-owner-linear-256-v1',family=ledger.FAMILY.hex(),
                scale=1024,source='inert-locked-model-fixture',classes=contract.CLASSES,
                feature='signed-token-hash-256-clipped8-plus-bias-v1')
for case in json.load(sys.stdin):
    if case['kind']=='value':
        rows,cs,rs=case['rows'],case['candidate'],case['reference']
        a,b=evaluation.macro_accuracy(rows,cs),evaluation.macro_accuracy(rows,rs)
        print(json.dumps([len(evaluation._aligned(rows)),*ratio(a),*ratio(b),*ratio(a-b),*ratio(1-a),int(a==1)]))
        continue
    rows,partition,calibration=case['rows'],case['train'],case['calibration']
    parent,candidate=public(case['parent']),public(case['candidate'])
    controls=bundle.control_models(parent,candidate,calibration,parent['base'])
    raw,digest=bundle.freeze_bundle(source_commit='a'*40,round_number=1,parent_release='b'*64,
                  current=parent,candidate=candidate,controls=controls,
                  partitions=dict(train=partition,calibration=calibration,evaluation=rows))
    result=bundle.evaluate_bundle(raw,digest,rows,'evaluation',calibration_rows=calibration,
                                  expected_parent=bundle.artifact_id(parent))
    current_predictions=bundle.predict_rows(controls['current'],rows)
    print(json.dumps(dict(report=result,current_predictions=current_predictions),sort_keys=True))
"""


def sha(raw):
    return sha256(raw).hexdigest()


def oracle(cases):
    def hashes():
        return {p:sha((ROOT/p).read_bytes()) for p in FROZEN}
    if hashes()!=FROZEN:
        raise ValueError("original formal source set differs")
    request=json.dumps(cases,separators=(",",":")).encode()
    p=subprocess.run([sys.executable,"-IB","-c",ORACLE,str(ROOT),*ORDER],check=True,
                     cwd=ROOT,input=request,capture_output=True,timeout=30)
    if p.stderr or hashes()!=FROZEN:
        raise ValueError("original formal source set changed")
    return list(map(json.loads,p.stdout.splitlines())),dict(request=sha(request),stdout=sha(p.stdout),sources=FROZEN)


def formal_rows(name, rows, held):
    # Formal bundle mandates full 64-hex identifiers and explicit content
    # digest; offline native EAS1 only supports up to 32 ASCII characters.
    # IDs are a one-to-one representation of the same fixture row order,
    # not an equality claim about partition-manifest digest bytes.
    assert len(rows)==len(held)
    assert len({r["id"] for r in rows})==len(rows)
    return [dict(row,id=sha(f"{name}/row/{row['id']}".encode()),
                 source_content_sha256=sha(f"{name}/content/{row['id']}".encode()),x=x)
            for row,x in zip(rows,held,strict=True)]


def one_row(name):
    return formal_rows(name,[dict(id=name,source_group=name,label=0)],[features((100,-2))])


def case_report(value):
    claim=value["value_claim"]
    return (value["primary"]["clusters"],*map(int,claim["candidate_value"]),
            *map(int,claim["reference_value"]),*map(int,claim["marginal_value"]),
            *map(int,claim["optimality_bound"]["gap"]),int(claim["optimality_bound"]["exact_on_committed_dataset"]))


class HeldFixedDatasetValueTests(unittest.TestCase):
    def test_full_formal_frozen_bundle_against_actual_locked_train_and_held_inference(self):
        named = training()
        original, training_proof = reference(named)
        canonical = [original[0][3],original[0][4],original[1][4]]
        self.assertEqual(canonical[0],canonical[2])
        self.assertNotEqual(canonical[0],canonical[1])
        cohorts = held_sets()
        packets = [ordinary_packet(view,packed_i64(exact_decode(view)),held)
                   for _,_,held,*_ in cohorts for view in canonical]
        wire_all = b"".join(struct.pack("<I",len(p))+p for p in packets)
        self.assertEqual(sha(ORIGINAL.read_bytes()),PIN)
        with tempfile.TemporaryDirectory(prefix="trnm-held-fixed-value-") as tmp:
            original_stdout=locked_ordinary(Path(tmp),wire_all)
        original_result=list(records(original_stdout,len(packets)))
        self.assertEqual([status for status,_ in original_result],[0]*len(packets))
        formal_cases = [dict(kind="bundle",candidate=json.loads(view),parent=json.loads(canonical[0]),
                             rows=formal_rows(name,rows,held),train=one_row("train"),
                             calibration=one_row("calibration"))
                        for name,rows,held,*_ in cohorts for view in canonical[1:]]
        expected, formal_proof=oracle(formal_cases)
        self.assertEqual(len(expected),8)
        for ix,(item,case) in enumerate(zip(expected,formal_cases,strict=True)):
            report=item["report"]
            self.assertEqual(report["selected_reference"],"current")
            self.assertFalse(report["public_reward_eligible"] or report["ordinary_hepta_entry"] or report["independent_accepted"])
            expected_candidate=original_result[(ix//2)*3+1+(ix%2)][1]
            expected_reference=original_result[(ix//2)*3][1]
            self.assertEqual(report["predictions"],[q[4] for q in struct.iter_unpack("<qqqBB",expected_candidate)])
            self.assertEqual(item["current_predictions"],[q[4] for q in struct.iter_unpack("<qqqBB",expected_reference)])
            self.assertEqual(len(report["predictions"]),len(case["rows"]))
        exact_expected=[case_report(m["report"]) for m in expected]
        self.assertEqual(exact_expected[0],(64,1,1,0,1,1,1,0,1,1))
        self.assertEqual(exact_expected[2],(64,0,1,1,1,-1,1,1,1,0))
        self.assertEqual(exact_expected[4][5:7],(26,69))
        images={}
        traces={}
        for mode in ("direct","selfhost"):
            with (NativeModule(cct.MODULE,backend=mode,byte_exports=("f0",)) as train,
                  NativeModule(READER,backend=mode,byte_exports=("f0",)) as make_ordinary,
                  NativeModule(SOURCE,backend=mode,byte_exports=("f0",)) as forward,
                  NativeModule(BRIDGE,backend=mode,byte_exports=("f0",)) as stitch,
                  NativeModule(paired.SOURCE,backend=mode,byte_exports=("f0",)) as score,
                  NativeModule(MODULE,backend=mode,byte_exports=("f0",)) as value):
                units=(("train",train),("reader",make_ordinary),("ordinary",forward),
                       ("handoff",stitch),("score",score),("value",value))
                images[mode]={k:m.artifact_sha256 for k,m in units}
                reports=[]
                for (_,raw),(_,want,_,_,_) in zip(named,original,strict=True):
                    published=b"\xa3"*(len(want)+5)
                    arena=b"\xc1"*cct.ARENA
                    ret=train.call("f0",[raw,published,arena]).require_returned()
                    self.assertEqual((ret.value,ret.arguments[0],ret.arguments[1]),
                                     (0,raw,want+published[len(want):]))
                    reports.append((ret.arguments[0],ret.arguments[1][:len(want)]))
                traces[mode]=[]
                for j,(_,rows,held,*policy) in enumerate(cohorts):
                    x=invoke(self,make_ordinary,wire(*reports[0],held),len(packets[j*3+1]))
                    y=invoke(self,make_ordinary,wire(*reports[1],held),len(packets[j*3+2]))
                    self.assertEqual((x,y),(packets[j*3+1],packets[j*3+2]))
                    trained,base=(invoke(self,forward,q,26*len(rows)) for q in (x,y))
                    self.assertEqual((trained,base),(original_result[j*3+1][1],original_result[j*3][1]))
                    for k,candidate in enumerate((trained,base)):
                        frame=invoke(self,stitch,placeholder(rows,*policy)+candidate+base,9+104*len(rows))
                        real_score=invoke(self,score,frame,88)
                        result=invoke(self,value,frame,PACK.size)
                        self.assertEqual(result,PACK.pack(*exact_expected[j*2+k]))
                        self.assertEqual(struct.unpack_from("<qQ",real_score,40),PACK.unpack(result)[5:7])
                        traces[mode].append(dict(frame=sha(frame),value=sha(result),paired=sha(real_score)))
        self.assertEqual(traces["direct"],traces["selfhost"])
        receipt=dict(native=images,traces=traces["direct"],original_train=training_proof,
                     original_ordinary=PIN,ordinary_request=sha(wire_all),ordinary_stdout=sha(original_stdout),
                     pinned_formal=formal_proof,values=exact_expected,synthetic_only=True)
        print(json.dumps(receipt,sort_keys=True),flush=True)
        if where := os.getenv("HIA_HELD_FIXED_DATASET_VALUE_PROOF"):
            Path(where).write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")

    def test_exact_values_and_unchanged_loans_for_invalid_held_rows(self):
        def functions(data):
            return {m[1]:m[0] for m in re.finditer(rb"(?ms)^fn (\w+)\(.*?^end\n", data)}
        carry=functions(MODULE.read_bytes())
        scorer=functions(paired.SOURCE.read_bytes())
        shared={n:v for n,v in carry.items() if n.startswith(b"pes_")}
        self.assertEqual(len(shared),11)
        self.assertEqual(shared,{n:scorer[n] for n in shared})
        main=list(paired.matrix())
        picks=[x for x in main if x[0] and all(0<=r["label"]<=2 for r in x[0]) and
               4<=x[3]<=64 and 20<=x[4]<=4096 and isinstance(x[5],bool)]
        picks=picks[:12]+[x for x in picks[12::17] if x[0][0].get("id","") and len(x[0])>=20]
        picks=[x for x in picks if all(r.get("source_group") or r.get("file") for r in x[0])
               and len({r["id"] for r in x[0]})==len(x[0])
               and max(x[1]+x[2])<=2 and all(r.get("source_group")==r.get("file") or
                        "source_group" not in r or "file" not in r for r in x[0])]
        want,_=oracle([dict(kind="value",rows=r,candidate=c,reference=b) for r,c,b,*_ in picks])
        valid=[paired.frame(*row) for row in picks]
        self.assertGreater(len(valid),20)
        good=valid[0]
        dest=b"\x81"*88
        work=b"\x57"*23
        invalid=[(b"",dest,100),(good[:-1],dest,100),(b"NOPE"+good[4:],dest,100),
                 (good,dest[:79],102),(good[:6]+bytes([3])+good[7:],dest,1),
                 (good[:5]+bytes([2])+good[6:],dest,3),
                 (good[:9+96]+bytes([9])+good[9+97:],dest,7),
                 (good[:9+97]+bytes([9])+good[9+98:],dest,10)]
        for mode in ("direct","selfhost"):
            with NativeModule(MODULE,backend=mode,byte_exports=("f0",)) as mod:
                calls=[("f0",[row,dest,work]) for row in valid]+[("f0",[row,out,work]) for row,out,_ in invalid]
                answers=mod.call_many(calls)
                for row,data,answer in zip(valid,want,answers[:len(valid)],strict=True):
                    x=answer.require_returned()
                    self.assertEqual((x.value,x.arguments),(0,[row,PACK.pack(*data)+dest[80:],work]))
                for (row,out,status),answer in zip(invalid,answers[len(valid):],strict=True):
                    x=answer.require_returned()
                    self.assertEqual((x.value,x.arguments),(status,[row,out,work]))
