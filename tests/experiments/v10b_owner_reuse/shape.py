"""Finite packet and delta accounting on this exact, unbranched 16-height fixture."""
import argparse
import json
from pathlib import Path
from statistics import median

from verify import HERE, REPLAY, SQL, check, checked_rows, load_original

WORK=("sql_commit","execution_parent_binding","execute","publish","verify_history")
METRICS=(("record_hits","record_computations"),("packet_hits","packet_computations"),
         ("delta_leaf_hits","delta_leaf_computations"),("decode_exact_hits","decode_original_decodes"),
         ("complete_hits","complete_computations"))


def relation(widths,admit):
    """A fixture identity for finite counts. No assumption of unique attribution to a historical row."""
    result=[]
    prefix=prior=0
    for width in widths:
        result.append([2*prefix+5*prior+admit*width,prefix+2*width])
        prefix+=width
        prior=width
    return result


def prefix_visits(h):
    """Closed form for the sum of the fitted recurrence on a nonempty prefix."""
    check(type(h) is int and h>0,"positive prefix")
    return 3*h*(h-1)//2+11*h-5


def sizes(batch):
    return [49508+201*batch]*10+[49508]*6


def classify(batch,events,observed):
    # Lengths are constant within each class. Two independent equations fix the counts.
    excess=observed-49508*events
    loaded,rem=divmod(excess,201*batch)
    check(rem==0 and 0<=loaded<=events,"two packet sizes")
    return [loaded,events-loaded]


def check_trace(batch,arm,trace):
    pairs=trace["phase"]
    check(arm in (1,3) and len(pairs)==16,"profiled receiver")
    body=relation(sizes(batch),4)
    deltas=[6]*10+[2]*6
    changes=relation(deltas,3)
    counts=relation([1]*16,4)
    cache=[]
    stages={k:0 for k in WORK}
    refs=[0,0]
    hit_bounds=[0,0]
    for i,(admit,activate) in enumerate(pairs):
        h=i+1
        check(admit["execute_calls"]==admit["execution_parent_checked_apply"]==
              admit["execution_parent_active_candidates"]==1 and activate["execute_calls"]==0,
              "authentic execution")
        check(admit["publish_calls"]==1 and activate["publish_calls"]==0,
              "publication with readback")
        check(admit["verify_history_calls"]==2 and activate["verify_history_calls"]==1,
              "history verification")
        check(admit["packet_computations"]==admit["record_computations"]==1
              and admit["delta_leaf_computations"]==deltas[i],"first computations")
        check(admit["decode_original_decodes"]==(7 if i<10 else 0),"observed account decoding")
        check(all(activate[k]==0 for _,k in METRICS),"reuse during activation")
        check(admit["complete_commitment_calls"]==10 and activate["complete_commitment_calls"]==2,
              "complete input checks")
        check(admit["calculations"]==admit["derived_checked_apply"]==1,"root calculation path")
        extra=admit["exact_root_hits"]
        check(extra==int(arm==1 and h%3==0) and admit["complete_computations"]==1+extra,
              "separate complete checks and exact root reuse")
        for j,item in enumerate((admit,activate)):
            visits=item["packet_hits"]+item["packet_computations"]
            check(visits==counts[i][j] and item["packet_bytes_observed"]==body[i][j],"packet relation")
            seen=classify(batch,visits,item["packet_bytes_observed"])
            # The counters report hit count and total input length separately.
            # Assign the miss to the longest or shortest present class for bounds.
            lengths=[z for z,c in zip((49508+201*batch,49508),seen) if c]
            missed=item["packet_computations"]
            check(missed in (0,1),"single new packet at most")
            for k,length in enumerate((max(lengths),min(lengths))):
                hit_bounds[k]+=item["packet_bytes_observed"]-missed*length
            for k in (0,1):
                refs[k]+=seen[k]
            check(item["delta_rows_observed"]==changes[i][j],"delta relation")
            check(item["record_calls"]==((16 if h==1 else 4*h+17) if j==0 else 2*h+4),"record calls")
            for k in WORK:
                stages[k]+=item[(SQL[j] if k=="sql_commit" else k)+"_wall_ns"]
        check(sum(refs)==prefix_visits(h),"prefix visits")
    def total(k):
        return sum(p[k] for row in pairs for p in row)
    for hits,computed in METRICS:
        cache.append([hits,total(hits),total(computed)])
    durations={k:t/trace["receiver"] for k,t in stages.items()}
    packet=total("packet_bytes_observed")
    return dict(input_bytes=sum(sizes(batch)),observed_bytes=packet,
                ratio=round(packet/sum(sizes(batch)),5),loaded_and_empty_visits=refs,
                hit_input_byte_bounds=hit_bounds,
                new_delta_rows=sum(deltas),observed_delta_rows=total("delta_rows_observed"),
                delta_payload=total("delta_payload_bytes_observed"),
                exact_reuse_and_fresh_counts=cache),durations


