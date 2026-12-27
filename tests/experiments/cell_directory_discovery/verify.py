"""Validate clocks, lease contents and both endpoint ledgers without opening sockets."""
from collections import defaultdict
from pathlib import Path
from statistics import median
import argparse
import json

HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/"cell_matrix_site_directory"/"records"
MODES=("static","locate","cached")
PICKS={"fixture":"16B","normal32":"TTPPBB","normal16":"TTBPBB"}
COMMON=("cold","save","gap","fresh","resume")


def need(x,what):
    if not x:
        raise ValueError(what)


def add(target,source):
    for kind,triple in source.items():
        before=target.get(kind,(0,0,0))
        target[kind]=[x+y for x,y in zip(before,triple,strict=True)]


def total(table,keys):
    return sum(sum(v[1:]) for k,v in table.items() if k in keys)


def truth(ref,phase,i):
    if phase=="cold":
        old=ref["bench"]["union"][0].copy()
        # Origin 2 has sites 0,2 in A. The complete source test used 0,1.
        old[6]=old[5]
        old[5]=0
        old[9]=6
    elif phase in ("gap","stale"):
        old=ref["save"]["jobs"][0].copy()
        old[4:11]=[0]*7
        old[11]=old[15]
    else:
        old=ref[phase]["jobs"][i]
    return old,ref["outputs"].get(old[17])


def timeline(rec,withdraw):
    turn=rec["turn"]
    phases=list(COMMON)
    order=MODES[turn:]+MODES[:turn]
    expected=[]
    for label in phases:
        if label=="fresh":
            expected.append(["static","stale"])
        expected.extend([arm,label] for arm in order)
    need(expected==rec["schedule"],"rotated schedule")
    end=0
    maskrefs={}
    for arm,label in expected:
        receipt=rec["readers"][arm][label]
        a,b=receipt["window"]
        need(end<a<b and 0<receipt["inner"]<b-a,"process clock")
        end=b
        for row in receipt["rows"]:
            if arm=="static":
                need(row["lease"] is None,"direct endpoints")
            else:
                instant,until,done=row["lease"]
                need(a<instant<done<b and done<until,"transfer inside lease")
                maskrefs[instant]=["L" if arm=="locate" else "V",row["g"],row["sites"],until]
    services=rec["services"]
    need(set(services)=={"A0","A1","A2","B1","B2"} and rec["new_endpoints"]==2,"workers")
    renews=[]
    left={}
    bound={}
    prior=0
    for kind,t,sid,value in rec["index"]["events"]:
        need(prior<t<end,"event ordering")
        prior=t
        if kind=="R":
            renews.append((sid,t,value))
            need(value-t==4_000_000_000,"lease duration")
            bound[sid]=value
        elif kind=="W":
            need(withdraw and value==bound.pop(sid) and t<value,"withdraw active endpoint")
            left[sid]=t
        else:
            active={i:d for i,d in bound.items() if t<d}
            need(value==sum(1<<i for i in active),"current offers")
            need(maskrefs.pop(t)==[kind,sid,value,min(active.values())],"registry clock and deadline")
    need(not maskrefs,"all lookups")
    need([q[0] for q in renews]==[0,1,2,0,1,2],"registration order")
    gap_start=min(rec["readers"][k]["gap"]["window"][0] for k in MODES)
    gap_end=max(rec["readers"][k]["gap"]["window"][1] for k in MODES)
    save_end=max(rec["readers"][k]["save"]["window"][1] for k in MODES)
    stale=rec["readers"]["static"]["stale"]["window"][0]
    need(save_end<renews[3][1]<renews[0][2] and renews[3][1]<gap_start<gap_end<renews[3][2],
         "site 0 renewal")
    if not withdraw:
        need(renews[0][2]<gap_start,"renewal survived old offer")
    need(set(left)==({1,2} if withdraw else set()),"departure control")
    margins=[]
    for i in (1,2):
        leave=services[f"A{i}"]["exit"]
        limit=renews[i][2]
        if withdraw:
            need(save_end<left[i]<leave<gap_start<limit,"withdrawal before exit and old deadline")
        else:
            need(save_end<leave<limit<gap_start,"normal exit then expiration")
        need(gap_end<renews[3+i][1]<stale,"replacement registration")
        margins.append(limit-leave)
    for s in ("A0","B1","B2"):
        need(end<services[s]["exit"]<rec["index"]["exit"]<rec["duration"],"service completion")
    return margins


