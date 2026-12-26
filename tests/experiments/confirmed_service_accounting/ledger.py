"""Read retained public evidence and count only same-history joins."""
from collections import Counter
from hashlib import sha512
from itertools import product
import json
import sys

from evidence import BASE, HERE, SNAPSHOT, STUDIES, check, compact, digest, render

VECTOR="../../formal/pon-nakamoto-v1/vectors/model-evolution-v5.json"


class Reader:
    def __init__(self):
        self.files={}

    def data(self,name):
        path=(BASE/name).resolve()
        relative=path.relative_to(BASE.parents[1]).as_posix()
        raw=path.read_bytes()
        check(self.files.setdefault(relative,digest(raw))==digest(raw),"source changed")
        return raw

    def __call__(self,name):
        return json.loads(self.data(name))


def release_key(source,parent,release,artifact,image):
    return (source["network"],source["genesis"],parent,release,artifact,image)


def receipt(key,tx,observations):
    """A sampled observation certificate. The same tx may appear on several branches."""
    first=observations[0][0]
    check(first in (56,184) and len(observations)==3,"V5 samples")
    for row,offset in zip(observations,(0,5,6),strict=True):
        h,tip,generation,depth,work,needed,ok=row
        check((h,generation,depth,work,needed)==(first+offset,h,offset,2*offset,12)
              and ok is (depth>=6 and work>=needed) and tip,"observed depth and work")
    return (key,tx,first,observations[0][1],observations[-1][0],observations[-1][1])


def local_rates(read,runs,clock):
    mixed=clock=="replay_ns"
    folder=("model_mixed_load" if mixed else "model_chain_replay")+"/observations/"
    receipts=read(folder+"receipts.json")["runs"]
    second=[]
    for i,r in enumerate(runs,1):
        seq=r["trial"] if mixed else i
        line=receipts[seq-1]
        timer=read(f"{folder}run-{seq}.json")
        check(line["trial"]==seq and line["exit"]==line["stderr_bytes"]==0
              and r["producer"]==timer["producer"]==line["producer" if mixed else "owner"]
              and r["process_ns"]==line["process_ns" if mixed else "process_wall_ns"]
              and r[clock]==timer["replay_ns" if mixed else "elapsed_ns"],"timer evidence")
        a,b=timer["samples_ns"][:2]
        check([a[0],b[0]]==[62,190] and 0<a[1]<b[1]<r[clock]<=r["process_ns"],"second interval")
        if mixed:
            check(line["load"]==r["load"] and b[1]-a[1]==r["between_reopens_ns"],"matched load")
        second.append(b[1]-a[1])
    check(len(runs)==4 and Counter(r["producer"] for r in runs)=={"legacy":2,"authenticated_v1":2},
          "two producer orders")
    out={"second_release_interval_ns":second}
    for field in (clock,"process_ns"):
        values=[r[field] for r in runs]
        check(min(values)>0,"duration")
        out[field]=values
        out[field+"_two_confirmed_per_second_range"]=[round(2e9/t,9) for t in (max(values),min(values))]
    return out


def materialized(read,pins,receipts):
    path="cell_v5_materialization/records/"
    meta=read(path+"metadata.json")
    check(meta["pins"]==digest(compact(pins)) and meta["history"]==digest(read.data(
          "model_chain_replay/observations/history.json")) and meta["vector"]==digest(read.data(VECTOR)),
          "full source history and vector")
    by_package={}
    for p in pins:
        a=p["anchor"]
        candidates=[b for b in receipts if
            (b[0][0],*b[0][2:],*b[1:])==tuple(a[k] for k in
            ("network","parent","release","artifact","digest","tx","included","block","confirmed","observed"))]
        check(len(candidates)==1 and p["tcv1"] not in by_package,"unambiguous packaging prefix")
        by_package[p["tcv1"]]=(candidates[0],p)
    matches=Counter()
    packages=Counter()
    delivered=other_generation=0
    for n in (1,2):
        name=f"cycle-{n}.json"
        raw=read.data(path+name)
        check(digest(raw)==meta["records"][name],"cycle")
        for event in json.loads(raw):
            delivered+=1
            for rec in [event["receipt"],*event["reads"]]:
                item=rec["loaded"]
                b,p=by_package[item["version"]]
                image=item["result"]
                sequence,_,active,*_=item["cpv4"]
                check((item["release"],image["artifact"],image["digest"])==b[0][3:]
                      and item["content"]==p["tcv2"] and sequence==p["anchor"]["n"] and active==1,
                      "materialized release")
                matches[b]+=1
                packages[item["version"]]+=1
                other_generation+=sequence!=event["n"]
    check(len(matches)==2 and len(packages)==4,"materialization coverage")
    return dict(initial_reads=delivered,rereads=matches.total()-delivered,
                other_generation_in_outer_request=other_generation,packaging_ids=len(packages),
                exact_read_receipt_pairs=matches.total(),
                pairs_if_joined_by_release_alone=sum(count*sum(c[0][3]==b[0][3] for c in receipts)
                                                     for b,count in matches.items()),
                exact_receipts_covered=len(matches),
                branch_receipts_without_linked_read=len(receipts)-len(matches)),matches


