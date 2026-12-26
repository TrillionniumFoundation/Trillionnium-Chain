#!/usr/bin/env python3
"""Compute conditional operation counts from exact, synthetic development fixtures."""
import bisect,hashlib,json,struct
from pathlib import Path
from replay import dormant,canonical,DORMANT,hash_parts,decode_value,require_capacity
BASE=Path(__file__).resolve().parent
def path_for(key):return int.from_bytes(hash_parts(b'state-key',key.encode()),'big')
def full_internal(sorted_paths):
    if not sorted_paths:return 0
    assert all(x<y for x,y in zip(sorted_paths,sorted_paths[1:]))
    return 256+sum((x^y).bit_length()-1 for x,y in zip(sorted_paths,sorted_paths[1:]))
def operations(rec):
    case=rec['case']
    original={k:canonical(v) for k,v in rec['genesis_seed'].items()}
    original.update({dormant(i):DORMANT for i in range(rec['dormant_keys'])})
    paths=sorted(path_for(k) for k in original)
    amounts=sum(len(k.encode())+len(v) for k,v in original.items())
    direct=21 if case==1 else 23
    required={0:full_internal(paths)}
    heights=[0]
    parent=rec['blocks'][0]['id']
    payload={0:amounts}
    main=[]
    for h in range(1,direct+1):
        candidates=[b for b in rec['blocks'] if b['height']==h and b['parent']==parent]
        if not candidates:break
        if len(candidates)>1:
            assert case==2 and h==23
            candidates=[b for b in candidates if any(key.startswith('account:') and old is None for key,old,new in b['deltas'])]
        assert len(candidates)==1
        b=candidates[0]
        for key,old,new in b['deltas']:
            before,after=decode_value(old),decode_value(new)
            assert before==original.get(key)
            if before is None:bisect.insort(paths,path_for(key))
            else:amounts-=len(key.encode())+len(before)
            if after is None:
                del original[key]
                paths.pop(bisect.bisect_left(paths,path_for(key)))
            else:
                amounts+=len(key.encode())+len(after)
                original[key]=after
        parent=b['id']
        assert len(paths)==len(original)
        required[h]=full_internal(paths)
        payload[h]=amounts
        heights.append(h)
        main.append(len(b['deltas']))
    H=max(heights)
    assert H<128
    rows=sum((H-i)*delta_size for i,delta_size in enumerate(main))
    reports=([0,20,20,21,21] if case==1 else [22,23])
    reports=[h for h in reports if h<=H]
    assert min(payload.values())>2*1024*1024
    return {
        'case':case,'direct_straight_extensions':H,
        'genesis_and_main_key_value_bytes_min':min(payload.values()),'genesis_and_main_key_value_bytes_max':max(payload.values()),
        'historical_material_payload_limit':2*1024*1024,
        'minimum_immutable_bytes':65506*(len(dormant(0).encode())+len(DORMANT)),
        'postwrite_child_history_iterations':H*(H+1)//2,
        'postwrite_child_delta_rows':rows,
        'full_root_ordinary_node_hashes_min':min(required.values()),'full_root_ordinary_node_hashes_max':max(required.values()),
        'direct_capacity_report_heights_if_original_reaches_final_assertions':reports,
        'direct_capacity_report_internal_hashes_excluding_forks':sum(required[h] for h in reports),
        'scope':'Logical work on the straight chain only. Counts derive from the Legacy pre-128-block child readback and explicit reference roots in the original capacity_report calls. No CPU samples, cycle count, network rate or cache-hit assumption.'
    }
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--write',action='store_true');a=p.parse_args()
    data=[]
    for case in (1,2):
        rec=json.loads((BASE/'snapshots'/f'fresh-{case}.json').read_text())
        data.append(operations(rec))
    if a.write:
        with (BASE/'work-counts.json').open('x') as f:json.dump(data,f,indent=2,sort_keys=True);f.write('\n')
    else:assert json.loads((BASE/'work-counts.json').read_text())==data
    print(json.dumps(data))
