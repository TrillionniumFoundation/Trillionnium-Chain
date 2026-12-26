#!/usr/bin/env python3
"""Independent deterministic state replay for the two synthetic continuity fixtures only."""
from __future__ import annotations
from pathlib import Path
import argparse,hashlib,json,struct,time
from observe import CASES,PIN
HERE=Path(__file__).resolve().parent
DORMANT=b'{"balance":0,"nonce":7}'
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def hash_parts(tag,*fields):
    h=hashlib.sha256()
    h.update(b'TRNM-PON1\0'+struct.pack('<H',len(tag))+tag)
    for v in fields:h.update(struct.pack('<I',len(v))+v)
    return h.digest()
def dormant(i):
    return 'account:'+hash_parts(b'continuity-dormant-account',struct.pack('<Q',i)).hex()
def leaf(k,v):
    assert v is None or (len(k.encode())<=160 and len(v)<=4096)
    return EMPTY[0] if v is None else hash_parts(b'state-leaf',k.encode(),v)
def node(left,right):
    return hashlib.sha256(b'TRNM-PON1\0\x0a\0state-node\x20\0\0\0'+left+b'\x20\0\0\0'+right).digest()
EMPTY=[hash_parts(b'state-empty')]
for _ in range(256):EMPTY.append(node(EMPTY[-1],EMPTY[-1]))

class Frontier:
    """Fold immutable subtrees once, then update only the paths enumerated in a fixed transcript."""
    def __init__(self,fixed,changing):
        assert set(fixed).isdisjoint(changing)
        self.slots=[]
        self.parents={}
        self.children={}
        self.indices={}
        self.calls=0
        def allocate(digest):
            idx=len(self.slots)
            self.slots.append(digest)
            return idx
        rows=sorted((int.from_bytes(hash_parts(b'state-key',k.encode()),'big'),k) for k in [*fixed,*changing])
        assert len(rows)==len(set(r[0] for r in rows))
        def fold(lo,hi,bits):
            if lo==hi:return EMPTY[bits]
            if hi-lo==1:
                path,key=rows[lo]
                if key in fixed:
                    acc=leaf(key,fixed[key])
                    self.calls+=bits
                    for idx in range(bits):
                        if (path>>idx)&1:acc=node(EMPTY[idx],acc)
                        else:acc=node(acc,EMPTY[idx])
                    return acc
                if bits==0:
                    index=allocate(EMPTY[0])
                    self.indices[key]=index
                    return index
            assert bits>0
            mark=1<<(bits-1)
            mid=lo
            while mid<hi and not (rows[mid][0]&mark):mid+=1
            left=fold(lo,mid,bits-1)
            right=fold(mid,hi,bits-1)
            digest=node(self.value(left),self.value(right))
            self.calls+=1
            if isinstance(left,bytes) and isinstance(right,bytes):return digest
            index=allocate(digest)
            self.children[index]=(left,right)
            for child in (left,right):
                if isinstance(child,int):self.parents[child]=index
            return index
        self.head=fold(0,len(rows),256)
        assert set(self.indices)==set(changing)
    def value(self,address):
        return self.slots[address] if isinstance(address,int) else address
    def root(self):return self.value(self.head)
    def set(self,key,raw):
        slot=self.indices[key]
        self.slots[slot]=leaf(key,raw)
        while slot in self.parents:
            slot=self.parents[slot]
            left,right=self.children[slot]
            self.slots[slot]=node(self.value(left),self.value(right))
            self.calls+=1

def row_digest(rows):
    d=hashlib.sha256()
    for name,data in sorted(rows.items()):
        k=name.encode()
        for field in (k,data):d.update(struct.pack('<I',len(field))+field)
    return d.hexdigest()

def require_capacity(case,view,base_count,h,owner):
    # The only varying liabilities in these specific histories are rewards and a single quota.
    state={k:json.loads(v) for k,v in view.items()}
    assert not any(k.startswith(('contribution:','release:','task:')) for k in state)
    rewards=[v for k,v in state.items() if k.startswith('reward:')]
    assert sorted(r['maturity'] for r in rewards)==list(range(max(21,h+1),h+21))
    assert all('account:'+r['owner']==owner for r in rewards)
    quota=[v for k,v in state.items() if k.startswith('quota:')]
    assert len(quota)==int(case==2 and 1<=h<=22)
    if quota:
        q=quota[0]
        assert q['deadline']==22 and 'account:'+q['owner']==owner
        assert (q['status'],q['remaining'])==(('reserved',1024) if h<22 else ('expired',0))
    accounts={k:v for k,v in state.items() if k.startswith('account:')}
    assert owner in accounts
    assert all(a['nonce']>=0 and a['balance']>=0 for a in accounts.values())
    assert state['meta:issued']==40000000+h*1000
    total=sum(v['balance'] for v in accounts.values())+sum(v['amount'] for v in rewards)+sum(v['remaining'] for v in quota)
    assert total==state['meta:issued']
    unreserved=65536-(base_count+len(view)+20-len(rewards))
    assert unreserved in (0,1)
    if case==1:
        assert unreserved==0 and accounts[owner]['nonce']==int(h>=21)
    elif h==0:
        assert unreserved==1 and accounts[owner]['nonce']==0
    elif h<=22:
        assert unreserved==0 and accounts[owner]['nonce']==1
    else:
        assert accounts[owner]['nonce']==2-unreserved
    return {'height':h,'keys':base_count+len(view),'next_nonce':accounts[owner]['nonce']+1,'unreserved_keys':unreserved,'owner_balance':accounts[owner]['balance'],'quota':quota[0]['status'] if quota else None,'queued_rewards':len(rewards)}

