"""Read-only checks of stored bytes. Never import or execute the material under review."""
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib

LIMIT = 128*1024*1024
UNIT = 1024*1024
BRANCHES = ("4feb3e84","bd3be275")


def require(ok):
    if not ok:
        raise ValueError("artifact or ordered stream mismatch")


def blob(repo,oid):
    return subprocess.check_output(["git","-C",repo,"--no-lazy-fetch","cat-file","blob",oid])


def identity(raw):
    return dict(bytes=len(raw),sha256=sha256(raw).hexdigest())


def index(repo,head):
    raw = subprocess.check_output(["git","-C",repo,"--no-lazy-fetch","ls-tree","-r",head,"--","hia/qualification"])
    files = {}
    for line in raw.splitlines():
        meta,name = line.split(b"\t",1)
        if b"-913b/" in name:
            files[name.decode()] = meta.split()[2].decode()
    key = "worker-ingress-snapshot-cargo-aarch64-913b" if head.startswith("4feb3e84") else (
        "worker-journal-replace-static-aarch64-913b")
    prefix = "hia/qualification/"+key+"/"
    paths = {p[len(prefix):]:v for p,v in files.items() if p.startswith(prefix)}
    m = json.loads(blob(repo,paths["artifact-manifest.json"]))
    def entries(tag):
        table = {}
        for s in m[tag+"_shards"]:
            payload = blob(repo,paths[s["path"]])
            require(identity(payload)==s["identity"])
            rows = json.loads(payload)["entries"]
            require(not set(rows)&table.keys())
            table.update(rows)
        require(len(table)==m[tag+"_count"])
        return table
    objects = entries("objects")
    labels = entries("files")
    require(set(objects)=={r["object"] for r in labels.values()})
    require(all(x["identity"]==objects[x["object"]]["original_identity"] for x in labels.values()))
    require(sum(x["identity"]["bytes"] for x in labels.values())==m["original_file_bytes"])
    for key,val in objects.items():
        require(val["original_identity"]["sha256"]==key)
    for key,tag in (("raw","original"),("encoded","encoded")):
        require(sum(x[tag+"_identity"]["bytes"] for x in objects.values())==m[key+"_unique_bytes"])
    if "current_input_public_view" in m:
        side = m["current_input_public_view"]
        meta = side["compact_identity"]
        objects["view"] = dict(encoding="identity",original_identity=meta,
                               encoded_identity=meta,parts=side["parts"])
    order = []
    for key,row in sorted(objects.items()):
        require(row["encoding"] in ("gzip","identity"))
        offset = 0
        for part in row["parts"]:
            size = part["identity"]["bytes"]
            require(0<=size<=8388608 and offset==part["offset"])
            offset += size
            order.append((paths[part["path"]],part["identity"],key,part["path"]))
        require(offset==row["encoded_identity"]["bytes"])
    chunks = {f for f in paths if f.endswith(".chunk")}
    require(len(chunks)==len(order) and {p[3] for p in order}==chunks)
    return m,objects,order


@contextmanager
def reader(repo,where,oids):
    # Install each temporary pack separately. The original bare snapshot is read only.
    with TemporaryDirectory(dir=where,prefix="part-run-") as temp:
        args = ["git","-C",str(repo), "--no-lazy-fetch"]
        env = dict(os.environ,GIT_OBJECT_DIRECTORY=temp,
                   GIT_ALTERNATE_OBJECT_DIRECTORIES=str(repo/"objects"))
        subprocess.run([*args,"-c","fetch.negotiationAlgorithm=noop","-c","gc.auto=0","fetch",
                        "--no-auto-maintenance","--no-tags","--no-write-fetch-head",
                        "--recurse-submodules=no","--no-filter","--stdin","--quiet","origin"],
                       input=("".join(q+"\n" for q in sorted(set(oids)))).encode(),env=env,check=True)
        with subprocess.Popen([*args,"cat-file","--batch"],env=env,stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as p:
            def get(key,expected):
                p.stdin.write((key+"\n").encode())
                p.stdin.flush()
                parts = p.stdout.readline().split()
                require(parts==[key.encode(),b"blob",str(expected).encode()])
                data = p.stdout.read(expected)
                require(len(data)==expected and p.stdout.read(1)==b"\n")
                return data
            try:
                yield get
            finally:
                p.stdin.close()
                p.stdout.close()
        require(p.returncode==0)


def batches(rows,limit):
    current = []
    total = 0
    for item in rows:
        size = item[1]["bytes"]
        require(0<=size<=limit)
        if current and (total+size>limit or len(current)>=2500):
            yield current
            current,total = [],0
        current.append(item)
        total += size
    if current:
        yield current


class Stream:
    def __init__(self,row):
        self.row = row
        self.gzip = zlib.decompressobj(31) if row["encoding"]=="gzip" else None
        self.count = self.length = 0
        self.encoded,self.plain = sha256(),sha256()

    def consume(self,payload):
        self.count += len(payload)
        self.encoded.update(payload)
        while payload:
            if self.gzip:
                require(not self.gzip.eof)
                data = self.gzip.decompress(payload,UNIT)
                payload = self.gzip.unconsumed_tail
                require(not self.gzip.unused_data)
            else:
                data,payload = payload,b""
            self.length += len(data)
            require(self.length<=self.row["original_identity"]["bytes"])
            self.plain.update(data)

    def finish(self):
        require(not self.gzip or self.gzip.eof)
        require(dict(bytes=self.count,sha256=self.encoded.hexdigest())==self.row["encoded_identity"])
        require(dict(bytes=self.length,sha256=self.plain.hexdigest())==self.row["original_identity"])


def inspect(repo,where,head):
    m,objects,order = index(repo,head)
    print(head,len(order),"parts",file=sys.stderr,flush=True)
    digest = sha256()
    stream = last = None
    visited = set()
    packed = []
    for i,group in enumerate(batches(order,LIMIT)):
        with reader(repo,where,[x[0] for x in group]) as get:
            for oid,info,key,name in group:
                if key!=last:
                    if stream is not None:
                        stream.finish()
                    require(key not in visited)
                    visited.add(key)
                    stream,last = Stream(objects[key]),key
                data = get(oid,info["bytes"])
                require(identity(data)==info)
                stream.consume(data)
                digest.update(name.encode()+b"\0"+oid.encode()+bytes.fromhex(info["sha256"]))
        packed.append(sum(x[1]["bytes"] for x in group))
        print(head,i,len(group),packed[-1],len(visited),file=sys.stderr,flush=True)
    stream.finish()
    require(visited==objects.keys())
    return dict(head=head,parts=len(order),batches=packed,ordered_parts=digest.hexdigest(),
                checked=dict(Counter(v["encoding"] for v in objects.values())),
                **{k:m[k] for k in ("files_count","objects_count","original_file_bytes",
                                    "raw_unique_bytes","encoded_unique_bytes")})


if __name__=="__main__":
    repo,where = [Path(z).resolve() for z in sys.argv[1:3]]
    head = sys.argv[3]
    require((repo/"objects").is_dir() and len(head)==40 and head[:8] in BRANCHES)
    print(json.dumps(inspect(repo,where,head),sort_keys=True,indent=2))
