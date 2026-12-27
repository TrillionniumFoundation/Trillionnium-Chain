"""Cross-check worker records against the original public file and native publication receipts."""
import argparse
import base64
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from statistics import median
import zlib

HERE = Path(__file__).resolve().parent
SIBLINGS = HERE.parent
if not (SIBLINGS/"cell_v10b_passive_replica").is_dir():
    SIBLINGS = HERE.parents[1]/"Chain/tests/experiments"
ORIGINAL = {
    "forward":"5c598493e5e3065849a5ba5d1d4d07966bba4ea6b38db8d6e3e78d5fee0f3d1f",
    "reverse":"83f540283c8829c29b38352b6941649d0c3bcebbfe0ecafc99329f1c27103358",
    "memory":"38cea974334fe1f84a49b851f92bbac836d7456d063a4d8e39519662c9b8be19"
}
OWNER = "4f16bc3f30dc244baa3dd1bd1ec9e58de63e50c1b0fa7eed07d60cc0c6d697ed"


def check(ok,what):
    if not ok:
        raise ValueError(what)


def sha(b):
    return sha256(b).hexdigest()


def unpack(b):
    return zlib.decompress(base64.b64decode(b.strip(),validate=True))


def public(path):
    pub = path/"cell_v10b_passive_replica"
    owner = (pub/"owner.json").read_bytes()
    check(sha(owner) == OWNER,"original owner")
    widths = [96,96,88,90]+[4177]*4+[88]+[4177]*4
    # Match old and new records by actual serialized CRS1 identity, independent
    # of both drivers' job numbering and of the new worker's decoder.
    ids = {}
    raws = {}
    for s in range(6):
        stream = unpack((pub/f"objects/s{s}.txt").read_bytes())
        check(sha(stream) == json.loads(owner)["inventory"][f"s{s}"][1],"stream")
        for i,w in enumerate(widths):
            at = sum(widths[:i])
            data = stream[at:at+w]
            check(data[76] == s and len(data) == w,"position")
            ids[sha(b"trnm.cell-rs46-shard.v1\0"+data)] = (i,s,w)
            raws[i] = data[44:76]
    check(len(ids) == 78 and len(set(raws.values())) == 8,"raw groups")
    base = path/"cell_v10b_retained_shards/records"
    meta = (base/"metadata.json").read_bytes()
    check(sha(meta) == "a1dfc8c5d352366e338eb6c0534fbd2fece5833ee90a7cb0aeefbe0354c42250","native records")
    used = set()
    arena = 0
    for n in range(4):
        name = f"round-{n}.txt"
        buf = (base/name).read_bytes()
        check(sha(buf) == json.loads(meta)["files"][name],"previous round")
        r = json.loads(unpack(buf))
        for row in r["phase"]["value"]["added"]["published"]:
            j,s,w = row[:3]
            group = [9,10,11,12,3,2,0,4][j]
            check(ids[row[6]] == (group,s,w) and row[8] == 4096*((w+4095)//4096),"same label")
            used.add((group,s))
            arena += row[8]
    check(len(used) == 48 and arena == 319488 and len({raws[i] for i,_ in used}) == 8,
          "retained representation")
    check(sum(r["logical_files"].values()) == 579456,"old logical file sum")
    successful = 0
    for mask,(load,opened) in enumerate(r["requests"]):
        if mask.bit_count() >= 4:
            check(load["mask"] == mask and load["value"]["budget"] == [8,84636,208994,164080]
                  and opened["value"]["both"]["lineage"],"native complete case")
            successful += 1
    check(successful == 22,"old complete cases")
    print("48 public pieces matched, 22 historical complete reads, native arena B",arena)
    return widths


def expected_cases():
    cases = set()
    for count in (1,2):
        for slots in combinations(range(6),count):
            cases.update((k,slots,None) for k in ("packed","full","loose"))
            if count == 2:
                cases.add(("again",slots,None))
                survivors = sorted(set(range(6))-set(slots))
                for k in ("rescan","merge","hold"):
                    cases.add((k,slots,None))
                    cases.add((k,slots,survivors[sum(slots)%4]))
    return cases


def bitmask(labels):
    return sum(1 << i for i in labels)


def expected(k,slots,later,all_widths):
    # Independent output and input ledgers. For the split deadline enumerate
    # all first-round extra writes to maximize the completed output.
    short = [4177]*5+[96,90,88]
    sizes = all_widths if k == "full" else short
    total = sum(sizes)
    n = len(sizes)
    d = len(slots)
    live = sorted(set(range(6))-set(slots))
    first = bitmask(live[:4])
    if k in ("packed","loose","full","again"):
        passes = 2 if k == "again" else 1
        count = d*n
        return [[4*passes*total,4*passes*n,passes*n,d*total,d*total,count,
                 d*total+35*count,0,d if k in ("packed","full") else count,first]]
    def cost(v):
        return sum(v)+35*len(v)
    opt = max((sum(t),len(t)) for m in range(n+1) for t in combinations(sizes,m)
              if cost(sizes)+cost(t) <= 34075)
    check(opt == (12531,3),"minimum delay plan")
    rem,left = total-opt[0],n-opt[1]
    out = total+opt[0]
    row = [4*total,4*n,n,out,out,2*n-left,out+35*(2*n-left),
           rem if k == "hold" else 0,2*n-left,first]
    second = [slots[0]]+[i for i in live if i != later][:3]
    carried = k == "hold" or (k == "merge" and later is not None)
    new = int(later is not None)
    tasks = n*new+left*(not carried)
    read = 4*(total*new+rem*(not carried))
    out = total*new+rem
    count = n*new+left
    return [row,[read,4*tasks,tasks,out,out,count,out+35*count,0,count,
                 bitmask(second) if tasks else 0]]


def main(args):
    widths = public(args.experiments)
    frozen = args.records.resolve() == HERE/"records"
    schedule = None
    grouped = defaultdict(list)
    for run,original in ORIGINAL.items():
        data = (args.records/(run+".json")).read_bytes()
        check(not frozen or sha(data) == original,"frozen samples")
        obj = json.loads(data)
        check(obj["inputs"] == OWNER and obj["run"] == run and
              obj["worker_sha256"] == sha((HERE/"repair.py").read_bytes()) and
              obj["driver_sha256"] == sha((HERE/"experiment.py").read_bytes()),"scripts")
        order = []
        for r in obj["rows"]:
            mode,lost,extra,phases,before,active,cpu,wall,traced,rss,files = r
            case = (mode,tuple(lost),extra)
            order.append(case)
            check([p[:-1] for p in phases] == expected(*case,widths),("receipt",case))
            check(0 < sum(p[-1] for p in phases) <= cpu and wall > 0 and rss > 0
                  and (traced > 0) == (run == "memory"),"instrumentation")
            check(all(n >= 0 and n%512 == 0 for n in (before,active,files))
                  and active <= files,"file blocks")
            if frozen:
                unit = {"full":36864,"packed":24576}.get(mode,53248)
                check([before,active,files] == [(6-len(lost))*unit,6*unit,
                      (6+int(extra is not None))*unit],"observed allocation")
            label = str(len(lost)) if len(phases)==1 else ("quiet" if extra is None else "next")
            grouped[(label,mode)].append(r)
        check(set(order) == expected_cases() and len(order)==168,"distinct scenarios")
        if schedule is None:
            schedule = order
        check(order == (schedule[::-1] if run == "reverse" else schedule),"paired order")
    print("label mode timed_n source_B output_B codec_CPU_ms CPU_ms wall_ms trace_peak_B active_B")
    for name,items in sorted(grouped.items()):
        timed = [r for r in items if not r[8]]
        peaks = [r[8] for r in items if r[8]]
        check(len(timed)==2*len(peaks),"untraced samples")
        def total(index):
            a, = {sum(p[index] for p in r[3]) for r in items}
            return a
        codec = median(sum(p[-1] for p in r[3]) for r in timed)
        clock = [codec]+[median(r[i] for r in timed) for i in (6,7)]
        print(*name,len(timed),total(0),total(3),*(f"{t/1e6:.3f}" for t in clock),
              median(peaks),median(r[5] for r in items))
    print("paired CPU and wall saves, ms and counts with positive difference")
    for label,left,right in [("2","again","loose"),("next","rescan","merge"),
                              ("quiet","rescan","hold")]:
        pair = [(x,y) for x,y in zip(grouped[label,left],grouped[label,right],strict=True)
                if not x[8]]
        check(all(x[1:3] == y[1:3] for x,y in pair),"paired omission order")
        out = []
        for col in (6,7):
            diffs = [x[col]-y[col] for x,y in pair]
            out.append((round(median(diffs)/1e6,3),sum(v>0 for v in diffs),len(diffs)))
        print(label,left,right,*out)
    print("worker maxrss range (Linux KiB)",min(r[9] for a in grouped.values() for r in a),
          max(r[9] for a in grouped.values() for r in a))
    print("verified 336 timed cases and 168 separate traced repeats")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--experiments",type=Path,default=SIBLINGS)
    p.add_argument("--records",type=Path,default=HERE/"records")
    main(p.parse_args())
