#!/usr/bin/env python3
"""Acquire exact locked public crate archives in a task-private cache."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib, io, json, os, re, sys, tarfile, time, tomllib
from pathlib import Path, PurePosixPath
import urllib.request

ROOT=Path('/home/qian-qi/trnm-6e512-integration-bridge-01')
LOCK=ROOT/'checkout/integrations/hepta-selected-cell-source-v1/Cargo.lock'
LOCK_SHA='abae3c91c4ec1a498ead142b8afa925ef5a14ed0c6eaf9971e6910ff2bf1d350'
CACHE=ROOT/'cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f'
REGISTRY='registry+https://github.com/rust-lang/crates.io-index'

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, newurl):
        raise ValueError('crate redirects are not accepted')

def main():
    evidence=ROOT/'archive-acquisition-evidence';evidence.mkdir(exist_ok=False)
    began=time.monotonic();deadline=began+240
    data=LOCK.read_bytes()
    if hashlib.sha256(data).hexdigest()!=LOCK_SHA:raise ValueError('lock drift')
    lock=tomllib.loads(data.decode())
    allow=json.loads((ROOT/'registry-allowlist.json').read_text())
    allowed={(r['name'],r['version'],r['source']):r['checksum'] for r in allow['entries']}
    rows=[];existing=[]
    for row in lock['package']:
        if 'source' not in row:continue
        if row['source']!=REGISTRY or allowed.get((row['name'],row['version'],row['source']))!=row['checksum']:
            raise ValueError('package outside original fixed allowlist')
        if not re.fullmatch(r'[A-Za-z0-9_-]+',row['name']) or not re.fullmatch(r'[A-Za-z0-9.+_-]+',row['version']):
            raise ValueError('package name/version syntax')
        path=CACHE/(row['name']+'-'+row['version']+'.crate')
        if path.exists():
            if path.is_symlink() or not path.is_file() or path.stat().st_nlink!=1 or path.stat().st_size>16<<20:raise ValueError('existing cache shape')
            if hashlib.sha256(path.read_bytes()).hexdigest()!=row['checksum']:raise ValueError('existing cache mismatch')
            existing.append({'name':row['name'],'version':row['version'],'checksum':row['checksum']})
        else:rows.append(row)
    if len(rows)>80:raise ValueError('missing package count bound')
    outcomes=[]
    def fetch(row):
        filename=row['name']+'-'+row['version']+'.crate'
        url='https://static.crates.io/crates/'+row['name']+'/'+filename
        record={'name':row['name'],'version':row['version'],'checksum':row['checksum'],'url':url}
        started=time.monotonic()
        try:
            if started>=deadline:raise TimeoutError('original total deadline')
            opener=urllib.request.build_opener(NoRedirect())
            req=urllib.request.Request(url,headers={'User-Agent':'Trillionnium-source-qualification/1'})
            with opener.open(req,timeout=min(30,deadline-started)) as response:
                if response.status!=200 or response.geturl()!=url:raise ValueError('unexpected HTTP identity')
                data=response.read((16<<20)+1)
            if len(data)>16<<20 or hashlib.sha256(data).hexdigest()!=row['checksum']:raise ValueError('archive size/checksum mismatch')
            unpacked=0
            with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as archive:
                for member in archive:
                    p=PurePosixPath(member.name)
                    if p.is_absolute() or '..' in p.parts or not p.parts or p.parts[0]!=row['name']+'-'+row['version'] or not (member.isfile() or member.isdir()):raise ValueError('archive path/type')
                    unpacked+=member.size
                    if unpacked>128<<20:raise ValueError('single archive expansion bound')
            staged=evidence/(filename+'.verified')
            with staged.open('xb') as out:out.write(data)
            os.link(staged,CACHE/filename);staged.unlink()
            record.update(status='VERIFIED_ACQUIRED',bytes=len(data),unpacked_bytes=unpacked)
        except Exception as e:record.update(status='FAILED',error=repr(e))
        record['elapsed_seconds']=time.monotonic()-started
        return record
    with ThreadPoolExecutor(max_workers=4) as pool:
        for future in as_completed([pool.submit(fetch,r) for r in rows]):
            outcomes.append(future.result())
            (evidence/'progress.json').write_text(json.dumps(outcomes,indent=2)+'\n')
    successful=[r for r in outcomes if r['status']=='VERIFIED_ACQUIRED']
    state={'schema':'trnm.integration.fixed-lock-acquisition.v1','lock_sha256':LOCK_SHA,
           'status':'PASS' if len(successful)==len(rows) else 'FAILED','initially_present':len(existing),
           'missing_count':len(rows),'acquired_count':len(successful),'failed_count':len(rows)-len(successful),
           'downloaded_bytes':sum(r['bytes'] for r in successful),'potential_unpacked_bytes':sum(r['unpacked_bytes'] for r in successful),
           'elapsed_seconds':time.monotonic()-began,'outcomes':sorted(outcomes,key=lambda r:(r['name'],r['version'])),
           'lock_unchanged':hashlib.sha256(LOCK.read_bytes()).hexdigest()==LOCK_SHA,'shared_cache_modified':False,
           'registry_index_modified':False,'toolchain_downloaded':False,'tests_executed':0}
    if state['downloaded_bytes']>128<<20 or state['potential_unpacked_bytes']>512<<20 or not state['lock_unchanged']:state['status']='FAILED_BOUND_OR_IDENTITY'
    (evidence/'result.json').write_text(json.dumps(state,indent=2)+'\n')
    print(json.dumps({k:v for k,v in state.items() if k!='outcomes'}))
    return 0 if state['status']=='PASS' else 2

if __name__=='__main__':sys.exit(main())