def continuous(read,pins):
    vector=read(VECTOR)
    base=read("model_chain_replay/observations/history.json")
    orig=read("model_chain_replay/summary.json")
    mixed=read("model_mixed_load/summary.json")
    rates={"continuous":local_rates(read,orig["runs"],"total_ns")}
    receipts=Counter()
    details=[]
    candidate_ids=set()
    origins=set()
    for load in (None,0,1,8):
        h=base if load is None else read(f"model_mixed_load/observations/history-{load}.json")
        blocks=[b[0] for b in h["blocks"]]
        check(h["network"]==base["network"] and h["genesis"]==base["genesis"]
              and h["tip"]==blocks[-1],"shared development origin")
        if load is None:
            check(len(blocks)==318 and len(h["rounds"])==3,"full duration")
            runs=orig["runs"]
        else:
            check(len(blocks)==190 and h["load"]==load and len(h["rounds"])==2,"mixed duration")
            if load==0:
                check(h["blocks"]==base["blocks"][:190] and h["rounds"]==base["rounds"][:2],"same prefix")
            runs=[r for r in mixed["runs"] if r["load"]==load]
            inc,confirmed,_=h["audit"]
            rates[str(load)]=dict(local_rates(read,runs,"replay_ns"),included_transfers=inc,
                                  confirmed_transfers=confirmed,confirmed_releases=2)
        for i,r in enumerate(h["rounds"]):
            pos=128*i
            v=vector[("first","second","neutral")[i]]
            events=r["events"]
            old,new,score,_=r["evidence"]
            check(r["contribution"]==v["contribution"] and score==v["score"] and v["correct"]==new,
                  "evaluation vector")
            check([e[0]-pos for e in events]==([1,16,32,56] if i<2 else [1,16,32]),"intake and events")
            for row,off in zip(r["closure"],(48,54,62),strict=True):
                j,tip,prefix,_,origin,ok,points=row
                check(j==pos+off and tip==blocks[j-1] and origin==blocks[pos+47] and points==score
                      and prefix==j-6 and ok is (off>=54),"closed evaluation")
            if load is None:
                details.append(dict(signed_intake=pos+1,closure_confirmed=pos+54,
                                    exposed_25_correct=[old,new],score=score,refusal=r["refusal"],
                                    publication_requested=pos+56,publication_heights=[]))
            obs=r["release_observations"]
            if i==2:
                check(not obs and score==0 and old==new and r["refusal"]=="PUBLIC_EVAL_ADOPTION"
                      and r["current"]==r["parent"]==vector["second"]["release"],"neutral")
                continue
            check(score>0 and new>old and r["current"]==v["release"] and r["refusal"] is None
                  and all(o[1]==blocks[o[0]-1] for o in obs),"release branch")
            key=release_key(h,r["parent"],v["release"],v["artifact"],digest(bytes.fromhex(v["model"])))
            b=receipt(key,events[-1][1][0],obs)
            check(b[2]==events[-1][0],"transaction inclusion")
            receipts[b]+=len(runs)
            candidate_ids.add(events[0][1][0])
            origins.add((events[0][1][0],blocks[pos]))
            if load is None:
                details[-1]["publication_heights"]=[b[2],b[4]]
    published={b for b in receipts if b[3]==base["blocks"][b[2]-1][0] and b[-1]==base["blocks"][b[4]-1][0]}
    loads,matches=materialized(read,pins,receipts)
    check(published==set(matches),"all linked reads belong to the original history")
    return dict(history=dict(pre_intake_submissions=None,events=details,blocks=318,
                             empty=318-sum(len(r["events"]) for r in base["rounds"]),
                             included_signed_candidates=len(details),confirmed_closures=len(details),
                             included_releases=sum(bool(t["publication_heights"]) for t in details),
                             confirmed_releases=len(published),
                             linked_local_compositions=len(matches),independent_quality=None),
                prefixes=dict(confirmed_release_slots=receipts.total(),distinct_branch_receipts=len(receipts),
                              distinct_release_models=len({b[0] for b in receipts}),
                              distinct_release_tx=len({b[1] for b in receipts}),
                              distinct_first_two_intake_tx=len(candidate_ids),intake_tx_block_pairs=len(origins),
                              per_branch=[dict(receipt=b,slots=receipts[b],linked_reads=matches.get(b))
                                          for b in sorted(receipts)]),
                materialization=loads,
                logical_scenarios=[dict(height=h,seconds=h*10,observed_releases=2,
                                       ratio=round(2/(10*h),10)) for h in (190,318)],
                between_confirmations_seconds=(details[1]["publication_heights"][1]-
                                              details[0]["publication_heights"][1])*10,
                process_samples=rates)


