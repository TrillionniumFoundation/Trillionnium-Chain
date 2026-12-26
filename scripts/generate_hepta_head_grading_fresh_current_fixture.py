"""Independent authored current Q24 panel/label fixture; no old retained data."""
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys

Q=1<<24
FAMILY="cell-head-affine-q24-v1"
PAIR="trnm-hepta-cell-head-pair-replay-v1"
SIGNED="trnm-hepta-cell-head-signed-dual-pair-replay-v1"
UNIQUE="trnm-hepta-cell-head-signed-dual-unique-maximum-pair-replay-v1"
SPARSE="witnessed-cell-sparse-activation-q24-v1"
SIGNED_RECIPE="owner-supplied-signed-q24-identity-features-v1"
IDS=["fresh-grade-a","fresh-grade-b"]
CELL="fresh-grade-development-20261225"
W=5
A=list

def raw(x):
    return json.dumps(x,separators=(",",":"),ensure_ascii=True).encode()

def h(b):
    return hashlib.sha256(b).digest()

def u(n):
    return struct.pack(">Q",n)

def i(n):
    return struct.pack(">q",n)

def vec(xs):
    return u(len(xs))+b"".join(i(x) for x in xs)

def encoder(profile,source):
    if profile==PAIR:
        prefix=b"hepta.cell-activation-identity.feature-space.v1\0cell-activation-identity-q24-v1\0"+SPARSE.encode()+b"\0"
    else:
        prefix=b"hepta.cell-head-dual-identity.feature-space.v1\0cell-head-dual-signed-identity-q24-v1\0"+SIGNED_RECIPE.encode()+b"\0"
    return h(prefix+source+struct.pack("<Q",W))

