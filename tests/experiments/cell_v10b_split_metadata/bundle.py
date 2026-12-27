"""Small non-listening site used only with this fixed public replica experiment."""
import base64
import hashlib
import itertools
import json
import os
from pathlib import Path
import tempfile
import zlib

META=("owner.json","plan-7.crp1","parent","packed")


def need(ok,key):
    if not ok:
        raise ValueError(key)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()+b"\n"


def text(data):
    return base64.b64encode(data).decode()


def unpack(s):
    return base64.b64decode(s,validate=True)


def other(a,b):
    need(len(a)==len(b),"equal length")
    return bytes(x^y for x,y in zip(a,b))


def slots(site):
    need(type(site)is int and site in (0,1,2),"site")
    return ["s"+str(2*site+x)for x in [0,1]]


def pieces(raw):
    packet=len(raw).to_bytes(4,"big")+raw+bytes(len(raw)%2)
    a,b=packet[::2],packet[1::2]
    return a,b,other(a,b)


def content_id(raw):
    return sha(b"public-test/CRP1-TCV2+owner/1\x00"+raw)


def materialize(root):
    owner=(root/"owner.json").read_bytes()
    def read(name):
        return (root/"objects"/(name+".txt")).read_bytes()
    raw=encode([owner.decode("ascii")]+[read(k).decode("ascii")for k in META[1:]])
    key=content_id(raw)
    offers=[]
    for i,part in enumerate(pieces(raw)):
        obj=dict(id=key,site=i,share=text(part),streams={n:read(n).decode("ascii")for n in slots(i)})
        offers.append(obj)
    return raw,offers


def descriptor(site,parcel):
    need(set(parcel)=={"id","site","share","streams"} and parcel["site"]==site,"fields")
    need(list(sorted(parcel["streams"]))==slots(site),"slots")
    k=parcel["id"]
    need(len(k)==64 and bytes.fromhex(k).hex()==k,"content ID")
    names=slots(site)
    chunks=[unpack(parcel["share"])]+[unpack(parcel["streams"][n])for n in names]
    return dict(id=k,site=site,slots=names,share=len(chunks[0]),payload=[len(x)for x in chunks[1:]],
                bytes=len(encode(parcel)),digest=sha(encode(parcel)))


def store(site,parcel):
    claim=descriptor(site,parcel)
    base=Path.home()/".cache"
    root=Path(tempfile.mkdtemp(prefix="cell-index-",dir=base if base.is_dir()else None))
    for name,obj in [(claim["id"],parcel),("index.json",claim)]:
        with (root/name).open("xb")as f:
            f.write(encode(obj))
            f.flush()
            os.fsync(f.fileno())
    fd=os.open(root,os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return root


def get(root,site,key,body):
    claim=json.loads((root/"index.json").read_bytes())
    need(claim["id"]==key and claim["site"]==site and claim["slots"]==slots(site),"site inventory")
    if not body:
        return claim
    packet=(root/key).read_bytes()
    row=json.loads(packet)
    need(encode(row)==packet and descriptor(site,row)==claim,"observed inventory")
    return row


def join(key,rows):
    need(1<=len(rows)<=2 and len({row["site"]for row in rows})==len(rows),"distinct offers")
    for row in rows:
        need(descriptor(row["site"],row)["id"]==key,"same identifier")
    if len(rows)<2:
        return None
    data={r["site"]:unpack(r["share"])for r in rows}
    missing,=set(range(3))-set(data)
    data[missing]=other(*data.values())
    packet=bytes(itertools.chain.from_iterable(zip(data[0],data[1])))
    n=int.from_bytes(packet[:4],"big")
    raw=packet[4:4+n]
    need(content_id(raw)==key and len(raw)==n and packet[4+n:]==bytes(n%2),"original packet")
    need(all(data[i]==b for i,b in enumerate(pieces(raw))),"recomputed shares")
    a=json.loads(raw)
    need(encode(a)==raw and len(a)==4,"canonical control object")
    owner=a[0].encode("ascii")
    inv=json.loads(owner)["inventory"]
    files={"owner.json":owner}
    def add(name,s):
        packed=unpack(s)
        b=s.encode("ascii")
        raw=zlib.decompress(packed)
        need(inv[name]==[len(raw),sha(raw),len(packed),sha(packed),len(b),sha(b)],"owner commitment")
        files[name]=raw
    for name,s in zip(META[1:],a[1:]):
        add(name,s)
    for row in rows:
        for name,s in row["streams"].items():
            add(name,s)
    need(len(files)==8,"control and four streams")
    return files