def controls(read,children):
    """Post hoc cross-tabulation on identical panel IDs. Keep the original decisions separate."""
    t=read("model_transfer_panel/summary.json")
    e=read("model_invariant_edit/measurements.json")
    m=read("model_margin_edit/counts.json")
    j=read("model_joint_constraints/arithmetic.json")
    check({a["identity"] for a in children.values()}==set(children),"canonical children")
    fixed={children["replay" if n=="continue" else n]["release"]:v["pass_panel"]
           for n,v in t["decisions"].items()}
    check(not any(fixed.values()) and len(fixed)==3,"unchanged original study")
    panels=[]
    for label,ref in zip(("first","second","third"),j["panels"],strict=True):
        panel=m["panels"][label]
        prior=m["old_comparisons"][label]
        pid=ref["panel"]
        check(pid==panel["panel_sha256"] and ref["rows"]==2304,"paired panel")
        if label!="third":
            check(e[label]["panel_digest"]==pid,"coefficient edit panel")
        if label=="first":
            check(pid==t["panel"]["sha256"],"fixed panel")
        correct={n:sum(a[0] for a in v) for n,v in panel["controls_and_models"].items()}
        joint=ref["correct_wins_losses"]
        check(correct["parent"]==joint["parent"][0] and correct["literal"]==joint["dictionary"][0]==2304,
              "identical comparator ceiling")
        check(prior["continue"]==prior["replay"],"identical child outcomes")
        correct["joint"]=joint["joint"][0]
        check(correct["joint"]==2304,"complete coverage for joint")
        ceiling={n:correct[n] for n in sorted(children)}
        for name,item in prior.items():
            check(item["difference_vs_rule"]==correct[name]-2304,"reported difference")
        panels.append(dict(panel=pid,correct=ceiling,dictionary=2304,
                           ties=sorted(n for n,count in ceiling.items() if count==2304),
                           strict_wins=sorted(n for n,count in ceiling.items() if count>2304)))
    return dict(original_procedures=len(t["decisions"]),original_distinct_children=len(fixed),
                original_passes=sum(fixed.values()),retrospective=panels,
                all_three_ties=sorted(set.intersection(*(set(p["ties"]) for p in panels))))


def grant_status(grants,now):
    current=[g for g in grants if g[1]<=now]
    if not current:
        return None,"lifetime"
    revision,start,end,withdrawn,*_=current[-1]
    return revision,("lifetime" if now>=end else "withdrawn" if withdrawn else "current")


