"""Read the public derived streams without importing Hepta or using its fitness labels."""
from base64 import b64decode
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import zlib

PANEL = "9a57c12addfde172fa08c6af60cd93bd0ec8c3b81e1de939b0c8cf0e535d8705"
META = {
    "s":"b356f8b371208f17661a2f362a6ad7d96b052afc694af471f00bda0b2000e9e3",
    "q":"ee411323b8925a4221d44948a93a88f1384faec0a2a49c0085362e76613866f6",
    "m":"cdf7aad045496ea3b714f5fd689b5cb96a365f74d865f0e7e65ba6e138763410",
    "e":"b30d5b174d2169069f22d1a361f2d703cc574cfd1b2f81d992b992592ee0f9e1",
}
ROWS = 3504
N = 712
TEST = 1184
SIDES = (1,2,4,8)
SEGMENTS = ("seen","new","all")


def guard(ok,why):
    if not ok:
        raise ValueError(why)


def body(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=True,separators=(",",":"),allow_nan=False).encode()


def get(path,h):
    b = path.read_bytes()
    guard(sha256(b).hexdigest()==h,"identity")
    return json.loads(b)


def stream(folder,key,role):
    family = "massive_"+key
    data = get(folder/(family+".json"),META[key])
    guard(data["panel"]==PANEL and data["key"]==key,"version")
    desc = data["streams"][role]
    n = desc["stored_bytes"]
    chunks = bytearray()
    for i in range((n+32999)//33000):
        piece = family+"_"+role+"_%02d.json"%i
        pos,h,encoded = json.loads((folder/piece).read_bytes())
        raw = b64decode(encoded,validate=True)
        guard(len(chunks)==pos==33000*i and len(raw)==min(n-pos,33000)
              and sha256(raw).hexdigest()==h,"offset")
        chunks.extend(raw)
    guard(len(chunks)==n and sha256(chunks).hexdigest()==desc["stored_sha256"],"package")
    d = zlib.decompress(bytes(chunks))
    guard(sha256(d).hexdigest()==desc["unpacked_sha256"],"array")
    fmt = "<63b" if role=="features" else "<18i"
    guard(len(d)==ROWS*struct.calcsize(fmt),"shape")
    return list(struct.iter_unpack(fmt,d))


def ordering(doc):
    seen = set()
    result = []
    for part,width in [("train",1),("dev",4),("test",10)]:
        entries = []
        counts = Counter()
        for i,a in doc["ids"][part]:
            guard(i not in seen and 0<=a<60,"source")
            seen.add(i)
            for j in ([counts[a]%4] if width==1 else range(width)):
                entries.append([str(i),j,a])
            counts[a]+=1
        entries.sort(key=lambda r:(sha256(b"massive-528c-93/"+r[0].encode()).digest(),r[1]))
        guard(sha256(body(entries)).hexdigest()==doc["samples"][part]["selection"],"partition")
        result.extend(entries)
    guard(len(seen)==1062 and len(result)==ROWS,"panel")
    return result


def center(rows,subset,k):
    n = len(subset)
    if n<2:
        return [max(range(k),key=r.__getitem__) for r in rows]
    sums = [sum(rows[i][j] for i in subset) for j in range(k)]
    return [max(range(k),key=lambda j:n*r[j]-sums[j]) for r in rows]


def vote(folder,key,owner):
    d = stream(folder,key,"domain")[:N]
    a = [row[9:] for row in stream(folder,key,"action")[:N]]
    selected = center(d,range(N),18)
    result = [-1]*N
    for h in range(18):
        chosen = [i for i,u in enumerate(selected) if u==h]
        members = [i for i,u in enumerate(owner) if u==h]
        options = [a[i] for i in chosen]
        top = center(options,range(len(options)),len(members))
        for i,j in zip(chosen,top,strict=True):
            guard(owner[members[j]]==h,"leaf")
            result[i] = members[j]
    guard(min(result)>=0,"coverage")
    return result


def source(folder):
    folder = Path(folder)
    doc = get(folder/"massive_panel.json",PANEL)
    rows = ordering(doc)
    menu = doc["owners"]
    actions = [vote(folder,k,menu) for k in "sqm"]
    present = [sum(1<<j for j in range(3) if actions[j][i]==rows[i][2]) for i in range(N)]
    accepted = [(i,1<<rows[i][1],actions[(p&-p).bit_length()-1][i])
                for i,p in enumerate(present) if p]
    test = [(j if j<4 else int(i)%4,int(j>=4),a) for i,j,a in rows[TEST:]]
    guard(len(test)==2320,"test")
    return accepted,test,present