def check(rec,ref,withdraw=False):
    need(rec["sizes"]==[ref["savesites"],ref["freshsites"]],"unchanged placement")
    margins=timeline(rec,withdraw)
    observed={}
    serving={}
    sitebytes={s:0 for s in rec["services"]}
    for s,row in rec["services"].items():
        add(serving,row["calls"])
        need(not row["events"] and row["startup"]>0 and
             row["calls"]["R"]==([2,134,24] if s=="A0" else [1,67,12]),"provider activity")
    need(serving.pop("R")==rec["index"]["calls"]["R"]==[6,402,72],"registration charges")
    if withdraw:
        need(serving.pop("W")==rec["index"]["calls"]["W"]==[2,24,24],"withdraw charges")
    table={}
    sessions=complete=0
    baseline=None
    for mode in MODES:
        arm=rec["readers"][mode]
        need(set(arm)==set(COMMON)|({"stale"} if mode=="static" else set()),"arms")
        total_arm={}
        samples=[]
        for phase,receipt in arm.items():
            if phase=="save":
                need(receipt["persisted"]==ref["save"]["write"],"checkpoint")
            if phase in ("gap","stale","resume"):
                need(receipt["reopened"]==ref["resume"]["read"],"cold checkpoint")
            need(len(receipt["rows"])==(4 if phase=="resume" else 1),"request count")
            for i,row in enumerate(receipt["rows"]):
                old,digest=truth(ref,phase,i)
                count=1 if phase in ("gap","stale") else 3
                need(row["sites"]==(1 if count==1 else 7),"known offers")
                need(row["g"]==old[0] and row["lanes"]==old[4:7] and row["roles"]==old[9],
                     "generation and actual lanes")
                need([row["hits"],row["missing"]]==old[11:13] and row["kept"]==old[13:17],
                     "reused pages")
                need(row["out"]==digest,"reference output")
                sessions+=1
                complete+=int(digest is not None)
                ledger={"M":[1,10,4+old[3]]}
                if mode!="cached":
                    ledger["I"]=[count,9*count,60*count]
                if mode=="cached":
                    ledger["V"]=[1,10,13+66*count]
                if mode=="locate":
                    ledger["L"]=[1,10,13+11*count]
                calls=old[8]
                if calls:
                    ledger["D"]=[calls,18*calls,4*calls+sum(old[4:7])]
                need(ledger==row["ledger"],"frame sizes")
                add(observed,ledger)
                for site,n in enumerate(row["lanes"]):
                    which="A" if site==0 or phase in ("cold","save","gap") else "B"
                    sitebytes[f"{which}{site}"]+=n
                if phase!="stale":
                    add(total_arm,ledger)
                    samples.append(row["lanes"])
                n=row["ns"]
                need(min(n)>0 and sum(n[:2])<=n[-1]<=receipt["inner"],"reader timings")
        if baseline is None:
            baseline=samples
        need(samples==baseline,"paired requests")
        table[mode]=total_arm
    for site,n in sitebytes.items():
        calls,req,repl=rec["services"][site]["calls"]["D"]
        need(req==18*calls and n==repl-4*calls,"source payload")
    for opcode in ("L","V"):
        need(observed.pop(opcode)==rec["index"]["calls"][opcode],"directory agreement")
    need(observed==serving,"client and serving ledgers")
    return table,sessions,complete,margins


def account(log,r):
    add(log,r["index"]["calls"])
    for svc in r["services"].values():
        add(log,{k:v for k,v in svc["calls"].items() if k in ("I","M","D")})


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--records",type=Path,default=HERE/"records")
    cli.add_argument("--withdrawal",type=Path,default=HERE/"withdrawal")
    args=cli.parse_args()
    n=ok=runs=0
    margins=[]
    pairs=[]
    all_frames={}
    for profile,layout in PICKS.items():
        ref=json.loads((PRIOR/f"{profile}-{layout}.json").read_bytes())
        timing=defaultdict(list)
        common=None
        for turn in range(3):
            rec=json.loads((args.records/f"{profile}-{turn}.json").read_bytes())
            need((rec["kind"],rec["layout"],rec["turn"])==(profile,layout,turn),"capture")
            arm,count,successful,windows=check(rec,ref)
            account(all_frames,rec)
            need(common is None or common==arm,"unchanged across rotation")
            common=arm
            for mode in MODES:
                q=rec["readers"][mode]["cold"]
                a,b=q["window"]
                timing[mode].append((b-a)/1e6)
            n+=count
            ok+=successful
            runs+=1
            margins.extend(windows)
            if profile=="normal32":
                wrec=json.loads((args.withdrawal/f"{profile}-{turn}.json").read_bytes())
                need((wrec["kind"],wrec["layout"],wrec["turn"])==(profile,layout,turn),"withdraw profile")
                wtable,wcount,wok,_=check(wrec,ref,True)
                account(all_frames,wrec)
                need(wtable==arm and (wcount,wok)==(count,successful),"unchanged client bytes")
                def latency(r):
                    exit_time=max(r["services"][k]["exit"] for k in ("A1","A2"))
                    gap_at=min(row[1] for row in r["index"]["events"] if row[0] in ("V","L") and row[3]==1)
                    return [(gap_at-exit_time)/1e6,r["duration"]/1e6]
                pairs.append([latency(rec),latency(wrec)])
                runs+=1
                n+=wcount
                ok+=wok
        print(profile)
        for mode,body in common.items():
            print(mode,"discovery",total(body,"ILV"),"all",total(body,"ILVDM"),
                  "lane",body["D"][2]-4*body["D"][0],"cold ms",round(median(timing[mode]),3))
    print("exit-to-expiry ms",min(margins)/1e6,max(margins)/1e6)
    for i,label in enumerate(("expiry","withdraw")):
        print(label,"paired normal32 median ms gap, run",*[round(median(row[i][j] for row in pairs),3)
                                                             for j in (0,1)])
    calls=sum(t[0] for t in all_frames.values())
    print(calls,"connections",total(all_frames,"RIDMLVW"),"framed bytes",
          all_frames["D"][2]-4*all_frames["D"][0],"lane bytes")
    print("PASS",runs,"windows",n,"requests",ok,"complete",n-ok,"deferred")


if __name__=="__main__":
    main()