def local_child(read,pins,rounds,screen):
    for p in pins:
        a=p["anchor"]
        branch,item=rounds[a["name"]]
        check(branch[0]==release_key(a,a["parent"],a["release"],a["artifact"],a["digest"])
              and (a["tx"],a["observed"])==(branch[1],branch[-1]) and a["candidate"]==item["candidate"]
              and sha512(compact(item)).hexdigest()==a["observation"]
              and sha512(compact(item["evidence"])).hexdigest()==a["evaluation"],"bound child or parent")
    check([a["anchor"]["name"] for a in pins]==["parent","joint"],"original slots")
    deliveries=Counter()
    loaded=set()
    grants=set()
    for folder in ("records","repeat"):
        data=read(f"cell_joint_admission/{folder}/delivery.json")
        selected=None
        for now,slot,op,revision,entry in data["log"]:
            issuance=data["grants"][slot]
            check(grant_status(issuance,now)==(revision,entry["status"]),"grant interval")
            if op=="read":
                check(selected==slot,"current application selection")
            if entry["status"]!="current":
                check(entry["value"] is None,"no delivered body")
                if slot:
                    deliveries[entry["status"]]+=1
                continue
            if op=="decide":
                selected=slot
            if slot:
                value=entry["value"] if op=="read" else entry["value"][2]
                check(all(value[k]==screen["joint"][k] for k in ("correct","grade")),"child answer")
                deliveries[op]+=1
                grants.add(issuance[revision-1][-1])
                if op=="read":
                    loaded.add(rounds["joint"][0])
        check(selected==0,"parent restored")
    return dict(child_decisions=deliveries["decide"],child_reads=deliveries["read"],
                expired_attempts=deliveries["lifetime"],withdrawn_attempts=deliveries["withdrawn"],
                distinct_successful_child_grants=len(grants),ever_read_children=len(loaded),
                selected_child_at_trace_end=False)


def alternatives(read,pins):
    sc=read("cell_joint_admission/records/screen.json")
    sc2=read("cell_joint_admission/repeat/screen.json")
    screen=sc["matrix"]
    check(screen==sc2["matrix"] and sc["eligible"]==sc2["eligible"],"repeat screening")
    branches=Counter()
    rounds={}
    children={}
    for name,row in screen.items():
        if row["role"]!="child":
            continue
        ident=row["identity"]
        projection={k:v for k,v in row.items() if k!="receipts"}
        check(children.setdefault(ident,projection)==projection,"alias outcomes")
        check(sorted(s[2] for s in row["receipts"])==["authenticated_v1","legacy"],"producer order")
        for study,i,producer,stamp in row["receipts"]:
            raw=read.data(f"model_{study}/observations/trial-{i}.json")
            x=json.loads(raw)
            check(stamp==digest(raw) and x["producer"]==producer and x["strategy"]==name,"trial identity")
            first,last=x["rounds"]
            check(first["start_tip"]==x["genesis"] and first["end_tip"]==last["start_tip"]
                  and last["end_tip"]==row["observed"] and first["release"]==last["parent"],"history")
            for tag,item in (("parent",first),(ident,last)):
                cell=screen[tag]
                check(all(item[k]==cell[k] for k in ("release","candidate","artifact","parent"))
                      and item["transaction"]==cell["tx"] and item["closure"][-2] is True
                      and cell["score"]==item["closure"][-1]==item["evidence"][4]>0,"qualified release")
                key=release_key(x,item["parent"],item["release"],item["artifact"],cell["digest"])
                b=receipt(key,item["transaction"],item["observations"])
                check(b[-1]==cell["observed"] and rounds.setdefault(tag,(b,item))==(b,item),
                      "identical observations")
                branches[b]+=1
    check(len(children)==len({x["digest"] for x in children.values()})==6 and len(branches)==7,
          "shared release and six alternatives")
    details={}
    eligible={"189":[],"190":[]}
    for name,c in sorted(children.items()):
        b,item=rounds[name]
        h,a,w=c["correct"]
        good=all(g[3]>=1 for g in c["grade"]) and (a,w)==(18,18)
        check(good==c["quality"] and item["evidence"][1:3]==[screen["parent"]["correct"][2],w],
              "same exposed evaluation")
        for o in item["observations"][1:]:
            if good and o[-1]:
                eligible[str(o[0])].append(name)
        details[name]=dict(receipt=b,repetitions=branches[b],history_A_B=c["correct"],
                           historical_gain=h>screen["parent"]["correct"][0],retained_A=a==18,
                           improved_B=w>screen["parent"]["correct"][2],local_gate=good)
    check(eligible==sc["eligible"]=={"189":[],"190":["joint"]},"observed local eligibility")
    rates=controls(read,children)
    hh={n for n,c in details.items() if c["historical_gain"]}
    aa={n for n,c in details.items() if c["retained_A"]}
    tt=set(rates["all_three_ties"])
    return dict(procedures=sum(r["role"]=="child" for r in screen.values()),
                raw_confirmed_slots=branches.total(),unique_branch_receipts=len(branches),
                shared_parent_receipt=rounds["parent"][0],alternatives=details,
                exposed_B_gain=sum(c["improved_B"] for c in details.values()),
                retained_A=sorted(aa),historical_gain=sorted(hh),both=sorted(aa & hh),
                both_and_tied_dictionary_all_three=sorted(aa & hh & tt),local_gate_by_height=eligible,
                quality_comparisons=rates,local_readback=local_child(read,pins,rounds,screen))


