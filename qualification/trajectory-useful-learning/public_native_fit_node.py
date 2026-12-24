"""One-shot local development processes on public fixtures. No output is delivered."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from public_native_fit import (CLASSES,PROFILE,admission,canonical,expected,fixture,identity,
                                limited,native_id,require,unique)


OFF = ("computed_live","current_owner_authorization_checked","operation_consumed",
       "checkpoint_committed","final_use_granted","model_later_used","tools_executed",
       "external_delivery_verified","consensus_work_admitted","quality_qualified",
       "work_cost_qualified","production_activation")


class Development:
    def __init__(self,binary,workspace):
        self.binary = binary.resolve(strict=True)
        self.workspace = Path(workspace).resolve()
        self.store = self.workspace/"store"
        self.stdout_bytes = 0
        self.start = self.call("status")
        saved = self.start["result"]
        require(saved["tip"]==saved["genesis"] and saved["height"]==saved["events"]==0
                and saved["production_activation"] is False,"unexpected development state")
        self.parent = saved["genesis"]

    def call(self,command,*,request=None,pin=None,claim=None,output=None,deny=None):
        require(command in ("status","cell-prove-reference","cell-verify-historical","cell-verify-live"),
                "unsupported operation")
        require(command!="cell-verify-live" or deny=="CELL_LIVE_START_WINDOW","historical only")
        args = [self.binary,command,"--development","--genesis-time","150","--store",self.store]
        if request is not None:
            args.extend(["--cell-expected",request,"--cell-expected-sha256",pin,"--cell-parent",self.parent])
        if output is not None:
            args.extend(["--output",output])
        if claim is not None:
            args.extend(["--cell-claim",claim])
        result = subprocess.run(args,cwd=self.workspace,stdin=subprocess.DEVNULL,capture_output=True,
                                timeout=90,env={"LANG":"C","PATH":os.defpath})
        if command!="status":
            self.stdout_bytes += len(result.stdout)
        if deny:
            require(result.returncode==2 and not result.stdout and deny.encode() in result.stderr,
                    "expected refusal "+deny)
            return deny
        require(result.returncode==0 and len(result.stdout)<4*1024*1024,"command failed "+command)
        out = json.loads(result.stdout,object_pairs_hook=unique)
        require(out["production_activation"] is False,"unexpected production status")
        return out

    def retain(self,key,request):
        path = self.workspace/("expected-"+key+".json")
        raw = canonical(request)
        with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),"wb") as owner:
            owner.write(raw)
            owner.flush()
            os.fsync(owner.fileno())
        return dict(request=path,pin=identity(raw))

    def run(self,key,record,model,items,repeat):
        request,options = record
        claim_path = self.workspace/("claim-"+key+".json")
        info = self.call("cell-prove-reference",**options,output=claim_path)
        raw = limited(claim_path,4*1024*1024)
        require(info["owner_admission_sha256"]==options["pin"] and info["claim_sha256"]==identity(raw)
                and info["claim_bytes"]==len(raw) and info["consensus_work_admitted"] is False,
                "producer binding")
        claim = json.loads(raw,object_pairs_hook=unique)
        observation = self.call("cell-verify-historical",**options,claim=claim_path)
        if repeat:
            require(observation==self.call("cell-verify-historical",**options,claim=claim_path),
                    "unstable historical replay")
        require(canonical(request)==options["request"].read_bytes()
                and observation["owner_admission_sha256"]==options["pin"]
                and observation["clock_scope"]=="verified-parent-state-unix-seconds","owner pin")
        predictions = check(request,info,claim,observation["result"],model,items)
        return predictions,claim_path,len(raw)


def check(request,info,claim,verified,model,items):
    count = len(items)
    require(verified["contract_id"]==info["contract_id"]==claim["contract_id"]
            and verified["profile"]==PROFILE and verified["computed_historical"] is True
            and verified["native_node_verifier_invoked"] is True and verified["full_cell_replay"] is True
            and verified["full_w1_proofs_verified"]==5 and all(verified[k] is False for k in OFF),
            "scope or verification")
    require(verified["output"]==claim["output"] and claim["after_model"]==request["model"]
            and verified["after_model_artifact"]==native_id(request["model"])
            and verified["after_state"]==claim["after_state"],"model or output moved")
    [source] = [s["outputs"]["rows"] for s in claim["segments"] if s["stage"]=="source-preprocessing"]
    require([s["features"] for s in source]==[item["x"] for item,_ in items],"native features")
    rows,memory = expected(model,items)
    routes,logits,choices = map(list,zip(*rows))
    out = verified["output"]
    require(out["routes"]==routes and out["logits"]==logits and out["predictions"]==choices
            and out["labels"]==[CLASSES[c] for c in choices] and out["training"] is None
            and out["actions"]==["emit"]*count and out["tool_proposals"]==[None]*count,"forward mismatch")
    prior = request["before"]
    result = dict(prior,memory=memory,sequence=prior["sequence"]+1,
                  remaining_steps=prior["remaining_steps"]-count)
    require(verified["after_state"]==result,"state mismatch")
    return choices


def negatives(node,record,model,claim,other):
    request,options = record
    result = {}
    for name,code in (("public_format","CELL_INPUT_SCHEMA"),("wrong_state","CELL_STATE_MODEL_ARTIFACT"),
                      ("wrong_width","CELL_MATRIX_SHAPE_OR_RANGE"),("wrong_label","CELL_INPUT_LABEL")):
        changed = deepcopy(request)
        if name=="public_format":
            changed["model"] = model
        elif name=="wrong_state":
            changed["before"]["model_artifact"] = "ee"*32
        elif name=="wrong_width":
            changed["model"]["base"][1].pop()
        else:
            changed["inputs"][0]["label"] = 3
        bad = node.retain("bad-"+name,changed)
        result[name] = node.call("cell-verify-historical",**bad,claim=claim,deny=code)
    result["bad_pin"] = node.call("cell-verify-historical",**dict(options,pin="ee"*32),
                                  claim=claim,deny="CELL_OWNER_ADMISSION_SHA256")
    result["foreign"] = node.call("cell-verify-historical",**other,claim=claim,
                                  deny="CELL_EXPECTED_CONTRACT")
    result["expired"] = node.call("cell-verify-live",**options,claim=claim,deny="CELL_LIVE_START_WINDOW")
    return result


def execute(binary,model,native,items):
    with TemporaryDirectory(prefix="public-fit-") as scratch:
        node = Development(binary,scratch)
        original = fixture()
        # Freeze every positive request before the first candidate output.
        groups = [[item] for item in items]+[items]
        requests = [admission(original,native,rows) for rows in groups]
        records = [(q,node.retain(str(i),q)) for i,q in enumerate(requests)]
        require(len(set(opt["pin"] for _,opt in records))==len(records),"duplicate request")
        tests = [node.run(str(i),record,model,rows,True)
                 for i,(record,rows) in enumerate(zip(records,groups,strict=True))]
        rejected = negatives(node,records[0],model,tests[0][1],records[1][1])
        require(node.call("status")==node.start,"node changed")
        cold = [r[0][0] for r in tests[:-1]]
        sequence = tests[-1][0]
        right = lambda values: sum(y==item[0]["label"] for y,item in zip(values,items,strict=True))
        return dict(requests=len(groups),proofs_per_check=5,
                    historical_verifications=2*len(groups),repeat_identical=True,
                    inputs_checked=sum(map(len,groups)),integer_trace_matches=sum(map(len,groups)),
                    isolated_correct=right(cold),sequence_correct=right(sequence),
                    changed_with_memory=sum(x!=y for x,y in zip(cold,sequence,strict=True)),
                    request_bytes=sum(len(canonical(q)) for q in requests),
                    claim_bytes=sum(n for _,_,n in tests),negative=rejected,
                    status_unchanged=True,authority=False,execution=False,reward=False,production=False)
