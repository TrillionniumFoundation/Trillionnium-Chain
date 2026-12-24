"""Full public consumer partition. Each independent historical command uses a test owner."""
from collections import Counter
import json
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns,monotonic_ns

import public_native_fit as fit
from public_native_fit import require,identity,canonical
from public_native_fit_node import Development
import public_native_fit_run as first
from evaluation import macro_accuracy
from evaluation_bundle import predict_rows


PLAN = "bf5f28923fa67688e7e4786a0017e7c8cc51c520"
PROTOCOL = "96f1e40cca4195b40cfa4687b8e11db0c67b01b6f06766f354c5ef00549d661f"
STEPS = 12


def material(rows):
    from experiments.model_loop import features
    inventory = json.loads(fit.git("config/portability-inventory-v1.json"))
    owners = {x["path"]+"/src/":x["module"] for x in inventory["packages"]}
    data = {}
    values = []
    for row in rows:
        path = row["file"]
        require(row["split"]=="consumer" and
                [v for prefix,v in owners.items() if path.startswith(prefix)]==[fit.CLASSES[row["label"]]],
                "wrong source owner")
        if path not in data:
            data[path] = fit.recover(path)
        b = data[path][row["id"]]
        require(0<len(b)<=4096 and identity(b)==row["source_content_sha256"],"source unavailable or too large")
        # This check is a diagnostic only. The node receives unchanged UTF-8 bytes.
        require(features(b.decode("utf8"))==features(b.decode("ascii","replace"))==row["x"],
                "different ASCII tokenizer projection")
        values.append((row,b))
    require(len(rows)==430 and len(data)==34,"fixed partition changed")
    return values


def segments(items,size):
    require(type(size) is int and 1<=size<=STEPS,"size exceeds fixture allowance")
    by_file = {}
    for i,(row,_) in enumerate(items):
        by_file.setdefault(row["file"],[]).append(i)
    return [indices[k:k+size] for indices in by_file.values() for k in range(0,len(indices),size)]


def score(rows,prediction):
    counts = []
    for k in range(3):
        here = [i for i,r in enumerate(rows) if r["label"]==k]
        counts.append(dict(rows=len(here),correct=sum(prediction[i]==k for i in here)))
    return dict(classes=counts,correct=sum(m["correct"] for m in counts),
                equal_file_accuracy=str(macro_accuracy(rows,prediction)))


def delta(rows,before,after):
    helped = harmed = other = 0
    for row,a,b in zip(rows,before,after,strict=True):
        if a==b:
            continue
        helped += b==row["label"]
        harmed += a==row["label"]
        other += row["label"] not in (a,b)
    return dict(changed=helped+harmed+other,helped=helped,harmed=harmed,changed_both_wrong=other,
                correct_delta=helped-harmed,
                equal_file_delta=str(macro_accuracy(rows,after)-macro_accuracy(rows,before)))


def stamp():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return process_time_ns(),round((usage.ru_utime+usage.ru_stime)*1e6),monotonic_ns()


def elapsed(before):
    return dict(zip(("driver_cpu_ns","child_cpu_us","wall_ns"),
                    [x-y for x,y in zip(stamp(),before,strict=True)],strict=True))