def payments(read,bindings):
    prefix="cell_service_payment/"
    summary=read(prefix+"summary.json")
    versions=set()
    history=set()
    txs=set()
    credits=set()
    blocks=set()
    final=set()
    observed=held=rereads=0
    for i in range(1,41):
        row=read(prefix+f"records/case-{i:02d}.json")
        f,s,again=row["funding"],row["service"],row["reopened"]
        version=f["commitment"]
        versions.add(version)
        check(len(f["transactions"])==len(s["rows"])==4 and version==s["rows"][-1][1],"service claims")
        p=s["settlement"]
        if row["gap"]:
            check(p is None and again is None and row["gap"] not in s["reads"],"unknown service")
            held+=1
            continue
        check(s["reads"]==list(range(7,16)) and p["payments"]==again["payments"]
              and p["journal"]==again["journal"],"reopened ledger")
        rereads+=len(again["payments"])
        obs=p["steps"][-1]["observation"]
        check(obs["height"]==21+8//row["width"] and len(p["ids"])==len(obs["items"])==8,
              "scheduled payment window")
        journal=p["journal"]
        check(all(journal[k] is False for k in ("authorizes_native_payment","current_branch_payment_finality",
                  "production_activation","physical_capacity_verified_by_this_adapter")),"payment scope")
        for k,(task,claim,credit,account) in enumerate(zip(f["transactions"],s["rows"],p["payments"],
                                                           journal["budgets"],strict=True)):
            tx,amount,height,tip=credit
            accept,block=p["ids"][2*k+1]
            position=obs["items"][2*k+1]
            check(tx==accept and obs["tip"]==tip and obs["height"]==height and position[-1] is True
                  and block==p["steps"][position[0]-16]["observation"]["tip"]
                  and account["source"]=="task:"+task[0]
                  and account["historically_observed_beneficiary_credit"]==amount==claim[2],"confirmed credit")
            observed+=1
            identity=(row["backend"],version,task[0],claim[0],claim[1],amount,tx)
            history.add((identity,block,height,tip))
            credits.add(identity)
            txs.add(tx)
            blocks.add(block)
            final.add(tip)
    check(summary["confirmed_payments"]==observed==rereads==summary["payments_reread"],"payment slots")
    package_ids={p[f] for p in bindings["paired"]+bindings["continuous"] for f in ("tcv1","tcv2","root")}
    check(versions.isdisjoint(package_ids),"separate demo commitments")
    return dict(cases=40,held_unknown=held,complete=40-held,claims_per_complete=4,
                payment_slots=observed,reopened_slots=rereads,distinct_acceptance_tx=len(txs),
                distinct_observed_credit_keys=len(credits),distinct_confirmation_keys=len(history),
                acceptance_blocks=len(blocks),observation_tips=len(final),example_commitments=sorted(versions),
                crosswalk_to_confirmed_model=None,model_payable=None,model_paid=None)