def build_head(profile,source,generation,first_weight,threshold):
    w=[first_weight,0,0,0,0,0,Q,0,0,0,0,0,Q,0,0,0,0,0,0,0]
    bias=[0,0,0,Q//2]
    enc=encoder(profile,source)
    hd=h(b"hepta.neuron.cell-head.v1"+u(len(CELL))+CELL.encode()+u(generation)+enc+u(W)+u(2)+i(threshold)+vec(w)+vec(bias))
    return dict(profile=FAMILY,cell_id=CELL,generation=generation,encoder_digest=A(enc),head_digest=A(hd),input_width=W,action_width=2,weights_q24=w,bias_q24=bias,abstain_threshold_q24=threshold)

def binding(profile,source,head):
    art=A(h(raw(head)))
    gen=head["generation"]
    if profile==PAIR:
        fields=["cell-action-head-affine-q24-toward-zero-v1",SPARSE,art,A(source),W,IDS,CELL,gen,gen,head["encoder_digest"],head["head_digest"],W]
    else:
        fields=["cell-head-dual-owner-identity-feature-binding-v1",SIGNED_RECIPE,art,A(source),W,IDS,CELL,gen,head["encoder_digest"],head["head_digest"],W]
    return A(h(raw(fields)))

def project(profile,head,x):
    toward_zero=lambda n:n//Q if n>=0 else -((-n)//Q)
    scores=[toward_zero(b*Q+sum(head["weights_q24"][j*W+k]*x[k] for k in range(W))) for j,b in enumerate(head["bias_q24"])]
    if scores[3]>head["abstain_threshold_q24"]:return None
    highest=max(scores[:2])
    if profile==UNIQUE and scores[:2].count(highest)!=1:return None
    return IDS[scores[:2].index(highest)]

def fixture(profile,tie=False,abstain=False,include_negative=False):
    src=h(b"new-fresh-grade-v1:"+profile.encode())
    enc=encoder(profile,src)
    context=h(b"trnm-hepta-head-q24-input-context-v1\0"+src+enc+u(W))
    threshold=Q//2-1 if abstain else Q//2
    parent=build_head(profile,src,31,Q,threshold)
    candidate=build_head(profile,src,32,2*Q,threshold)
    rows=[dict(request_id="fresh-future",input_q24=[Q,2*Q if tie else 3*Q//2,3*Q,0,0]),
          dict(request_id="fresh-retention",input_q24=[Q,0,Q,0,0])]
    if include_negative:rows.append(dict(request_id="fresh-retention-negative",input_q24=[-Q,-3*Q,-Q,0,0]))
    contract=dict(profile=profile,parent_sha256=A(h(raw(parent))),candidate_sha256=A(h(raw(candidate))),source_profile_digest=A(src),parent_binding_digest=binding(profile,src,parent),candidate_binding_digest=binding(profile,src,candidate),candidate_ids=IDS,rows=rows)
    pair=dict(pair_contract_sha256=A(h(raw(contract))),parent_sha256=contract["parent_sha256"],candidate_sha256=contract["candidate_sha256"],parent_generation=31,candidate_generation=32,parent_binding_digest=contract["parent_binding_digest"],candidate_binding_digest=contract["candidate_binding_digest"],candidate_ids=IDS,input_context_digest=A(context))
    unique=profile==UNIQUE
    rule="cell-head-action-unique-maximum-or-uncertainty-abstain-v1" if unique else "argmax-lowest-unless-abstain-v1"
    worker_profile="trnm-hepta-head-unique-maximum-panel-input-v1" if unique else "trnm-hepta-head-panel-input-v1"
    grader_profile="trnm-hepta-head-unique-maximum-retained-labels-v1" if unique else "trnm-hepta-head-retained-labels-v1"
    worker=dict(profile=worker_profile,pair_contract_sha256=pair["pair_contract_sha256"],panels=[dict(panel="future",request_ids=[rows[0]["request_id"]]),dict(panel="retention",request_ids=[r["request_id"] for r in rows[1:]])])
    predictions=[];labels=[]
    counts={p:dict(neither=0,parent_only=0,candidate_only=0,both=0) for p in ("future","retention")}
    for j,row in enumerate(rows):
        panel="future" if j==0 else "retention"
        x=row["input_q24"]
        digest=A(h(b"trnm-hepta-head-q24-input-v1\0"+context+vec(x)))
        p=project(profile,parent,x); c=project(profile,candidate,x)
        expected=IDS[1] if tie and j==0 else IDS[0]
        labels.append(dict(panel=panel,request_id=row["request_id"],input_digest=digest,expected_action_id=expected))
        predictions.append(dict(panel=panel,request_id=row["request_id"],input_digest=digest,parent_action_id=p,candidate_action_id=c))
        counts[panel][{(False,False):"neither",(True,False):"parent_only",(False,True):"candidate_only",(True,True):"both"}[p==expected,c==expected]]+=1
    exposure=dict(profile="trnm-hepta-head-known-inputs-v1",input_context_digest=A(context),known_input_digests=sorted(l["input_digest"] for l in labels[1:]))
    plan=dict(profile=grader_profile,worker_request_sha256=A(h(raw(worker))),pair=pair,known_inputs_sha256=A(h(raw(exposure))),action_rule=rule,rows=labels)
    expected=dict(prediction_rows=predictions,identity_rows=[dict(panel=r["panel"],request_id=r["request_id"],input_digest=r["input_digest"]) for r in predictions],future=counts["future"],retention=counts["retention"],future_success_count_delta=counts["future"]["candidate_only"]-counts["future"]["parent_only"],old_parent_successes_preserved=counts["retention"]["both"]>0 and counts["retention"]["parent_only"]==0,unique=unique,action_rule=rule)
    return dict(parent=parent,candidate=candidate,contract=contract,worker=worker,plan=plan,exposure=exposure,expected=expected)

def seal(c,error=None,phase=None):
    body={key:raw(c[key]).hex() for key in ("parent","candidate","contract","worker","plan","exposure")}
    body.update(expected=c["expected"],error=error,phase=phase,worker_sha256=h(raw(c["worker"])).hex(),plan_sha256=h(raw(c["plan"])).hex(),exposure_sha256=h(raw(c["exposure"])).hex())
    return body

positive={"unsigned-gain":fixture(PAIR),"signed-gain":fixture(SIGNED,include_negative=True),"unique-gain":fixture(UNIQUE,include_negative=True),"signed-tie":fixture(SIGNED,tie=True),"unique-tie":fixture(UNIQUE,tie=True),"uncertainty-abstain":fixture(UNIQUE,abstain=True)}
cases={k:seal(v) for k,v in positive.items()}

def negative(name,error,phase,mutate,base="unsigned-gain"):
    c=copy.deepcopy(positive[base]);mutate(c);cases[name]=seal(c,error,phase)

negative("omitted-panel","DENSE_EVAL_PANEL_SCHEDULE","predict",lambda c:c["worker"]["panels"].pop())
negative("unknown-worker-profile","DENSE_EVAL_WORKER_PROFILE","predict",lambda c:c["worker"].update(profile="not-a-grading-profile"))
negative("wrong-namespace","DENSE_EVAL_ACTION_CONTRACT","predict",lambda c:c["worker"].update(profile="trnm-hepta-head-unique-maximum-panel-input-v1"))
negative("worker-row-order","DENSE_EVAL_ROW_ORDER","predict",lambda c:c["worker"]["panels"][0]["request_ids"].__setitem__(0,"not-first"))
def repeated(c):
    c["contract"]["rows"][1]["input_q24"]=c["contract"]["rows"][0]["input_q24"]
    c["worker"]["pair_contract_sha256"]=A(h(raw(c["contract"])))
negative("repeated-effective-input","DENSE_EVAL_REPEATED_EFFECTIVE_INPUT","predict",repeated)
negative("unknown-worker-label-field","unknown field","predict",lambda c:c["worker"].update(labels=["forbidden"]))
negative("label-row-binding","DENSE_EVAL_GRADER_ROW_BINDING","grade",lambda c:c["plan"]["rows"][0].update(request_id="altered"))
negative("unknown-action-label","DENSE_EVAL_LABEL_ACTION","grade",lambda c:c["plan"]["rows"][0].update(expected_action_id="outside-candidates"))
negative("wrong-grader-namespace","DENSE_EVAL_GRADER_PROFILE","grade",lambda c:c["plan"].update(profile="trnm-hepta-head-unique-maximum-retained-labels-v1"))
negative("wrong-pair-identity","DENSE_EVAL_FROZEN_GRADER_IDENTITY","grade",lambda c:c["plan"]["pair"].update(candidate_generation=99))
def exposed(c):
    c["exposure"]["known_input_digests"]=sorted(c["exposure"]["known_input_digests"]+[c["plan"]["rows"][0]["input_digest"]])
    c["plan"]["known_inputs_sha256"]=A(h(raw(c["exposure"])))
negative("known-future-input","DENSE_EVAL_KNOWN_FUTURE_INPUT","grade",exposed)
def duplicated(c):
    c["exposure"]["known_input_digests"].append(c["exposure"]["known_input_digests"][0])
    c["plan"]["known_inputs_sha256"]=A(h(raw(c["exposure"])))
negative("duplicate-exposure","DENSE_EVAL_EXPOSURE_SET","grade",duplicated)
def wrong_context(c):
    c["exposure"]["input_context_digest"]=A(h(b"unrelated-context"))
    c["plan"]["known_inputs_sha256"]=A(h(raw(c["exposure"])))
negative("wrong-exposure-context","DENSE_EVAL_FROZEN_GRADER_IDENTITY","grade",wrong_context)
path=Path(sys.argv[1])
with path.open("xb") as f:f.write(raw(dict(schema="trnm-fresh-authored-head-grading-controls-v1",cases=cases)))
print("fresh grading fixture:",len(positive),"positive",len(cases)-len(positive),"negative cases")
