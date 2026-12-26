#!/usr/bin/env python3
"""Export an already-created stable synthetic fixture while opening only a copied database."""
import argparse,hashlib,json,shutil,sqlite3,struct,tempfile
from pathlib import Path
from contextlib import contextmanager
from observe import digest,sqlite_stamp,CASES,PIN
@contextmanager
def snapshot(p):
    before=sqlite_stamp(p)
    assert len(before)==2
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for n,_,_ in before:shutil.copyfile(p/n,root/n)
        assert sqlite_stamp(p)==before
        db=sqlite3.connect((root/'native.sqlite').as_uri()+'?mode=ro',uri=True)
        db.execute('pragma query_only=on')
        try:
            assert db.execute('pragma quick_check').fetchall()==[('ok',)]
            yield db,{n:digest(root/n) for n,_,_ in before}
        finally:db.close()
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def row_digest(kvs):
    d=hashlib.sha256()
    n=0
    for k,v in kvs:
        n+=1
        key=k.encode()
        d.update(struct.pack('<I',len(key)))
        d.update(key)
        d.update(struct.pack('<I',len(v)))
        d.update(v)
    return n,d.hexdigest()
def compact(db,hashes,case,phase):
    tip,gen,slot,h=db.execute('select lower(hex(tip)),generation,state_slot,height from active join blocks on id=tip').fetchone()
    raw=db.execute('select state from snapshots join blocks on id=block where height=0').fetchone()[0]
    genesis=json.loads(raw)
    assert canonical(genesis)==raw
    count=65517-case
    assert len(genesis)==count
    seed={k:v for k,v in genesis.items() if v!={'balance':0,'nonce':7}}
    assert len(seed)==9 and sum(k.startswith('account:') for k in seed)==4
    blocks=[]
    for b,p,height,root in db.execute("select id,parent,height,state_root from blocks order by height,id"):
        changes=[]
        for key,before,after in db.execute('select key,before,after from deltas where block=? order by key',(b,)):
            def value_or_absent(column):
                if column is None:return None
                assert canonical(json.loads(column))==column
                return column.decode()
            changes.append([key,value_or_absent(before),value_or_absent(after)])
        blocks.append({'height':height,'id':b.hex(),'parent':p.hex() if p else None,'root':root.hex(),'deltas':changes})
    assert blocks[0]['height']==0 and blocks[0]['parent'] is None and not blocks[0]['deltas']
    assert len(blocks)<=28
    length,dig=row_digest(db.execute('select key,value from kv where slot=? order by key',(slot,)))
    result={'commit':PIN,'case':case,'selector':CASES[case-1],'phase':phase,'source_sha256':hashes,'genesis_seed':seed,'dormant_keys':count-len(seed),'canonical_snapshot_sha256':hashlib.sha256(raw).hexdigest(),'blocks':blocks,'active':{'height':h,'generation':gen,'tip':tip,'slot':slot,'keys':length,'row_digest':dig}}
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('case',type=int,choices=(1,2))
    p.add_argument('output',type=Path)
    a=p.parse_args()
    with snapshot(a.directory.resolve()) as pair:
        result=compact(*pair,a.case,'separate-local-summary')
    with a.output.open('x') as f:
        json.dump(result,f,indent=2,sort_keys=True)
        f.write('\n')
