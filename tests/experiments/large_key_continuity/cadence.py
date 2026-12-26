#!/usr/bin/env python3
"""Counterfactual lookup costs for the direct legacy child readback only."""
import argparse,json
from pathlib import Path
from replay import canonical,decode_value,DORMANT,dormant
BASE=Path(__file__).resolve().parent

def encoded_member(key,value):
    # The canonical entry includes JSON key quotes/escapes, colon and one separator.
    return len(canonical(key))+2+len(value)
def direct_deltas(record):
    query=record['blocks']
    parent=query[0]['id']
    for h in range(1,22 if record['case']==1 else 24):
        children=[b for b in query if b['height']==h and b['parent']==parent]
        if not children:break
        if len(children)>1:
            assert record['case']==2 and h==23
            children=[b for b in children if any(d[0].startswith('account:') and d[1] is None for d in b['deltas'])]
        assert len(children)==1
        parent=children[0]['id']
        yield children[0]['deltas']
def table(record):
    base=sum(encoded_member(k,canonical(v)) for k,v in record['genesis_seed'].items())
    base+=encoded_member(dormant(0),DORMANT)*record['dormant_keys']+1
    assert base==(6489179 if record['case']==1 else 6489080)
    sizes=[base]
    changes=[0]
    for deltas in direct_deltas(record):
        size=sizes[-1]
        for k,old,new in deltas:
            if old is not None:size-=encoded_member(k,decode_value(old))
            if new is not None:size+=encoded_member(k,decode_value(new))
        sizes.append(size)
        changes.append(len(deltas))
    H=len(changes)-1
    assert 0<H<64
    options=[]
    for s in [128,16,8,4,2,1]:
        readback_steps=sum(h%s for h in range(1,H+1))
        q,r=divmod(H,s)
        assert readback_steps==q*s*(s-1)//2+r*(r+1)//2
        delta_rows=sum(sum(changes[h-h%s+1:h+1]) for h in range(1,H+1))
        checkpoints=[h for h in range(1,H+1) if h%s==0]
        options.append({'interval_blocks':s,'current_interval':s==128,'extra_snapshots_excluding_genesis':len(checkpoints),'snapshot_payload_bytes_written_excluding_genesis':sum(sizes[h] for h in checkpoints),'logical_child_snapshot_payload_bytes_read':sum(sizes[h-h%s] for h in range(1,H+1)),'child_history_steps':readback_steps,'child_delta_rows':delta_rows})
    return {'case':record['case'],'direct_chain_length':H,'options':options}

def calculate():
    return [table(json.loads((BASE/'snapshots'/f'fresh-{i}.json').read_text())) for i in (1,2)]
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    values=calculate()
    for detail,cost in zip(values,json.loads((BASE/'work-counts.json').read_text()),strict=True):
        actual=detail['options'][0]
        assert actual['child_history_steps']==cost['postwrite_child_history_iterations']
        assert actual['child_delta_rows']==cost['postwrite_child_delta_rows']
    if args.write:
        with (BASE/'cadence.json').open('x') as f:json.dump(values,f,indent=2);f.write('\n')
    else:assert json.loads((BASE/'cadence.json').read_text())==values
    print('matched two direct-chain baseline counts and checked 10 hypothetical alternatives')
