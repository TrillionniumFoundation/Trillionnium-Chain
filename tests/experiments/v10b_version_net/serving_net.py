"""Optional consumer-side comparison only. Native evaluation and admission are never changed."""
from hashlib import sha256


def can_pass(parent,counts,remaining):
    """An arbitrary suffix of class predictions can satisfy both strict inequalities."""
    need=sum(max(0,parent[c]+1-counts[c]) for c in (0,2))
    return need<=remaining


def apply(prior,fetch):
    """Preserve input order and return all outputs. Never return a mixture within one file."""
    parent=[prior.count(c) for c in range(3)]
    seen=[0,0,0]
    child=[]
    for i in range(len(prior)):
        if not can_pass(parent,seen,len(prior)-i):
            return False,prior,len(child)
        current=fetch(i)
        seen[current]+=1
        child.append(current)
    eligible=can_pass(parent,seen,0)
    return eligible,child if eligible else prior,len(child)


def batched(prior,fetch):
    """Take the largest safe batch that never reads beyond the scalar cutoff."""
    parent=[prior.count(c) for c in range(3)]
    seen=[0,0,0]
    child=[]
    while len(child)<len(prior):
        left=len(prior)-len(child)
        need=sum(max(0,parent[c]+1-seen[c]) for c in (0,2))
        if need>left:
            return False,prior,len(child)
        take=min(left,left-need+1)
        part=fetch(len(child),take)
        if len(part)!=take:
            raise ValueError("missing row")
        for label in part:
            seen[label]+=1
        child.extend(part)
    eligible=can_pass(parent,seen,0)
    return eligible,child if eligible else prior,len(child)


class Service:
    def __init__(self):
        self.record={}

    def __call__(self,evo,models,inputs,key,groups,reference):
        base=next(iter(models))
        self.record.setdefault(base,{})[key]={}
        for name,new in list(models.items())[1:]:
            traces=[]
            outputs=[]
            batches=[]
            for ids in groups:
                prior=evo.predictions(*models[base],[inputs[i]["x"] for i in ids])
                consumed=[]
                def fetch(i):
                    consumed.append(i)
                    return evo.predictions(*new,[inputs[ids[i]]["x"]])[0]
                change,answers,requests=apply(prior,fetch)

                counts=[]
                def fetch_batch(i,take):
                    counts.append(take)
                    return evo.predictions(*new,[inputs[j]["x"] for j in ids[i:i+take]])
                if batched(prior,fetch_batch)!=(change,answers,requests) or sum(counts)!=requests:
                    raise ValueError("batched prediction")
                batches.append(counts)

                # Full-pass comparison is independent of the request decisions.
                old=[reference[base][i] for i in ids]
                all_new=[reference[name][i] for i in ids]
                expect=all(all_new.count(c)>old.count(c) for c in (0,2))
                if (change!=expect or answers!=(all_new if expect else old) or old!=prior or
                        consumed!=list(range(requests))):
                    raise ValueError("mismatch versus full-file policy")
                traces.append([len(ids),requests,int(change)])
                outputs.extend(answers)
            total=sum(v[0] for v in traces)
            read=sum(v[1] for v in traces)
            active=sum(v[2] for v in traces)
            emitted=sum(v[0] for v in traces if v[2])
            # Middle option. Decline where impossible already at step zero, then use one
            # full-file child call on each remaining file. No lookahead at child outputs.
            immediate_only=[v for v in traces if v[1]>0]
            self.record[base][key][name]=dict(
                single_batch_after_initial_test=[sum(v[0] for v in immediate_only),len(immediate_only)],
                batches=batches,batch_calls=sum(map(len,batches)),
                parent_predictions=total,child_predictions=read,
                child_outputs=emitted,selected=active,
                immediate_declines=sum(v[1]==0 for v in traces),
                partial_declines=sum(0<v[1]<v[0] for v in traces),
                full_declines=sum(v[1]==v[0] and v[2]==0 for v in traces),
                saved_prediction_rows=total-read,saved_logit_products=(total-read)*9*257,
                traces=traces,answers_sha256=sha256(bytes(outputs)).hexdigest())

    def verify(self,evidence):
        for path,base in (("chain","first"),("windows","old72")):
            source=evidence[path]["observed"]
            if set(self.record[base])!={"full","minimum"}:
                raise ValueError("both views required")
            for key,results in self.record[base].items():
                if set(source["old"])!=set(results):
                    raise ValueError("all frozen choices required")
                for name,row in results.items():
                    official=source["target"][key]
                    if (official["policies"][name+"_known"]["selected"]!=row["selected"] or
                            row["parent_predictions"]!=official["rows"] or
                            sum(row[k] for k in ("immediate_declines","partial_declines","full_declines","selected"))
                            !=evidence["files"]):
                        raise ValueError("bookkeeping")
        return self.record
