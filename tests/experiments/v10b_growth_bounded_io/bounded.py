"""Audit the bounded-I/O release crossing independently of the long genesis-growth case."""
import argparse
import json
from pathlib import Path
import re
import sqlite3
import struct
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_capacity_service"))
from resource_run import source,need,sha,read,unpack,parts,GATE,GATE_DIGEST

TEST="store::growth::tests::native_growth_v2_signed_cross_65536_bounded_io_zero_nonce_and_reopen"
PIN="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
DIGEST={"tmpfs":"fe4ddd1cdf40a3b5515887e0b44894297ac199c058004b2a5ee730837f2057f9",
        "disk":"4efb3074225233fb1801b77add0e6a85573e4e6c8d98ff50f66f2452cd6bff3c"}


def origin(root,manifest):
    src=manifest["source"]["embedded_relevant_source_sha256"]
    need(len(src)==13,"original source table")
    for path,fp in src.items():
        group,tail=path.split("/",1)
        if tail.startswith("state_witness"):
            tail="account_archive_execution/"+tail
        if tail=="native_store.rs":
            tail="account_archive_prototype/"+tail
        if group=="mvcc":
            group="mvcc-fee"
            if tail=="growth.rs":
                tail="pon_executor/"+tail
        actual=root/"trillionnium/crates"/("trnm-"+group)/"src"/tail
        need(sha(actual.read_bytes())==fp,path)
    need(sha((root/GATE).read_bytes())==GATE_DIGEST,"named reader")
    job=(root/"scripts/ci/ci_job.sh").read_text().splitlines()
    need(TEST in job[524] and "--exact --ignored --nocapture --test-threads=1" in job[524]
         and TEST in job[525] and GATE in job[525],"CI line identity")


