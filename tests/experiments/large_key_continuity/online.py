#!/usr/bin/env python3
"""Reconstruct each test version from its parent. No advance knowledge of the future key set."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import argparse,json,time,resource
from replay import hash_parts,EMPTY,node,leaf,dormant,DORMANT,canonical,decode_value,row_digest
from observe import PIN,CASES

@dataclass(frozen=True,slots=True)
class Part:
    path:int
    depth:int
    digest:bytes
    left:Part|None=None
    right:Part|None=None
    name:str|None=None
    value:bytes|None=None

def path_for(name):return int.from_bytes(hash_parts(b'state-key',name.encode()),'big')
def common(a,b):return 256-(a^b).bit_length()
def check_bound(name,value):
    assert len(name.encode())<=160 and (value is None or len(value)<=4096)

class Tree:
    def __init__(self):self.evaluations=0
    def lift(self,part,depth):
        assert depth<=part.depth
        self.evaluations+=part.depth-depth
        digest=part.digest
        for shift in range(256-part.depth,256-depth):
            if (part.path>>shift)&1:digest=node(EMPTY[shift],digest)
            else:digest=node(digest,EMPTY[shift])
        return digest
    def finish(self,tree):
        return EMPTY[256] if tree is None else self.lift(tree,0)
    def merge(self,left,right):
        if left is None:return right
        if right is None:return left
        if right.path<left.path:left,right=right,left
        depth=common(left.path,right.path)
        assert depth<min(left.depth,right.depth)
        digest=node(self.lift(left,depth+1),self.lift(right,depth+1))
        self.evaluations+=1
        return Part(left.path,depth,digest,left,right)
    def build(self,state):
        assert len(state)<=65536
        rows=[]
        for key,raw in state.items():
            check_bound(key,raw)
            rows.append(Part(path_for(key),256,leaf(key,raw),name=key,value=raw))
        rows.sort(key=lambda n:n.path)
        def fold(lo,hi):
            if lo==hi:return None
            if hi-lo==1:return rows[lo]
            index=common(rows[lo].path,rows[hi-1].path)
            assert index<256
            boundary=1<<(255-index)
            mid=lo
            while mid<hi and rows[mid].path&boundary==0:mid+=1
            assert lo<mid<hi
            return self.merge(fold(lo,mid),fold(mid,hi))
        return fold(0,len(rows))
    def change(self,root,name,before,after):
        path=path_for(name)
        replacement=Part(path,256,leaf(name,after),name=name,value=after) if after is not None else None
        def update(part):
            if part is None or common(part.path,path)<part.depth:
                assert before is None
                return self.merge(part,replacement)
            if part.depth==256:
                assert name==part.name and part.value==before
                return replacement
            if path&(1<<(255-part.depth)):return self.merge(part.left,update(part.right))
            return self.merge(update(part.left),part.right)
        return update(root)
    def compare_complete(self,root,prior,current):
        # Compare both complete bucket maps. Only after checking every row may the next view be staged.
        assert len(prior)<=65536 and len(current)<=65536
        changed=[]
        keys=sorted(prior.keys()|current.keys())
        for k in keys:
            a,b=prior.get(k),current.get(k)
            check_bound(k,a)
            check_bound(k,b)
            if a!=b:changed.append([k,a,b])
        assert len(changed)<=65536
        staged=root
        for k,before,after in changed:staged=self.change(staged,k,before,after)
        return staged,changed,len(keys)

def update_overlay(overlay,seed,key,after):
    # A removed post-genesis insertion leaves no difference from the base map.
    # Only deletions of a seeded key require a tombstone.
    if after is None and key not in seed:
        del overlay[key]
    else:
        overlay[key]=after

def replay_one(record):
    case=record['case']
    assert case in (1,2) and record['commit']==PIN and record['selector']==CASES[case-1]
    seed={k:canonical(v) for k,v in record['genesis_seed'].items()}
    assert len(seed)==9 and record['dormant_keys']==65517-case-len(seed)
    seed.update({dormant(i):DORMANT for i in range(record['dormant_keys'])})
    assert len(seed)==65517-case
    tree=Tree()
    start=time.perf_counter()
    genesis=tree.build(seed)
    initial=tree.finish(genesis)
    assert initial.hex()==record['blocks'][0]['root']
    elapsed=time.perf_counter()-start
    base_evaluations=tree.evaluations
    roots={}
    observed=[]
    accounting={'changed':0,'inserted':0,'deleted':0,'updated':0,'parent_current_union_visits':0}
    for block in record['blocks']:
        h=block['height']
        assert block['id'] not in roots
        if h==0:
            assert not roots and block['parent'] is None and block['deltas']==[]
            roots[block['id']]=(genesis,{},h,initial)
            continue
        prior_tree,prior_overlay,previous_height,previous_digest=roots[block['parent']]
        assert previous_height+1==h
        parent=dict(seed)
        for key,value in prior_overlay.items():
            if value is None:parent.pop(key)
            else:parent[key]=value
        current=dict(parent)
        overlay=dict(prior_overlay)
        requested=[]
        for key,raw_before,raw_after in block['deltas']:
            before,after=decode_value(raw_before),decode_value(raw_after)
            assert before==parent.get(key) and before!=after
            if after is None:del current[key]
            else:current[key]=after
            update_overlay(overlay,seed,key,after)
            requested.append([key,before,after])
        before_cost=tree.evaluations
        candidate,changed,visits=tree.compare_complete(prior_tree,parent,current)
        assert changed==requested
        current_digest=tree.finish(candidate)
        assert current_digest.hex()==block['root']
        assert tree.finish(prior_tree)==previous_digest
        roots[block['id']]=(candidate,overlay,h,current_digest)
        accounting['changed']+=len(changed)
        accounting['parent_current_union_visits']+=visits
        for k,b,a in changed:accounting['inserted' if b is None else 'deleted' if a is None else 'updated']+=1
        observed.append({'height':h,'tip':block['id'],'root':block['root'],'changes':len(changed),'keys_visited':visits,'internal_hashes_including_prior_root_check':tree.evaluations-before_cost})
        if record['active']['tip']==block['id']:
            assert row_digest(current)==record['active']['row_digest']
    assert record['active']['tip'] in roots
    assert sum(accounting[k] for k in ('inserted','deleted','updated'))==accounting['changed']
    stats={'case':case,'initial_keys':len(seed),'initial_root':initial.hex(),'initial_internal_hashes':base_evaluations,'internal_hashes_after_initial':tree.evaluations-base_evaluations,'roots_including_genesis':len(roots),'versions_outside_longest_branch':len(roots)-1-max(s['height'] for s in observed),'totals':accounting,'updates':observed}
    return stats,{'initial_seconds':round(elapsed,4),'total_seconds':round(time.perf_counter()-start,4),'sampled_process_peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('fixture',type=Path)
    p.add_argument('--write',type=Path)
    p.add_argument('--check',type=Path)
    a=p.parse_args()
    data,timing=replay_one(json.loads(a.fixture.read_text()))
    if a.write:
        with a.write.open('x') as f:json.dump(data,f,indent=2,sort_keys=True);f.write('\n')
    if a.check:assert json.loads(a.check.read_text())==data
    print(json.dumps({'summary':{k:v for k,v in data.items() if k!='updates'},'performance_context_only':timing},sort_keys=True))