def transfers(read):
    path="paired_reader_recovery/"
    data=[read.data(path+n) for n in ("index.json","pairs.jsonl","every-height.jsonl")]
    check(read(path+"receipt.json")["stdout_sha256"]==digest(b"".join(data)),"ordinary archive")
    trials=[r for line in data[1].splitlines() for r in json.loads(line)["trials"]]
    trials.extend(json.loads(line)["trial"] for line in data[2].splitlines())
    outputs=set()
    inserted=retry=0
    for trial in trials:
        episodes=trial["episodes"]
        last=episodes[-1]
        check(last["stop"]=="inspect" and last["start"]==last["end"]==[16]*4+[2560],"reader completion")
        events=[row for ep in episodes for row in ep["events"]]
        check(sum(e[4] for e in events)==last["end"][-1],"insert once")
        inserted+=sum(e[4] for e in events)
        retry+=sum(e[5] for e in events)
        outputs.add(last["start_body_sha256"])
    check(len(outputs)==1,"sink evidence")
    return dict(trials=len(trials),inserted_across_fresh_sinks=inserted,retry_matches=retry,
                distinct_terminal_digests=len(outputs),ordinary_receipts_per_replay=2560)


def possible(universe,required,passed,failed):
    """Tight support for a known required set and a partially observed additional gate."""
    check((required|passed|failed)<=universe and not passed & failed,"disjoint observed outcomes")
    unobserved=sorted(universe-passed-failed)
    check(len(unobserved)<=6,"small example")
    lo,hi=len(required & passed),len(required-failed)
    counts=Counter()
    for assignment in product((False,True),repeat=len(unobserved)):
        other=passed | {k for k,v in zip(unobserved,assignment) if v}
        counts[len(other & required)]+=1
    check(set(counts)==set(range(lo,hi+1)),"all intermediate counts")
    return dict(support=[lo,hi],assignments_by_count={str(k):v for k,v in counts.items()})


def conditional(rows,base):
    continuum={tuple(b['receipt'][0]) for b in base['prefixes']['per_branch'] if b['linked_reads']}
    names=set(rows["alternatives"])
    gate=set(rows["local_gate_by_height"]["190"])
    retained=set(rows["retained_A"])
    improved=set(rows["historical_gain"])
    also=retained & improved
    cardinality_only=[max(0,len(retained)+len(improved)-len(names)),min(len(retained),len(improved))]
    hist=Counter()
    for adoption in product((False,True),repeat=len(names)):
        for paid in product((False,True),repeat=len(names)):
            hist[sum(a and p and n in gate for n,a,p in zip(sorted(names),adoption,paid))]+=1
    check(rows["local_readback"]["ever_read_children"]==len(gate)==1,"local eligibility and use")
    return dict(retention_and_history_from_marginal_counts=cardinality_only,
                observed_exact_intersection=len(also),
                plus_unknown_external_use=possible(names,gate,set(),set()),
                continuous_plus_unknown_external_use=possible(continuum,continuum,set(),set()),
                plus_unknown_external_use_and_payment={str(k):v for k,v in hist.items()},
                observed_external_use=None,observed_independent_gain=None,observed_external_payment=None,
                common_elapsed_seconds=None,effective_updates_per_second=None)


def calculate():
    read=Reader()
    bindings=read("confirmed_service_accounting/bindings.json")
    check(bindings["base"]==SNAPSHOT and set(bindings["verified_summaries"])==set(STUDIES),"snapshot")
    base=continuous(read,bindings["continuous"])
    rows=alternatives(read,bindings["paired"])
    check(rows["shared_parent_receipt"][0][:2]!=base["prefixes"]["per_branch"][0]["receipt"][0][:2],
          "distinct model campaigns")
    result=dict(continuous_and_mixed=base,controlled_alternatives=rows,
                independent_storage=payments(read,bindings),ordinary_transfers=transfers(read),
                conditional_examples=conditional(rows,base),source_snapshot=SNAPSHOT)
    result.update(direct_inputs=len(read.files),direct_inputs_sha256=digest(compact(read.files)))
    return result,read.files


if __name__=="__main__":
    outcome,files=calculate()
    if sys.argv[1:]==["--print"]:
        sys.stdout.buffer.write(render(outcome))
    elif sys.argv[1:]==["--sources"]:
        sys.stdout.buffer.write(render(files))
    else:
        check(len(sys.argv)==1 and render(outcome)==(HERE/"results.json").read_bytes(),"results")
        check(render(files)==(HERE/"inputs.json").read_bytes(),"direct source inventory")
        print("MATCH",len(files),"files",digest(render(outcome)))
