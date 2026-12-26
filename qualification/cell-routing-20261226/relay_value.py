"""Reference accounting over fixed four-node work assignments, without upstream imports."""
from base64 import b64decode
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys
import zlib

SOURCE = "f7e586324412b76b1ce70e6fbc222cc19aad17de"
PINS = {
    "peer_data.json":"285043fd6f9011a2d7db9d7060353a0e0e79bfe5a0c6e645cd06c1080085d539",
    "peer_stream.json":"52c52f3ec82e1e3f0462fd21fe948f8ce8a905ba51599d82887e12b7386e4b37",
    "peer_four.json":"7ba691715019ad4e2b2b9c15e07aae32aa371b053775086e9becaad40b77814e",
    "peer_observed.json":"e8a91edf3a70ca5345f05fc4891fe8f0159426ed5b6e34edde3fa30a315ed8d2",
}
FIELDS = ("success","questions","bytes","long")
N = range(4)
FULL = 255
TEACHERS = 15


def check(ok,label):
    if not ok:
        raise ValueError(label)


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(",",":")).encode()


def digest(x):
    return sha256(encode(x)).hexdigest()


def load(folder):
    data = {}
    for name,h in PINS.items():
        s = (folder/name).read_bytes()
        check(sha256(s).hexdigest()==h,"input "+name)
        data[name] = json.loads(s)
    return data