def service(r,medium,root=None):
    c=r["checked"]
    z=r["result"]
    log=unpack(r["log"])
    manifest=json.loads(unpack(r["exported"]))
    src=manifest["source"]
    need(src["observed_git_head"]==PIN and src["test_binary_sha256"]==c["exe"]==
         source.META["463"]["binary_sha256"],"release identity")
    need(z["exit"]==c["systemd_exit"]==c["reader_exit"]==0 and z["test"]==TEST and
         c["reader"]==dict(test=TEST,result="PASS",executed_tests=1,scope="named-libtest-execution-only"),"execution")
    need(sha(log)==c["sha256"] and z["same_cgroup"] is True and z["limits"]==
         {"cpu.max":"25000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"},"limits")
    spec=c["settings"]
    need([spec[k]for k in ("CPUQuota","CPUQuotaPeriodSec","MemoryMax","MemorySwapMax","TasksMax","Nice",
         "NoNewPrivileges","RuntimeMaxSec","KillMode","TimeoutStopSec")]==
         ["25%","100ms","2G","0","256","10","yes","2400s","control-group","15s"],"requested controls")
    if medium=="disk":
        need(z["measurement_fs"]=="ext2/ext3" and z["low_free"]>=2**31 and not z["aborted"],"disk guard")
    else:
        need(medium=="tmpfs" and z["measurement_fs"]=="tmpfs","medium")
    lines=log.decode().splitlines(keepends=True)
    tag="test "+TEST+" ... native_growth_v2 evidence: "
    need(len(lines)==7 and lines[:2]==["\n","running 1 test\n"] and lines[2].startswith(tag)
         and lines[3:5]==["ok\n","\n"] and lines[-1]=="\n","named run")
    obs=json.loads(lines[2][len(tag):])
    need(obs==manifest["observation"],"log and export")
    m=re.fullmatch(r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 1703 filtered out; finished in (\d+\.\d+)s\n",lines[5])
    need(m and 0<float(m[1])<=z["elapsed_ns"]/1e9+.01,"test time")
    rows=parts(unpack(r["events"]))
    need([x["index"] for x in rows]==[2,5] and all(x["bytes"]==len(lines[x["index"]].encode())for x in rows),"markers")
    points=[z["before"]]+[x["resources"]for x in rows]+[z["after"]]
    need(0<rows[0]["elapsed_ns"]<rows[1]["elapsed_ns"]<=z["elapsed_ns"],"time")
    for pt in points:
        need(0<pt["mem"]["memory.current"]<=pt["mem"]["memory.peak"]<=2**31 and
             1<=pt["mem"]["pids.current"]<=256 and pt["memory_events"]["oom"]==pt["memory_events"]["oom_kill"]==0,"memory")
    need(all(a["cpu"]["usage_usec"]<=b["cpu"]["usage_usec"]and a["mem"]["memory.peak"]<=b["mem"]["memory.peak"]
             for a,b in zip(points,points[1:])),"counters")
    change={k:points[-1]["cpu"][k]-points[0]["cpu"][k]for k in ("usage_usec","nr_periods","nr_throttled")}
    need(change["usage_usec"]>0 and change["nr_periods"]>=change["nr_throttled"]>=0,"CPU time")
    if root is not None:
        origin(root,manifest)
        with tempfile.TemporaryDirectory()as d:
            path=Path(d)/"native.log"
            path.write_bytes(log)
            got=subprocess.check_output([sys.executable,"-B",GATE,path,"--test",TEST],cwd=root)
            need(json.loads(got)==c["reader"],"source replay")
    return dict(harness_s=float(m[1]),wall_ns=z["elapsed_ns"],cpu=change,peak_bytes=points[-1]["mem"]["memory.peak"]),manifest


def walk(nodes,start):
    stack=[start]
    visited=set()
    accounts={}
    while stack:
        key=stack.pop()
        need(key not in visited,"one node per path")
        visited.add(key)
        blob=nodes[key]
        if blob[0]==0:
            need(len(blob)==49 and blob[1:33]not in accounts,"unique owner")
            accounts[blob[1:33]]=struct.unpack("<QQ",blob[33:])
        else:
            need(blob[0]==1 and len(blob)==163 and int.from_bytes(blob[1:3],"little")<256,"stored fork")
            stack.extend((blob[35:67],blob[67:99]))
    need(len(visited)==2*len(accounts)-1,"full binary archive")
    return accounts,visited


def layout(m):
    need(m["schema"]=="native-growth-reproducible-evidence-v2" and m["production_acceptance"] is False,"scope")
    o=m["observation"]
    need(o["schema"]=="native-growth-scale-observation-v2"and o["throughput_claim"] is False
         and o["preallocated_genesis_is_not_historical_growth"] is True,"origin")
    need([o[x]for x in ["genesis_accounts","grown_accounts","signed_transfers","zero_balance_nonce",
         "nonce_before_funding","cold_reopens","reorgs","expanded_witnesses_allocated"]]==[65520,65552,34,8,7,2,1,0],"balances")
    need(0<o["copied_nodes"]<4096 and 0<o["point_reads"]<1024 and 0<o["witness_bytes"]<64000,"IO bounds")
    first=o["grown_block"]
    second=o["zero_balance_block"]
    tip=o["active_fork"]
    need(m["active"]==dict(block=tip,generation=3),"active branch")
    blocks={q["block"]:q for q in m["packets"]}
    genesis=bytes(o["full_reference_commitment"]["genesis"]).hex()
    last=blocks[tip]["parent"]
    old=blocks[last]["parent"]
    route=[genesis,first,second,old,last,tip]
    need(len(set(route))==6 and len(blocks)==len(m["packets"])==5,"two branches")
    for x,parent,h in zip(route[1:],[genesis,first,genesis,old,last],[1,2,1,2,3],strict=True):
        q=blocks[x]
        need(q["height"]==h and q["parent"]==parent and q["path"]=="packets/"+x+".pnp2","link")
    return route


def capture(root,m):
    route=layout(m)
    base,first,second,left,mid,tip=[bytes.fromhex(x)for x in route]
    o=m["observation"]
    need((root/"native.json").read_bytes()==unpack(read(HERE/"record_tmpfs.json")["exported"]),"manifest")
    for q in [m["database"],m["settings"]]+m["packets"]:
        f=root/q["path"]
        need(f.is_file()and sha(f.read_bytes())==q["sha256"],"artifact bytes")
    f=(root/"native.sqlite").resolve()
    db=sqlite3.connect(f.as_uri()+"?mode=ro&immutable=1",uri=True)
    def get(sql):
        return list(db.execute("SELECT "+sql))
    need(get("tip,generation FROM active")==[(tip,3)]and
         get("old_tip,new_tip,generation,cursor,done FROM reorg")==[(second,tip,3,5,1)],"activation")
    steps=[(0,0,second),(1,0,first),(2,1,left),(3,1,mid),(4,1,tip)]
    need(get("ordinal,kind,block FROM steps ORDER BY ordinal")==steps and
         get("generation,ordinal,kind,block FROM events ORDER BY generation,ordinal")==
         [(1,0,1,first),(2,0,1,second)]+[(3,*entry)for entry in steps],"reorganization")
    blocks={key:(parent,h,pkt)for key,parent,h,pkt in get("id,parent,height,packet FROM blocks")}
    need(len(blocks)==6 and blocks[base]==(None,0,None),"genesis block")
    for q in m["packets"]:
        packet=(root/q["path"]).read_bytes()
        need(len(packet)==q["bytes"] and blocks[bytes.fromhex(q["block"])]==
             (bytes.fromhex(q["parent"]),q["height"],packet),"database and packet")
    nodes=dict(get("id,data FROM archive_nodes"))
    records={k:json.loads(v) for k,v in get("block,data FROM growth_states")}
    need(set(records)==set(blocks) and records[first]["commitment"]==o["full_reference_commitment"],"state table")
    changes=get("block,key,before,after FROM deltas ORDER BY block,key")
    db.close()
    states={}
    reached=set()
    out=[]
    born=[]
    for x in (base,first,second,left,mid,tip):
        row=records[x]
        accounts,links=walk(nodes,bytes(row["accounts"]["node"]))
        born.append(len(links-reached))
        reached.update(links)
        c=row["commitment"]
        total=sum(v[0]for v in accounts.values())
        need(total==c["permanent_account_balance"] and len(accounts)==c["permanent_account_count"] and
             total+c["reward_balance"]+c["escrow_balance"]==c["issued"]and
             len(row["working"])==c["working_count"] and c["permanent_account_root"]==row["accounts"]["digest"],"totals")
        delta=[(key,b,a) for k,key,b,a in changes if k==x and key.startswith("account:")]
        if x!=base:
            previous=states[blocks[x][0]]
            trial=previous.copy()
            for key,b,a in delta:
                owner=bytes.fromhex(key[8:])
                def pair(t):
                    w=json.loads(t)
                    return (w["balance"],w["nonce"])
                need((owner not in trial if b is None else trial[owner]==pair(b)),"before image")
                trial[owner]=pair(a)
            need(trial==accounts,"replay every account")
        states[x]=accounts
        out.append([len(accounts),len(delta),total,c["reward_balance"],c["escrow_balance"],c["issued"]])
    need(len(nodes)==len(reached) and born[1]==o["copied_nodes"],"archive coverage")
    need(states[base]==states[left]==states[mid]==states[tip],"fork owners")
    seen=[k for k in states[base] if states[first].get(k)==(200000,7)and states[base][k]==(0,7)]
    need(len(seen)==1,"one returning owner")
    resident=seen[0]
    return dict(database_bytes=f.stat().st_size,states=out,packet_bytes=sum(x["bytes"]for x in m["packets"]),
                account_route=[states[bytes.fromhex(x)][resident] for x in route],archive_nodes=len(nodes),
                inserted=born,delta_rows=len(changes),active_generation=3,reorg_steps=5,events=7)


def recompute(m,report):
    route=layout(m)
    obs=m["observation"]
    need(report["database_bytes"]>0 and report["packet_bytes"]==sum(q["bytes"]for q in m["packets"]),"export size")
    need(report["account_route"]==[[0,7],[200000,7],[0,8],[0,7],[0,7],[0,7]],"returning account")
    a,b,c=report["states"][:3]
    need(len(report["states"])==len(route) and report["delta_rows"]==46,"exported rows")
    need(a==[65520,0,40000000,0,0,40000000] and b[:2]==[65552,34] and c[:2]==[65552,2],"growth")
    cc=obs["full_reference_commitment"]
    need(b[2:]==[cc[k] for k in ("permanent_account_balance","reward_balance","escrow_balance","issued")],"first state")
    for row,h in zip(report["states"],[0,1,2,1,2,3],strict=True):
        n,changed,account,reward,escrow,issued=row
        need(min(row)>=0 and account+reward+escrow==issued==40000000+h*1000,"conservation")
    for h,row in enumerate(report["states"][3:],1):
        need(row[:3]==a[:3] and row[3]==h*1000,"independent branch")
    need(report["inserted"]==[2*a[0]-1,obs["copied_nodes"],34,0,0,0] and
         sum(report["inserted"])==report["archive_nodes"],"stored nodes")
    need([report[k]for k in ("active_generation","reorg_steps","events")]==[3,5,7],"event counts")
    return dict(start=a[0],growth=b[0]-a[0],historical_peak=b[0],active=report["states"][-1][0],
                signed_transfers=obs["signed_transfers"],actual_and_exclusive_limit={
                    "copied_nodes":[obs["copied_nodes"],4096],"point_reads":[obs["point_reads"],1024],
                    "witness_bytes":[obs["witness_bytes"],64000]},archive=report)


def compare(root=None,folders=None):
    services={}
    pairs=[]
    for medium,pin in DIGEST.items():
        path=HERE/("record_"+medium+".json")
        need(sha(path.read_bytes())==pin,"fixed run")
        stats,m=service(read(path),medium,root)
        obs=read(HERE/("replay_"+medium+".json"))
        if folders is not None:
            measured=json.loads(source.compact(capture(folders[medium],m)))
            need(measured==obs,"database replay")
        pairs.append((m,recompute(m,obs)))
        services[medium]=stats
    need(pairs[0]==pairs[1],"same manifests and replay")
    return dict(**pairs[0][1],database_sha256=pairs[0][0]["database"]["sha256"],services=services,
                native_case=True,generated_all_from_small_genesis=False,production=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--snapshots",type=Path,nargs=2,metavar=("TMPFS","DISK"))
    a=p.parse_args()
    roots=dict(zip(DIGEST,a.snapshots,strict=True)) if a.snapshots else None
    print(json.dumps(compare(a.source,roots),indent=2,sort_keys=True))
