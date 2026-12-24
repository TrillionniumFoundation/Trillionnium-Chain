"""Read public Google BoolQ rows at an exact publisher revision, data only.

No credentials, model calls, dataset code, extension installation, or mutable
source revision admission. Each official server response must advertise the
same immutable Google data-repository Git commit and complete row index range.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request

REVISION='35b264d03638db9f4ce671b711558bf7ff0f80d5'
TOTALS={'train':9427,'validation':3270}
PAGE=100


def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False)


def validate(raw,split,start,n):
    obj=json.loads(raw)
    assert obj['num_rows_total']==TOTALS[split] and obj.get('partial') is False
    rows=obj['rows'];assert len(rows)==n and [x['row_idx'] for x in rows]==list(range(start,start+n))
    result=[]
    for item in rows:
        assert item.get('truncated_cells')==[]
        r=item['row'];assert set(r)=={'question','answer','passage'}
        assert type(r['question']) is str and type(r['answer']) is bool and type(r['passage']) is str
        result.append(dict(index=item['row_idx'],question=r['question'],answer=r['answer'],passage=r['passage']))
    return result


def download(directory,split,start):
    n=min(PAGE,TOTALS[split]-start)
    args=urllib.parse.urlencode(dict(dataset='google/boolq',config='default',split=split,offset=start,length=n))
    url='https://datasets-server.huggingface.co/rows?'+args
    file=directory/f'{split}-{start:05d}.json';receipt=directory/f'{split}-{start:05d}.identity.json'
    if file.exists() and receipt.exists():
        raw=file.read_bytes();info=json.loads(receipt.read_bytes())
        assert info['revision']==REVISION and info['sha256']==sha(raw) and info['url']==url and info['bytes']==len(raw)
        return split,start,validate(raw,split,start,n),info
    last=None
    for attempt in range(5):
        try:
            request=urllib.request.Request(url,headers={'User-Agent':'Chain-public-BoolQ-readonly-benchmark'})
            with urllib.request.urlopen(request,timeout=60) as response:
                assert response.headers.get('x-revision')==REVISION, 'publisher dataset revision drift'
                raw=response.read(2*1024*1024+1)
            assert len(raw)<=2*1024*1024
            rows=validate(raw,split,start,n)
            info=dict(split=split,offset=start,count=n,url=url,revision=REVISION,bytes=len(raw),sha256=sha(raw))
            with file.open('xb') as f:f.write(raw)
            with receipt.open('x') as f:json.dump(info,f,sort_keys=True);f.write('\n')
            return split,start,rows,info
        except (urllib.error.URLError,TimeoutError) as error:
            last=error
            retry_after=getattr(error,'headers',{}).get('Retry-After') if getattr(error,'headers',None) else None
            delay=int(retry_after) if retry_after and retry_after.isdecimal() else 2**attempt
            time.sleep(min(delay,60))
    raise RuntimeError(f'public server page {split}:{start} failed: {type(last).__name__}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(mode=0o700,exist_ok=True)
    pages=args.output/'pages';pages.mkdir(mode=0o700,exist_ok=True)
    jobs=[(split,start) for split,n in TOTALS.items() for start in range(0,n,PAGE)]
    data={};receipts=[];completed=0
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures=[pool.submit(download,pages,split,start) for split,start in jobs]
        for future in as_completed(futures):
            split,start,rows,info=future.result()
            data[(split,start)]=rows;receipts.append(info);completed+=1
            if completed%10==0 or completed==len(jobs):print('verified exact revision pages',completed,'/',len(jobs),flush=True)
    records=[]
    for split,n in TOTALS.items():
        rows=[row for start in range(0,n,PAGE) for row in data[(split,start)]]
        assert [x['index'] for x in rows]==list(range(n))
        path=args.output/(split+'-rows.jsonl')
        with path.open('x') as f:
            for row in rows:f.write(canonical(row)+'\n')
        raw=path.read_bytes()
        records.append(dict(split=split,rows=n,bytes=len(raw),sha256=sha(raw)))
        print('complete',split,n,len(raw),sha(raw),flush=True)
    report=dict(schema='trnm-public-boolq-hf-revision-row-projection-v1',publisher_dataset='google/boolq',revision=REVISION,
         license='CC BY-SA 3.0',pages=sorted(receipts,key=lambda x:(x['split'],x['offset'])),projections=records,
         independent_parquet_lfs_sha256={'train':'4f028e992c0bd4df30b9f056f4946b64f5c23028034ff0ed5ea467d8538cc623',
         'validation':'52355d11524b4b874a9b9dcc278feb10f672d52c4f4eff9872e695ede59820f8'},
         exact_byte_equivalence_of_api_rows_to_parquet_not_claimed='publisher revision and independently verified file roster bind both routes; no local parquet decode claimed')
    with (args.output/'projection-identity.json').open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('source projection manifest SHA',sha((args.output/'projection-identity.json').read_bytes()))
if __name__=='__main__':main()