def check_devices(data):
    expected = data["peer_four.json"]
    measured = data["peer_observed.json"]
    reports = data["peer_stream.json"]["runs"]["stream_4_cached"]
    check(reports==expected["reports"] and len(reports)==8,"device subset")
    trace = expected["barriers"]
    check(len(trace)==11 and digest(trace)==measured["observed"],"device root")
    check(measured["turns"]==list(range(1,11))+[130],"steps")
    traffic = []
    by_group = [0]*8
    for t,rows in enumerate(trace):
        check([r["node"] for r in rows]==list(N) and [digest(r) for r in rows]==measured["rows"][t],
              "participant history")
        total = 0
        for i,r in enumerate(rows):
            check(r["turn"]==measured["turns"][t] and len(r["out"])==8,"turn")
            for g,(payload,ack) in enumerate(r["out"]):
                msg = bytes.fromhex(payload)
                receipt = bytes.fromhex(ack)
                check(len(msg) in (0,40,56) and len(receipt) in (0,8),"sizes")
                if t:
                    j = i^(1<<((t-1)%2))
                    previous = trace[t-1][j]["out"][g][0]
                    check(bool(previous)==bool(receipt),"acknowledgement")
                else:
                    check(not receipt,"initial receipt")
                if receipt:
                    check(receipt==(t-1).to_bytes(4,"little")+j.to_bytes(2,"little")+i.to_bytes(2,"little"),
                          "ack binding")
                if msg:
                    header = [1,i,i^(1<<(t%2)),t,(len(msg)-24)//16]
                    check(t<9 and msg[:24]==b"HTP1"+b"".join(v.to_bytes(4,"little") for v in header),"frame")
                    prefs = [a.to_bytes(8,"little")+b.to_bytes(8,"little") for a,b,*_ in
                             data["peer_data.json"]["basis"]]
                    check(msg[24:] in (*prefs,b"".join(prefs)),"body")
                total += len(msg)+len(receipt)
                by_group[g] += len(msg)+len(receipt)
        traffic.append(total)
    check(traffic==measured["logical"] and traffic[:-1]==expected["traffic"],"device traffic")
    check(by_group==[r[12] for r in reports],"group traffic")
    return reports


def valid(row):
    check(len(row)==4 and all(t in (1,2,4) for t in row),"feedback")
    after = [m|(tag>>1) for m,tag in enumerate(row)]
    check(all(not m&(t>>1) for m,t in enumerate(row)),"strict")
    for i in N:
        for j in N:
            if i&j==i:
                check((row[i]&1)<=(row[j]&1),"success order")
                check(after[i]&after[j]==after[i],"transition order")


def transitions(data):
    src = data["peer_data.json"]["rows"]
    raw = zlib.decompress(b64decode(src["packed"],validate=True))
    check(len(raw)==4096*38 and sha256(raw).hexdigest()==src["digest"],"projection")
    check(src["panels"]==["id","dev","long","retry"] and len(src["final"])==12,"terminal")
    check(src["fields"][1::]==["success","match","stopped","steps","calls","attempts","writes",
           "transient","errors","no_change","duplicate","bad_close","outside"],"fields")
    counts = [[0]*3 for _ in range(12)]
    steps,hist = [],Counter()
    for t in range(4096):
        f = raw[t*38+2:t*38+38]
        models = []
        for j in range(3):
            row = tuple(f[12*j+3*m] for m in N)
            valid(row)
            hist[row] += 1
            models.append(row)
        check(models.count(models[0])==3,"shared feedback")
        for k in range(12):
            tag,calls,writes = f[3*k:3*k+3]
            check(writes<=calls,"task counts")
            counts[k][0] += tag&1
            counts[k][1] += calls
            counts[k][2] += writes
        slot = ((t//512+t%4)%3)*12
        steps.append([tuple(f[slot+3*m:slot+3*m+3]) for m in N])
    for k,(success,calls,writes) in enumerate(counts):
        check(src["totals"][k]==[4096,success,success,4096,calls+4096,calls,writes,writes]+[0]*6,
              "projection counts")
    held = [v[2] for v in src["final"]]
    check(held==[0,0,149,256]*3,"held")
    return steps,held,{"".join(map(str,k)):v//3 for k,v in hist.items()}

def trajectory(group,inputs,held,mask,expected=None):
    check(0<=mask<256,"service set")
    x = [0]*4
    cache = [[0]*4 for _ in N]
    success = questions = traffic = calls = writes = 0
    sent = receipts = new = 0
    history = sha256()
    full_turn = None
    for t in range(128):
        feedback = []
        for i in N:
            k = group*512+t*4+i
            tag,c,w = inputs[k][x[i]]
            success += tag&1
            calls += c
            writes += w
            q = tag>>1 if (1<<i)&mask else 0
            questions += int(q!=0)
            if expected is not None:
                feedback.append([k,x[i],tag&1,q,c,w])
            x[i] |= q
        outgoing = []
        for i in N:
            if not (16<<i)&mask:
                continue
            j = i^(1<<(t%2))
            bits = x[i] & ~cache[i][j]
            if bits:
                outgoing.append((i,j,bits))
        for i,j,bits in outgoing:
            sent += 1
            receipts += bits.bit_count()
            new += (bits & ~x[j]).bit_count()
            x[j] |= bits
            cache[i][j] |= bits
            cache[j][i] |= bits
            traffic += 32+16*bits.bit_count()
        if expected is not None:
            history.update(encode([feedback,x]))
            if full_turn is None and min(x)==3:
                full_turn = t+1
    check(new+questions==sum(v.bit_count() for v in x),"conservation")
    terminal = sum(held[4*((group+i)%3)+m] for i,m in enumerate(x))
    if expected is not None:
        check(expected[:14]==[success,questions,calls,writes,256,sent,sent,receipts,receipts,new,
                             traffic-8*sent,8*sent,traffic,x.count(3)],"complete counts")
        check(expected[16:]==[terminal,terminal,full_turn,bytes(x).hex(),history.hexdigest()],"trace")
    return [success,questions,traffic,terminal]


def reference(group,inputs,held,mask):
    # No cache or packet implementation. Propagate the complete post-task state by set union.
    z = (0,0,0,0)
    score = asked = 0
    for t in range(128):
        v = [inputs[512*group+4*t+i][z[i]][0] for i in N]
        score += v.count(1)
        additions = [q//2 if mask>>i&1 else 0 for i,q in enumerate(v)]
        asked += sum(bool(a) for a in additions)
        local = [a|b for a,b in zip(z,additions)]
        peers = (1,0,3,2) if t%2==0 else (2,3,0,1)
        z = tuple(local[i]|(local[j] if mask>>(j+4)&1 else 0) for i,j in enumerate(peers))
    return [score,asked,sum(held[4*((group+i)%3)+m] for i,m in enumerate(z))]


def distribution(values):
    n = len(values).bit_length()-1
    check(1<<n==len(values) and n>0,"power set")
    k = len(values[0])
    out = [[F(0) for _ in range(k)] for _ in range(n)]
    negative = [0]*k
    marginal = []
    for i in range(n):
        for m,row in enumerate(values):
            if m&(1<<i):
                continue
            v = values[m|(1<<i)]
            for j in range(k):
                d = v[j]-row[j]
                negative[j] += int(d<0)
                out[i][j] += F(d,n*comb(n-1,m.bit_count()))
        marginal.append([v-u for v,u in zip(values[-1],values[-1-(1<<i)])])
    for j in range(k):
        check(sum(x[j] for x in out)==values[-1][j]-values[0][j],"balance")
    return out,marginal,negative


def text(array):
    return [[str(v) for v in row] for row in array]


def frontier(rows,domain):
    # If the complete model is most successful, cheaper subsets alone can bind from above.
    best,_,price,_ = rows[-1]
    check(all(r[0]<=best for r in rows),"success monotonicity")
    candidates = [(F(best-rows[i][0],price-rows[i][2]),i) for i in domain if rows[i][2]<price]
    check(candidates,"cheaper alternative")
    limit = min(candidates)[0]
    tight = [i for v,i in candidates if v==limit]
    return [str(limit),tight]


def report(rows):
    contrib,remove,neg = distribution(rows)
    check(neg[0]==neg[3]==0,"observed monotonicity")
    bundled = [rows[i+16*i] for i in range(16)]
    joint,leave,neg2 = distribution(bundled)
    gaps = [[joint[i][j]-contrib[i][j]-contrib[4+i][j] for j in N] for i in N]
    check(all(sum(v[j] for v in gaps)==0 for j in N),"bundling")
    delta = [a-b for a,b in zip(rows[FULL],rows[TEACHERS])]
    check(delta[0]>0 and delta[2]>0,"positive relay value")
    cross = F(delta[0],delta[2])
    # A cost at half the all-teachers break-even price.
    price = cross/2
    gain = [F(r[0])-price*r[2] for r in rows]
    optimum = max(gain)
    return dict(empty=rows[0],no_relay=rows[TEACHERS],full=rows[FULL],digest=digest(rows),added=delta,
                rates=text(contrib),leave=remove,negative=neg,combined=text(joint),bundle_gap=text(gaps),
                combined_leave=leave,combined_negative=neg2,break_even=str(cross),
                all=frontier(rows,range(256)),all_teachers=frontier(rows,range(15,256,16)),
                half=dict(price=str(price),best=[m for m,v in enumerate(gain) if v==optimum],
                          extra=str(optimum-gain[-1])))


def execute(folder):
    data = load(folder)
    expected = check_devices(data)
    inputs,held,hist = transitions(data)
    tables = []
    analyses = []
    for g in range(8):
        rows = []
        for mask in range(256):
            v = trajectory(g,inputs,held,mask,expected[g] if mask==FULL else None)
            check([v[0],v[1],v[3]]==reference(g,inputs,held,mask),"independent calculation")
            rows.append(v)
        tables.append(rows)
        analyses.append(report(rows))
    combined = [[sum(rows[m][j] for rows in tables) for j in N] for m in range(256)]
    return dict(source=SOURCE,fields=list(FIELDS),hist=hist,groups=analyses,total=report(combined),
                aggregate=combined)


if __name__=="__main__":
    print(encode(execute(Path(sys.argv[1]))).decode())