def evaluate(binary,model,native,items,size):
    groups = segments(items,size)
    start = stamp()
    with TemporaryDirectory(prefix="public-file-eval-") as work:
        runner = Development(binary,work)
        base = fit.fixture()
        require(base["before"]["remaining_steps"]==STEPS,"different fixture")
        scores = [None]*len(items)
        owner_bytes = claim_bytes = 0
        owner_pins = set()
        for i,indices in enumerate(groups):
            group = [items[j] for j in indices]
            require(len({r["file"] for r,b in group})==1,"cross-file memory")
            request = fit.admission(base,native,group)
            require(request["before"]["memory"]==[0]*3,"nonzero initial memory")
            options = runner.retain(str(i),request)
            owner_bytes += len(canonical(request))
            owner_pins.add(options["pin"])
            observed,path,length = runner.run(str(i),(request,options),model,group,False)
            claim_bytes += length
            for j,choice in zip(indices,observed,strict=True):
                require(scores[j] is None,"repeated submission")
                scores[j] = choice
            path.unlink()
            options["request"].unlink()
            if (i+1)%100==0:
                print("completed",i+1,"of",len(groups),"local reference groups",file=sys.stderr,flush=True)
        require(len(owner_pins)==len(groups) and None not in scores and runner.call("status")==runner.start,
                "inconsistent history or state")
        io = dict(owner_bytes=owner_bytes,claim_bytes=claim_bytes,command_stdout_bytes=runner.stdout_bytes,
                  process_input_bytes=2*owner_bytes+claim_bytes,process_output_bytes=claim_bytes+runner.stdout_bytes)
    details = dict(rows=len(items),requests=len(groups),lengths=dict(sorted(Counter(map(len,groups)).items())),
                   history_checks=len(groups),rows_verified=len(items),state_unchanged=True,io=io)
    return scores,owner_pins,details,elapsed(start)


def compare(binary,model,native,items,bundle):
    rows = [r for r,b in items]
    cold,pins,left,t1 = evaluate(binary,model,native,items,1)
    recurrent,again,right,t2 = evaluate(binary,model,native,items,STEPS)
    official = predict_rows(model,rows)
    reference = predict_rows(bundle["controls"][bundle["selected"]],rows)
    require(cold==official,"public model mismatch")
    overlap = len(again & pins)
    require(overlap==right["lengths"].get(1,0),"unexpected repeated observation")
    result = dict(cold=dict(**left,**score(rows,cold)),file_memory=dict(**right,**score(rows,recurrent)),
                  verified_rows_by_mode=len(rows),unavailable=0,feature_mismatch=0,rejected=0,
                  repeated_one_row_requests_across_modes=overlap,
                  cold_vs_formal_matches=len(rows),memory_change=delta(rows,cold,recurrent),
                  reference=score(rows,reference),reference_to_cold=delta(rows,reference,cold),
                  reference_to_memory=delta(rows,reference,recurrent))
    return result,dict(cold=t1,file_memory=t2),(cold,recurrent)


def run(args):
    plan = fit.HERE/"public_native_fit_full_protocol.md"
    require(first.sha(plan)==PROTOCOL,"wrong follow-up protocol")
    sources,builds = first.pins(),first.binaries(args)
    code = first.sha(Path(__file__))
    begin = stamp()
    model,native,rows,training,bundle = first.experiment()
    items = material(rows)
    times = dict(fit_and_prepare=elapsed(begin))
    observations = {}
    previous = None
    for lane in ("historical","current"):
        print("starting",lane,file=sys.stderr,flush=True)
        result,timing,predictions = compare(getattr(args,lane),model,native,items,bundle)
        require(previous is None or predictions==previous,"binary predictions differ")
        observations[lane] = result
        times[lane] = timing
        previous = predictions
    require(first.sha(plan)==PROTOCOL and first.pins()==sources and first.binaries(args)==builds
            and first.sha(Path(__file__))==code,"changed scope")
    report = dict(schema="public-native-full-conditional-replay-v1",plan=PLAN,protocol=PROTOCOL,
                  runner=code,pins=sources,builds=builds,bundle=training["bundle"],
                  artifact=training["artifact"],reference=training["reference"],
                  partition=training["groups"]["consumer"],non_ascii_rows=sum(not b.isascii() for r,b in items),
                  observations=observations,both_version_predictions_identical=True,
                  statistical_authority=False,independent_new_files=0,payment=False,
                  production=False,external_execution=False,authority=False)
    return report,times


if __name__=="__main__":
    parser = first.parser()
    parser.add_argument("--times",required=True,type=Path)
    args = parser.parse_args()
    report,times = run(args)
    with args.times.open("x") as f:
        f.write(json.dumps(times,sort_keys=True,indent=2)+"\n")
    print(json.dumps(report,sort_keys=True,indent=2,allow_nan=False))