def decode_value(raw):
    if raw is None:return None
    val=raw.encode()
    assert canonical(json.loads(val))==val
    return val

def replay(records):
    assert records and {q['case'] for q in records}=={1,2}
    seed=records[0]['genesis_seed']
    assert len(seed)==9 and sum(k.startswith('account:') for k in seed)==4
    for rec in records:
        case=rec['case']
        assert rec['genesis_seed']==seed and rec['selector']==CASES[case-1] and rec['commit']==PIN
        assert rec['dormant_keys']==65517-case-len(seed)
    dynamic=set(seed)|{dormant(65506)}
    for rec in records:
        for row in rec['blocks']:
            dynamic.update(delta[0] for delta in row['deltas'])
    frozen={dormant(i):DORMANT for i in range(65506)}
    assert len(frozen)==65506 and not set(frozen).intersection(dynamic)
    begin=time.perf_counter()
    trie=Frontier(frozen,dynamic)
    seconds=time.perf_counter()-begin
    init_calls=trie.calls
    timings=[]
    results=[]
    distinct={}
    for rec in records:
        case=rec['case']
        started=time.perf_counter()
        view={k:canonical(v) for k,v in seed.items()}
        if case==1:view[dormant(65506)]=DORMANT
        for k in dynamic:trie.set(k,view.get(k))
        seed_bytes=canonical({k:json.loads(v) for k,v in (frozen|view).items()})
        assert hashlib.sha256(seed_bytes).hexdigest()==rec['canonical_snapshot_sha256']
        first_reward=next(json.loads(after) for q in rec['blocks'] if q['height']==1 for key,before,after in q['deltas'] if key.startswith('reward:'))
        owner='account:'+first_reward['owner']
        by_id={}
        current=dict(view)
        states=[]
        for row in rec['blocks']:
            h=row['height']
            assert row['id'] not in by_id
            if h==0:
                assert row['parent'] is None and not row['deltas'] and not by_id
                branch=dict(view)
            else:
                prior,position=by_id[row['parent']]
                assert position['height']==h-1
                branch=dict(prior)
                assert [d[0] for d in row['deltas']]==sorted({d[0] for d in row['deltas']})
                for key,old,new in row['deltas']:
                    before,after=decode_value(old),decode_value(new)
                    assert before==branch.get(key) and before!=after
                    if after is None:del branch[key]
                    else:branch[key]=after
                if case==2 and h in (21,22):
                    due=sum(json.loads(v)['amount'] for k,v in prior.items() if k.startswith('reward:') and json.loads(v)['maturity']==h)
                    refund=sum(json.loads(v)['remaining'] for k,v in prior.items() if k.startswith('quota:') and json.loads(v)['deadline']==h)
                    assert json.loads(branch[owner])['balance']==json.loads(prior[owner])['balance']+due+refund
            changed=[k for k in dynamic if current.get(k)!=branch.get(k)]
            for k in sorted(changed):trie.set(k,branch.get(k))
            current=branch
            assert trie.root().hex()==row['root'],(case,h)
            stats=require_capacity(case,branch,len(frozen),h,owner)
            by_id[row['id']]=(branch,stats)
            if row['id'] in distinct:assert distinct[row['id']]==row
            distinct[row['id']]=row
            states.append({**stats,'tip':row['id'],'root':row['root'],'changed_from_prior_replay_view':len(changed)})
        active=rec['active']
        branch,stats=by_id[active['tip']]
        assert active['height']==stats['height'] and active['keys']==stats['keys']
        assert row_digest(frozen|branch)==active['row_digest']
        results.append({'case':case,'phase':rec['phase'],'active':active,'states':states})
        timings.append(round(time.perf_counter()-started,5))
    return {'commit':PIN,'frozen_account_count':len(frozen),'dynamic_key_count':len(dynamic),'dynamic_tree_slots':len(trie.slots),'unique_block_states_including_genesis':len(distinct),'root_checks_including_repeated_prefixes':sum(len(d['states']) for d in results),'first_tree_internal_hashes':init_calls,'subsequent_internal_hashes_including_resets':trie.calls-init_calls,'records':results}, {'initial_build_seconds':round(seconds,5),'per_snapshot_checks_seconds':timings}
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--write',type=Path)
    p.add_argument('--check',type=Path)
    p.add_argument('--snapshots',type=Path,default=HERE/'snapshots')
    args=p.parse_args()
    records=[json.loads(f.read_text()) for f in sorted(args.snapshots.glob('*.json'))]
    report,timing=replay(records)
    if args.write:
        with args.write.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    if args.check:assert json.loads(args.check.read_text())==report
    print(json.dumps({k:v for k,v in report.items() if k!='records'}))
    print(json.dumps(timing))
