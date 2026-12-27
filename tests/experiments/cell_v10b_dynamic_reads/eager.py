"""Offline look-ahead control for the complete-stream layout, in a separate worker."""
import argparse
from hashlib import sha256,sha512
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tracemalloc

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from run import prepare,SIBLINGS,sha
from read import Reader,decode,decoder,table,check
from schedule import TRACES,RAW,PARENT,SLOTS,BUDGETS


def single(name,limit,preserve):
    frames = TRACES[name]
    fixed = {1,2,3,4,5,6,7} if preserve else set()
    needs = [{j for j,_,_ in items} for _,items in frames]
    output = sha256()
    reader = Reader("bundle")
    cache = {}
    tags = json.loads(Path("control").read_bytes())
    loads = prefetched = hits = at = peak = decoded = kept = removed = 0

    def load(j):
        nonlocal decoded
        r = decode(SLOTS,reader.get(j),tags["pieces"][j])
        decoded += RAW[j]
        return b"".join(x[81:] for x in r[:4])[:RAW[j]]

    def valid(v,j,raw):
        tag = sha512(b"TRNM/Cell/ChunkContent/v2\0"+len(raw).to_bytes(4,"big")+raw)
        check(tag.hexdigest()==tags["versions"][v][str(j)],"version")

    for i,(v,batch) in enumerate(frames):
        paid = not needs[i] <= cache.keys()
        target = set(cache)
        if paid:
            loads |= 1<<i
            # The complete read can buy the longest following run whose
            # union of groups fits at the end of this request.
            target = set(fixed)
            for future in needs[i+1:]:
                if sum(RAW[j] for j in target|future)>limit:
                    break
                target |= future
            for j in set(cache)-target:
                del cache[j]
                removed += 1
        reader.begin(needs[i] if paid else set())
        try:
            for j,pos,n in batch:
                if j in cache:
                    data = cache[j]
                    hits |= 1<<at
                else:
                    data = load(j)
                    if j in target:
                        cache[j] = data
                valid(v,j,data)
                output.update(memoryview(data)[pos:pos+n])
                del data
                at += 1
            for j in sorted(target-set(cache)):
                cache[j] = load(j)
                valid("C" if j==0 else "P",j,cache[j])
                prefetched += 1
        finally:
            reader.end()
        peak = max(peak,sum(map(len,cache.values())))
        check(peak<=limit and set(cache)==target,"target")
        if set(range(1,8))<=cache.keys():
            kept |= 1<<i
        check(not preserve or fixed<=cache.keys(),"parent")
    return [name,limit,int(preserve),loads,hits,removed,prefetched,peak,kept,
            reader.bytes,reader.repeated,reader.calls,reader.peak,decoded,output.hexdigest()]


def worker():
    rows = []
    for name in TRACES:
        for limit in BUDGETS:
            for pin in (False,True):
                if pin and (name=="slices" or limit<65656):
                    continue
                decoder.cache_clear()
                table.cache_clear()
                tracemalloc.start()
                record = single(name,limit,pin)
                mem = tracemalloc.get_traced_memory()[1]
                tracemalloc.stop()
                rows.append(record+[mem])
    print(json.dumps(rows))


def run(a):
    with TemporaryDirectory(dir=a.temp) as temp:
        expected = prepare(Path(temp),a.experiments)
        raw = subprocess.check_output([sys.executable,"-I","-B",str(Path(__file__).resolve()),
                                       "--worker"],cwd=temp)
        data = json.loads(raw)
        for row in data:
            check(row[-2]==expected[row[0]],"prefetch output")
    if not a.out:
        raise ValueError("output path required")
    with (a.out/"eager.json").open("x") as f:
        f.write(json.dumps({"script":sha(Path(__file__).read_bytes()),"rows":data},
                           separators=(",",":"))+"\n")
    print("whole-stream prefetch",len(data))


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--experiments",type=Path,default=SIBLINGS)
    ap.add_argument("--temp",type=Path)
    ap.add_argument("--out",type=Path)
    ap.add_argument("--worker",action="store_true")
    args = ap.parse_args()
    if args.worker:
        worker()
    else:
        run(args)