def previous():
    samples={64:[],256:[]}
    folder=REPLAY/"observations"
    old=load_original(REPLAY)
    meta=json.loads((folder/"receipt.json").read_bytes())
    for i,r in enumerate(meta["runs"]):
        if r["name"]=="candidate" and r["workers"]==8 and r["producer"]=="legacy":
            s=json.loads((folder/f"group-{i//4}.json").read_bytes())[i%4]
            samples[r["batch"]].append(sum(t[5]+t[6] for t in s["rows"]))
    check(old.PIN==old.sha(REPLAY/"pins.json") and all(len(v)==2 for v in samples.values()),"prior reference")
    return samples


def growth(groups):
    # Fix the number of transactions and skip genesis. Each period contains one of each
    # height modulo three to balance the extra complete byte computations.
    def contrast(trace,stage):
        def ns(index):
            return sum(p[stage+"_wall_ns"] for p in trace["phase"][index])
        return [sum(ns(i) for i in indices) for indices in (range(1,4),range(7,10))]
    out={}
    for stage in ("publish","verify_history","admission","activation"):
        values=[contrast(g[a],stage) for g in groups for a in (1,3)]
        factors=[b/a for a,b in values]
        out[stage]=dict(pairs=len(values),later_higher=sum(f>1 for f in factors),
                        median_ratio=round(median(factors),5),
                        early_ms=round(median(a for a,b in values)/1e6,5),
                        late_ms=round(median(b for a,b in values)/1e6,5))
    return out


def compute(folder):
    data,_=checked_rows(folder)
    old=previous()
    samples={}
    time={k:[] for k in WORK}
    process={}
    paired={}
    visit=0
    for batch,groups in data.items():
        paired[str(batch)]=growth(groups)
        history=json.loads((REPLAY/f"observations/history-{batch}.json").read_bytes())
        check([block[6] for block in history["blocks"]]==sizes(batch),"retained packet lengths")
        for g in groups:
            for arm in (1,3):
                row,observed=check_trace(batch,arm,g[arm])
                name=f"{batch}_"+("steady" if arm==1 else "restart")
                check(samples.setdefault(name,row)==row,"same deterministic counters")
                for k,t in observed.items():
                    time[k].append(t)
                visit+=2*len(g[arm]["phase"])
        process[str(batch)]=dict(earlier_receiver_ns=old[batch],
                                 current_receiver_ns=[g[0]["receiver"] for g in groups])
    check(visit==512,"all measured intervals")
    limits={k:dict(min_share=round(min(v),7),max_share=round(max(v),7),
                   median_share=round(median(v),7),maximum_ceiling=round(1/(1-max(v)),7))
            for k,v in time.items()}
    return dict(intervals=visit,per_run=samples,within_history=paired,conditional_bounds=limits,unpaired_reference=process)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    print(json.dumps(compute(parser.parse_args().folder),indent=1,sort_keys=True))
