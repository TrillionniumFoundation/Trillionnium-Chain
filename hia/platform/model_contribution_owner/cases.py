"""Actual complete-View histories; all expected result bytes come from Rust."""
from __future__ import annotations
import copy
from hia.platform.execution_state.cases import History
from hia.platform.model_evidence_admission_owner.cases import (
    evidence_producer_inputs,evidence_histories,canonical_bytes,
    histories,candidate_histories,admission_histories,genesis_input,producer_inputs)
from .authoring.layouts import DEVELOPMENT_ROSTER

MAX=(1<<64)-1

def contribution_histories(materials,legacy):
    result=[]
    def finish(h,coverage):
        case=h.finish();case["schema"]="trnm.model-contribution-history.v1"
        case["coverage"]=coverage;result.append(case)
    def scenario(name,row,state=None,status=0,*,height=None,payload=None,limits=None,
                 overlay=None,pre_scan=False,repeat=None):
        state=copy.deepcopy(row["state"] if state is None else state)
        data=bytes.fromhex(row["context_hex"]+row["witness_hex"]) if payload is None else payload
        height=row["height"] if height is None else height
        h=History("complete-"+name);h.state("s",state);h.step("view.new",a="s",label="view")
        if pre_scan:
            h.step("view.scan",a="view",key="evaluation-disqualified:",label="detached")
            h.step("state.clear",a="detached")
        for key,value in (overlay or {}).items():
            v=h.value(value);h.step("view.put",a="view",b=v,key=key)
        h.step("contribution.stage",a="view",data=data,arg=height,
               expect={"status":status,**({"data_hex":""} if status else {})})
        if limits is not None:h.steps[-1]["limits"]=list(limits)
        if repeat is not None:
            h.step("contribution.stage",a="view",data=data,arg=height,
                   expect={"status":repeat,"data_hex":""})
            if limits is not None:h.steps[-1]["limits"]=list(limits)
        h.export("s",state)
        if len(data)>=362:
            key="contribution:"+data[330:362].hex()
            # Observe the actual final key after success or a late refusal.
            h.step("view.get",a="view",key=key,label="final",
                   expect={"result_nonzero":status==0})
            if status==0:h.step("value.export",a="final")
        h.step("patch.take",a="view",label="patch");h.step("patch.export",a="patch")
        h.step("patch.current",a="patch",b="s",expect={"result":1})
        h.step("patch.apply",a="patch",b="s");h.step("state.export",a="s")
        finish(h,["complete-original-tag24-body","same-owner-view","full-prefix-and-point-observations"])
    first=materials[0]
    # A first-ever model dispatch clears the zeroed owner header after the
    # adapter copied fixed templates. With no live object it must refuse before
    # any Value helper. The next model dispatch must restore the fixed table.
    h=History("complete-first-model-before-state")
    data=bytes.fromhex(first["context_hex"]+first["witness_hex"])
    h.step("contribution.stage",data=data,arg=first["height"],
           expect={"status":65,"data_hex":"","live_objects":0})
    h.state("s",first["state"]);h.step("view.new",a="s",label="view")
    h.step("contribution.stage",a="view",data=data,arg=first["height"])
    h.step("view.get",a="view",key="contribution:"+data[330:362].hex(),
           label="final",expect={"result_nonzero":True})
    h.step("value.export",a="final");h.export("s",first["state"])
    h.step("patch.take",a="view",label="patch");h.step("patch.export",a="patch")
    h.step("patch.current",a="patch",b="s",expect={"result":1})
    h.step("patch.apply",a="patch",b="s");h.step("state.export",a="s")
    finish(h,["first-model-header-initialization","fixed-template-lifetime","complete-final-write"])
    for row in materials:
        scenario(row["name"],row,repeat=1105)
    representatives={}
    for row in materials:
        author=bytes.fromhex(row["context_hex"])[96:128].hex()
        representatives.setdefault(author,row)
    if set(representatives)!=set(DEVELOPMENT_ROSTER):
        raise ValueError("Actual original materials do not cover all development authors")
    for author,row in sorted(representatives.items()):
        for mask in range(16):
            state=copy.deepcopy(row["state"])
            excluded=[key for index,key in enumerate(DEVELOPMENT_ROSTER) if mask&(1<<index)]
            for index,key in enumerate(excluded):
                state["evaluation-disqualified:"+key]=[None,False,0,{}][index%4]
            disqualified=len([key for key in excluded if key!=author])
            status=0 if disqualified<=1 else 1301
            scenario("roster-mask-"+str(DEVELOPMENT_ROSTER.index(author))+"-"+str(mask),
                     row,state,status,repeat=1105 if status==0 else 1045)
    for delta in (0,15,16,31,47,56,127):
        scenario("candidate-period-"+str(delta),first,height=first["height"]+delta,
                 status=0 if delta<=15 else 1300)
    maxrow=next(row for row in materials if row["name"]=="evidence-height-max")
    for delta in (0,15,16,127):
        scenario("last-u64-round-"+str(delta),maxrow,height=maxrow["height"]+delta,
                 status=0 if delta<=15 else 1300)
    author=bytes.fromhex(first["context_hex"])[96:128].hex()
    others=[key for key in DEVELOPMENT_ROSTER if key!=author]
    bad_roster={**first["state"],**{"evaluation-disqualified:"+key:None for key in others}}
    scenario("phase-before-roster",first,bad_roster,1300,height=first["height"]+16,repeat=1045)
    weird={
        "evaluation-disqualified:":None,
        "evaluation-disqualified:x":False,
        "evaluation-disqualified:"+others[0].upper():{},
        "evaluation-disqualified:"+others[0]+"x":[],
        "evaluation-disqualified:lambda-\u03bb":0.5,
        "evaluation-disqualified;"+others[1]:True,
        "evaluation-disqualified":1,
        "evaluation-disqualified:"+author:{"ignored":True},
        "evaluation-disqualified:"+others[0]:{"anything":[None,False,-1,1.25,"\u03bb\n\\\""]},
    }
    scenario("complete-arbitrary-exclusion-prefix",first,{**first["state"],**weird})
    scenario("first-prefix-snapshot-reused",first,{**first["state"],**weird},pre_scan=True)
    scenario("view-overlay-first-exclusion",first,overlay={"evaluation-disqualified:"+others[0]:False})
    scenario("view-overlay-second-exclusion-refusal",first,
             {**first["state"],"evaluation-disqualified:"+others[0]:None},1301,
             overlay={"evaluation-disqualified:"+others[1]:[]},pre_scan=True)
    scenario("large-opaque-exclusion-value",first,
             {**first["state"],"evaluation-disqualified:not-a-roster-key":{"opaque":"lambda-"*6000}})
    # Verify current/patch checks use the complete prefix, including irrelevant
    # suffixes and values that have no voting authority.
    for mutation in ("inside-add","inside-value","outside"):
        state={**first["state"],"evaluation-disqualified:opaque":None}
        h=History("complete-prefix-conflict-"+mutation);h.state("s",state)
        h.step("state.clone",a="s",label="current");h.step("view.new",a="s",label="view")
        h.step("contribution.stage",a="view",
               data=bytes.fromhex(first["context_hex"]+first["witness_hex"]),arg=first["height"])
        h.step("patch.take",a="view",label="patch");h.step("patch.export",a="patch")
        key="evaluation-disqualified:"+("opaque" if mutation=="inside-value" else "new")
        if mutation=="outside":key="outside-evaluation-prefix"
        h.put("current",key,False)
        h.step("patch.current",a="patch",b="current",expect={"result":int(mutation=="outside")})
        finish(h,["complete-prefix-conflict-validation","irrelevant-exclusion-value-observed"])
    # Late errors must retain the original earlier model/evidence/quota writes.
    # Early candidate guards must still precede exclusion scanning and freezing.
    for label,limits,status in (
        ("history-zero",(0,16,64),1103),("active-zero",(16,0,64),1104),
        ("history-zero-before-active",(0,0,64),1103)):
        scenario(label,first,bad_roster,status,limits=limits,height=first["height"]+16)
    scenario("missing-current-before-phase",first,
             {k:v for k,v in bad_roster.items() if k!="model:current"},1101,height=first["height"]+16)
    for label,value,status in (
        ("bad-quota",{"intakes":False},1200),
        ("exhausted-quota",{"intakes":4},1203)):
        scenario(label+"-before-freeze",first,{**bad_roster,first["source_key"]:value},
                 status,height=first["height"]+16)
    scenario("duplicate-evidence-before-freeze",first,{**bad_roster,first["evidence_key"]:None},
             1204,height=first["height"]+16)
    selected=next(row for row in legacy if row["name"]=="zero-base")
    scenario("unknown-source-before-freeze",first,
             {**selected["state"],**first["control_state"]},1202,
             payload=bytes.fromhex(selected["context_hex"]+selected["witness_hex"]))
    positive=[row for row in materials if row["name"].startswith("evidence-positive-gain-")]
    if len(positive)!=5:raise ValueError("Five actual positive producer materials required")
    h=History("complete-shared-source-four-final-contributions")
    h.state("s",positive[0]["state"]);h.step("view.new",a="s",label="view")
    for index,row in enumerate(positive):
        h.step("contribution.stage",a="view",data=bytes.fromhex(row["context_hex"]+row["witness_hex"]),
               arg=row["height"],expect={"status":0 if index<4 else 1203})
        key="contribution:"+bytes.fromhex(row["witness_hex"])[170:202].hex()
        h.step("view.get",a="view",key=key,label="final"+str(index),expect={"result_nonzero":index<4})
        if index<4:h.step("value.export",a="final"+str(index))
    h.export("s",positive[0]["state"]);h.step("patch.take",a="view",label="patch")
    h.step("patch.export",a="patch");h.step("patch.current",a="patch",b="s",expect={"result":1})
    h.step("patch.apply",a="patch",b="s");h.step("state.export",a="s")
    finish(h,["actual-positive-score","same-source-quota","sequential-final-contributions"])
    # The new entry is explicitly a real View operation. Direct State and Value
    # handles are local domain refusals, including a State with a live borrower.
    data=bytes.fromhex(first["context_hex"]+first["witness_hex"])
    for kind in ("state","borrowed-state","value","stale"):
        h=History("complete-local-domain-"+kind);h.state("s",{})
        target="s"
        if kind=="borrowed-state":h.step("view.new",a="s",label="view")
        if kind=="value":target=h.value(None)
        if kind=="stale":h.step("state.drop",a="s")
        h.step("contribution.stage",a=target,data=data,arg=first["height"],
               expect={"status":65 if kind=="stale" else 68,"data_hex":""})
        finish(h,["explicit-view-only-domain"])
    for size in (0,1,159,160,161,241,301,1969):
        h=History("complete-local-frame-"+str(size));h.state("s",{});h.step("view.new",a="s",label="view")
        h.step("contribution.stage",a="view",data=bytes(size),
               expect={"status":64 if size<160 or size>1968 else 1100,"data_hex":""})
        h.step("patch.take",a="view",label="patch");h.step("patch.export",a="patch")
        finish(h,["frame-before-original-decode","refused-view-observations"])
    return result

def private_freeze_inputs(materials):
    """Ordinary source states; Rust executes both actual original boundaries."""
    result=[];representatives={}
    def add(row,name,mask,delta=0):
        result.append({"name":"private-freeze-"+name,
            "context_hex":row["context_hex"],"witness_hex":row["witness_hex"],
            "height":row["height"]+delta,"state":row["state"],
            "exclusions":{key:None for index,key in enumerate(DEVELOPMENT_ROSTER) if mask&(1<<index)}})
    for row in materials:
        add(row,row["name"],0)
        representatives.setdefault(bytes.fromhex(row["context_hex"])[96:128].hex(),row)
    if set(representatives)!=set(DEVELOPMENT_ROSTER):
        raise ValueError("Private original probes miss a development author")
    for index,(_,row) in enumerate(sorted(representatives.items())):
        for mask in range(1,16):add(row,"author-"+str(index)+"-mask-"+str(mask),mask)
    maxrow=next(row for row in materials if row["name"]=="evidence-height-max")
    for row in (materials[0],maxrow):
        for delta in (15,16,127):add(row,row["name"]+"-phase-"+str(delta),15,delta)
    if len(result)!=92:raise ValueError("Complete private freeze probe inventory differs")
    return result
