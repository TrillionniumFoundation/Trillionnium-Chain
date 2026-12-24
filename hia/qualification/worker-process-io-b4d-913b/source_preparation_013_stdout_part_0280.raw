"""Exhaustive bounded public hint interaction checks on one fixed public z."""
import argparse,collections,hashlib,itertools,json,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from differential import native,bind,sha,VECTOR_SHA

def valid_hint(h):
    idx=h[:55];cuts=h[55:]
    if any(a>b for a,b in zip(cuts,cuts[1:])) or max(cuts)>55:
        return False
    if any(idx[cuts[-1]:]):
        return False
    previous=0
    for cut in cuts:
        row=idx[previous:cut]
        if any(a>=b for a,b in zip(row,row[1:])):
            return False
        previous=cut
    return True

def corpus(sig):
    prefix=sig[:3248]
    # All values 0..56 for every adjacent cut pair. Ascending preceding
    # indices isolate the monotonicity and exact upper-bound condition.
    for pos in range(5):
        for a in range(57):
            for b in range(57):
                cuts=[0]*pos+[a,b]+[55]*(4-pos)
                used=min(cuts[-1],55)
                h=bytes(range(used))+bytes(55-used)+bytes(cuts)
                yield "adjacent_cut_pair_grid",prefix+h,h
    # Every two actual u8 indices both within one interval, and split
    # across a cut. Strict within-row order and reset at boundary tested.
    for a in range(256):
        for b in range(256):
            idx=bytes([a,b])+bytes(53)
            h=idx+bytes([2]*6)
            yield "all_within_row_index_pairs",prefix+h,h
            h=idx+bytes([1,2,2,2,2,2])
            yield "all_across_row_index_pairs",prefix+h,h
    # All unused locations under all-zero cuts; all 256 possible bytes.
    for pos in range(55):
        for v in range(256):
            h=bytes(pos)+bytes([v])+bytes(54-pos)+bytes(6)
            yield "all_tail_padding_values",prefix+h,h
    # Representative extreme pairs at each other row and cut boundary,
    # ensuring empty repeats and reset are correctly indexed for all six.
    values=(0,1,2,127,254,255)
    for row in range(6):
        for a in values:
            for b in values:
                idx=bytes([a,b])+bytes(53)
                cuts=[0]*row+[2]*(6-row)
                h=idx+bytes(cuts)
                yield "every_row_extreme_pairs",prefix+h,h
    for cut in range(5):
        for a in values:
            for b in values:
                idx=bytes([a,b])+bytes(53)
                cuts=[0]*cut+[1]+[2]*(5-cut)
                h=idx+bytes(cuts)
                yield "every_boundary_extreme_pairs",prefix+h,h

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("fixture","original","direct","selfhost","output"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    assert sha(a.fixture)==VECTOR_SHA
    d=json.loads(a.fixture.read_bytes())
    case=next(t for g in d["testGroups"] for t in g["tests"] if t["tcId"]==1)
    assert case["result"]=="valid" and not case.get("ctx")
    sig=bytes.fromhex(case["sig"]);assert len(sig)==3309
    fs={n:bind(getattr(a,n)) for n in ("direct","selfhost")}
    counts=collections.Counter();hist=collections.Counter();matches=collections.Counter()
    inhash=hashlib.sha256();outhash=hashlib.sha256()
    source=iter(corpus(sig));index=0
    while True:
        batch=list(itertools.islice(source,256))
        if not batch:break
        raw=b"".join(x.hex().encode()+b"\n" for _,x,_ in batch)
        inhash.update(raw)
        result=subprocess.run([str(a.original.resolve())],input=raw,stdout=subprocess.PIPE,check=True).stdout
        outhash.update(result)
        codes=[int(x) for x in result.splitlines()]
        assert len(codes)==len(batch)
        for (label,s,h),code in zip(batch,codes):
            expected=0 if valid_hint(h) else 2
            assert code==expected,(index,label,code,expected)
            counts[label]+=1;hist[str(code)]+=1
            for name,f in fs.items():
                got=native(f,s,16+index%8)
                assert got==code,(index,label,name,got,code)
                matches[name]+=1
            index+=1
    report={"schema":"trnm.pq.public-hint-interaction-probe.v1",
      "scope":"public hint encoding shape only; original public signature z section fixed, no signature verification",
      "fixture_sha256":VECTOR_SHA,"fixture_tcId":1,
      "corpus":dict(counts),"total":index,"original_input_sha256":inhash.hexdigest(),
      "original_output_sha256":outhash.hexdigest(),"original_executable_sha256":sha(a.original),
      "verdicts":dict(hist),"analytical_predicate_matches":index,
      "backends":{name:{"matched":matches[name],"shared_sha256":sha(getattr(a,name))} for name in fs},
      "alignment_residues":8,"input_output_scratch_guards_checked":True,
      "production_activation":False,"cryptographic_authority":False}
    a.output.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(json.dumps(report,sort_keys=True))
if __name__=="__main__":main()
