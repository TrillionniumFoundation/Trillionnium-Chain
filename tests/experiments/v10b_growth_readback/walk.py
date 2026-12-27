"""Traverse a completed native signed-growth export in both orders, read-only."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

HERE=Path(__file__).resolve().parent
VERSION="pon-native-growth-reference-readback-v2"


def check(ok,why):
    if not ok:
        raise ValueError(why)


def sha(path):
    with path.open("rb")as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def reference():
    file=HERE.parent/"v10b_growth_cold"/"execution.json"
    check(sha(file)=="df4ff14b288f2623db741adf0eb34acdcf3e993e74e8c7d3f8c7c9e80462c489","reference")
    raw=json.loads(file.read_bytes())["transcript"]
    prefix=[json.loads(line.split("native-growth-progress ",1)[1])for line in raw.splitlines()
            if "native-growth-progress "in line]
    return {r["height"]:r for r in prefix},json.loads(raw.split("\nnative-growth-reference ")[1].splitlines()[0])


def apply(state,entries,reverse=False):
    for k,before,after in entries:
        x,y=(after,before)if reverse else(before,after)
        check(x is not None or y is not None,"empty update")
        check((k in state)==(x is not None),"membership before update")
        if x is not None:
            check(state[k]==x,"prior state mismatch")
        if y is None:
            del state[k]
        else:
            state[k]=y


def unique(pairs):
    out=dict(pairs)
    check(len(out)==len(pairs),"unique keys")
    return out


def decode(raw):
    return json.loads(raw,object_pairs_hook=unique)


def stats(state,h,initial):
    accounts=[x for k,x in state.items()if k.startswith("account:")]
    rewards=[x for k,x in state.items()if k.startswith("reward:")]
    count=65533 if h==257 else min(h*256,65532)
    check(len(accounts)==4+count,"population")
    check(all(x["balance"]==1 and x["nonce"]==0 for k,x in state.items()
              if k.startswith("account:") and k not in initial),"new accounts")
    nonce=sorted(state[k]["nonce"]for k in initial)
    check(nonce==sorted((count+3-i)//4 for i in range(4)),"sender coverage")
    balance=sum(x["balance"]for x in accounts)
    locked=sum(x["amount"]for x in rewards)
    check(len(rewards)==min(h,20),"maturities retained")
    check(sorted(x["maturity"]for x in rewards)==list(range(max(1,h-19)+20,h+21)),"maturity ages")
    check(balance+locked==state["meta:issued"]==40000000+1000*h,"state totals")
    return [h,len(accounts),len(state)-len(accounts),balance,locked,sum(nonce)]


def replay(con):
    prefix,ref=reference()
    allblocks=con.execute("SELECT height,id,parent,state_root,length(packet) FROM blocks ORDER BY height").fetchall()
    check([x[0]for x in allblocks]==list(range(258)),"all heights")
    chain=[x[1]for x in allblocks]
    check(len(set(chain))==len(chain),"distinct ids")
    check(all(r[2]==chain[r[0]-1]for r in allblocks[1:]),"every parent")
    check([r[4]for r in allblocks[1:]]==[100964]*255+[49508+252*201,49508+201],"body lengths")
    check(all(chain[h].hex()==m["tip"]for h,m in prefix.items()),"all prior tips")
    check(con.execute("SELECT generation,ordinal,kind,block FROM events ORDER BY generation").fetchall()==
          [(i,0,1,chain[i])for i in range(1,258)],"every event")
    check(con.execute("SELECT generation,state_slot,tip FROM active").fetchall()==[(257,257,chain[-1])],
          "active slot")
    check(con.execute("SELECT generation,old_tip,new_tip,cursor,done FROM reorg").fetchall()==
          [(257,chain[-2],chain[-1],1,1)],"last transition")
    check(ref["after_reopen"]==dict(generation=257,tip=chain[-1].hex(),
                                    state_root=allblocks[-1][3].hex()),"native labels")
    snap={i for i,ident in enumerate(chain)
          if con.execute("SELECT count(*) FROM snapshots WHERE block=?",(ident,)).fetchone()[0]==1}
    check(snap=={0,*range(194,258)}and con.execute("SELECT count(*) FROM snapshots").fetchone()[0]==65,
          "retained snapshots")
    def load(i):
        return decode(con.execute("SELECT state FROM snapshots WHERE block=?",(chain[i],)).fetchone()[0])
    initial_state=load(0)
    initial={k for k in initial_state if k.startswith("account:")}
    check(len(initial)==4,"genesis")
    state=dict(initial_state)
    edges=[]
    rows=[]
    compared=0
    for i,ident in enumerate(chain):
        if i:
            records=con.execute("SELECT key,before,after FROM deltas WHERE block=? ORDER BY key",(ident,)).fetchall()
            def value(b):
                return decode(b) if b is not None else None
            changed=[(k,value(x),value(y))for k,x,y in records]
            check(len(set(k for k,_,_ in changed))==len(changed),"distinct updates")
            apply(state,changed)
            edges.append(changed)
        rows.append(stats(state,i,initial))
        if i in snap:
            check(state==load(i),"retained snapshot agreement")
            compared+=len(state)
    check(con.execute("SELECT COUNT(*) FROM deltas").fetchone()[0]==sum(map(len,edges)),"delta coverage")
    active={k:decode(b)for k,b in con.execute("SELECT key,value FROM kv WHERE slot=257")}
    check(active==state and len(active)==con.execute("SELECT count(*) FROM kv").fetchone()[0],
          "current materialization")
    c=ref["commitment"]
    check(rows[-1][1:5]==[c[k]for k in ("account_count","working_count","account_balance","reward_balance")],
          "native totals")
    back=0
    for h in range(257,0,-1):
        apply(state,edges[h-1],True)
        check(stats(state,h-1,initial)==rows[h-1],"reverse trajectory")
        if h-1 in snap:
            check(state==load(h-1),"reverse snapshot agreement")
            back+=len(state)
    check(state==initial_state,"recovered genesis")
    return dict(block_count=len(chain),active_keys=len(active),snapshots=len(snap),forward_keys=compared,
                reverse_keys=back,rows=rows,updates=[len(x)for x in edges],native_tip=chain[-1].hex(),
                native_root=allblocks[-1][3].hex(),production=False)


def capture(directory):
    meta=directory/"native.json"
    path=directory/"store"/"native.sqlite"
    check(decode(meta.read_bytes())==reference()[1],"export agrees with native test")
    check(list(path.parent.glob("native.sqlite*"))==[path],"closed database without sidecars")
    before=sha(path)
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1",uri=True))as con:
        con.execute("PRAGMA query_only=ON")
        check(con.execute("PRAGMA quick_check").fetchall()==[("ok",)],"sqlite")
        report=replay(con)
        counts=[con.execute("PRAGMA "+k).fetchone()[0]for k in ("page_size","page_count","freelist_count")]
    check(sha(path)==before and path.stat().st_size==counts[0]*counts[1],"unchanged source")
    return dict(report,sqlite_version=sqlite3.sqlite_version,pages=counts,db_sha256=before,
                export_sha256=sha(meta),bytes=path.stat().st_size)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot",type=Path)
    print(json.dumps(capture(p.parse_args().snapshot),sort_keys=True,separators=(",",":")))
