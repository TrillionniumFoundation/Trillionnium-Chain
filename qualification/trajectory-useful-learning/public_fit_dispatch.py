"""A controlled public archive. The client routes from content without source path or label."""
from collections import Counter,defaultdict
from fractions import Fraction
from struct import Struct
import json

from public_native_fit import canonical,require,unique

KEY = 32
ROLES = (0,1,2)
QUERY = Struct(">II32s257b")
ORDER = Struct(">II3B")
MISS = Struct(">IB")
ASK = Struct(">I32s")
VERSION = Struct(">I")
COUNT = Struct(">QQQ")
PATH = Struct(">H")
MODES = ("frequency","candidate","single","shift","old_index","full_index")
MODEL = ("candidate","single","shift")
INDEX = ("old_index","full_index")


def label_free(x,model):
    def dot(row):
        return sum(a*b for a,b in zip(row,x,strict=True))
    expert = max(ROLES,key=lambda r:dot(model["router"][r]))
    score = [dot(row)+dot(change) for row,change in zip(model["base"],model["deltas"][expert],strict=True)]
    return sorted(ROLES,key=lambda i:-score[i])


def order(train):
    counts = Counter(r["label"] for r in train)
    require(set(counts)==set(ROLES),"missing training owner")
    return sorted(ROLES,key=lambda i:-counts[i])


def directory(rows):
    return b"".join(sorted({bytes.fromhex(r["source_content_sha256"])[:3]+bytes([r["label"]]) for r in rows}))


def encode(mode,groups,bundle):
    ranking = bytes(order(groups["train"]))
    if mode in MODEL:
        model = bundle["controls"][bundle["selected"]] if mode=="single" else bundle["candidate"]
        payload = canonical({k:model[k] for k in ("base","router","deltas")})
    elif mode in INDEX:
        items = groups["train"] if mode=="old_index" else [r for batch in groups.values() for r in batch]
        payload = ranking+directory(items)
    else:
        require(mode=="frequency","unknown plan")
        payload = ranking
    return bytes([MODES.index(mode)])+payload


def decoder(blob):
    require(blob and blob[0]<len(MODES),"unrecognized routing plan")
    mode = MODES[blob[0]]
    if mode in MODEL:
        model = json.loads(blob[1:],object_pairs_hook=unique)
        require(set(model)=={"base","deltas","router"} and canonical(model)==blob[1:],"model bytes")
        return lambda key,x:label_free(x,model)
    ranking = list(blob[1:4])
    require(sorted(ranking)==list(ROLES) and len(blob)%4==0,"bad table")
    if mode=="frequency":
        require(len(blob)==4,"extra bytes")
        return lambda key,x:ranking
    table = defaultdict(set)
    previous = b""
    for j in range(4,len(blob),4):
        entry = blob[j:j+4]
        require(entry>previous and entry[3] in ROLES,"invalid index")
        previous = entry
        table[entry[:3]].add(entry[3])
    def decide(key,x):
        hits = table.get(key[:3],())
        return sorted(ranking,key=lambda i:i not in hits)
    return decide


class Router:
    def __init__(self):
        self.revision = 0
        self.fn = None

    def execute(self,data):
        require(len(data)>=5,"short command")
        op = data[:1]
        v, = VERSION.unpack(data[1:5])
        if op==b"I":
            require(v==self.revision+1 and self.fn is None,"out of turn")
            self.fn = decoder(data[5:])
            self.revision = v
            return b"I"+data[1:5]
        if op==b"X":
            require(v==self.revision and self.fn is not None and len(data)==5,"bad retirement")
            self.fn = None
            return data
        require(op==b"Q" and len(data)==1+QUERY.size,"bad query")
        if self.fn is None or v!=self.revision:
            return b"X"+data[1:5]
        _,j,key,*x = QUERY.unpack(data[1:])
        require(x[-1]==8 and all(-8<=a<=8 for a in x),"feature")
        rank = self.fn(key,x)
        require(sorted(rank)==list(ROLES),"order")
        return ORDER.pack(v,j,*rank)


def location(row):
    path = row["file"].encode()
    return PATH.pack(len(path))+path+bytes.fromhex(row["id"])


def pack_shard(rows):
    return b"".join(bytes.fromhex(x["source_content_sha256"])+location(x) for x in rows)


def unpack_shard(raw):
    entries = {}
    off = 0
    while off<len(raw):
        key = raw[off:off+KEY]
        pos = off+KEY
        end = pos+PATH.size
        require(end<=len(raw),"short record")
        n, = PATH.unpack(raw[pos:end])
        off = end+n+KEY
        require(n>0 and off<=len(raw) and key not in entries,"location framing")
        entries[key] = raw[pos:off]
    return entries


def service(conn,is_router):
    sent = recv = calls = 0
    try:
        router = Router() if is_router else None
        entries = None
        while True:
            blob = conn.recv_bytes()
            if blob==b"!":
                conn.send_bytes(COUNT.pack(calls,recv,sent))
                return
            calls += 1
            recv += len(blob)
            if is_router:
                answer = router.execute(blob)
            elif entries is None:
                entries = unpack_shard(blob)
                answer = VERSION.pack(len(entries))
            else:
                j,key = ASK.unpack(blob)
                entry = entries.get(key,b"")
                answer = MISS.pack(j,int(bool(entry)))+entry
            sent += len(answer)
            conn.send_bytes(answer)
    finally:
        conn.close()


def break_even(pre,period,other_pre,other_period):
    """First positive integer cycle strictly below the other ledger for all future cycles."""
    saving = other_period-period
    if saving<=0:
        return 1 if not saving and pre<other_pre else None
    return max(1,(pre-other_pre)//saving+1)


def average(grouped):
    return sum((Fraction(sum(g),len(g)) for g in grouped.values()),Fraction(0))/len(grouped)
