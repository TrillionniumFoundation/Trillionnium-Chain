"""New, one-shot exact wheel acquisition. Never installs or imports a model.

The original v2 directory is not opened here. A separately verified copy of its
partial Torch download is resumed in this new private directory. All 47 complete
payloads must match the frozen SHA256 values before a transport cache is emitted.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import stat
import sys
import threading
import time
import traceback
import urllib.parse
import urllib.request
import zipfile

WORKFLOW = 'trnm-a04fb8df-runtime527-offline-cpu312-03'
ROOT = Path('/home/qq/chain-a04f-runtime527-wheelcache-03')
INPUT_SHA256 = '4186c3b3a81631b3c30baa2fb78b6ea4315554a0fa2dae25b36bff5d44478d47'
START = time.monotonic()
DEADLINE = START + 540
HTTP_RECORDS = []
PAYLOAD_RECORDS = []
LOCK = threading.Lock()
STOP = threading.Event()
OWNED = False
SOURCE_EXPECTED = {}
ALLOWED_HOSTS = frozenset(('download.pytorch.org','download-r2.pytorch.org','files.pythonhosted.org'))


def emit(value):
    with LOCK:
        print(json.dumps(value, sort_keys=True), flush=True)


def store(name, value):
    path = ROOT/'evidence'/name
    data = json.dumps(value, sort_keys=True, indent=2).encode()+b'\n'
    temporary = path.with_name(path.name+'.writing')
    with temporary.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary,path)


def file_sha(path, expected_bytes):
    descriptor = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size!=expected_bytes:
            raise RuntimeError('expected a stable single-link regular file of the declared size')
        hashed = hashlib.sha256()
        actual = 0
        with os.fdopen(descriptor,'rb',closefd=False) as stream:
            while actual<expected_bytes:
                block = stream.read(min(1024*1024,expected_bytes-actual))
                if not block:
                    break
                actual += len(block)
                hashed.update(block)
            if stream.read(1):
                raise RuntimeError('file grew during bounded verification')
        after = os.fstat(descriptor)
        fields = ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
        if actual!=expected_bytes or any(getattr(before,key)!=getattr(after,key) for key in fields):
            raise RuntimeError('file descriptor changed during complete verification')
        return hashed.hexdigest()
    finally:
        os.close(descriptor)


def checked_url(url):
    value = urllib.parse.urlsplit(url)
    if (value.scheme!='https' or value.hostname not in ALLOWED_HOSTS or
        value.username is not None or value.password is not None or
        value.port not in (None,443) or value.query or value.fragment):
        raise RuntimeError('unreviewed download URL or redirect')
    return url


class FrozenRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        checked_url(newurl)
        return super().redirect_request(request,fp,code,message,headers,newurl)


def check_time():
    if STOP.is_set() or time.monotonic()>=DEADLINE:
        raise TimeoutError('new acquisition deadline or peer failure')


def fetch(label, url, target, expected_bytes, expected_sha=None, byte_range=None, etag=None):
    check_time()
    started = time.monotonic()
    record = dict(label=label,url=checked_url(url),expected_bytes=expected_bytes,
        expected_sha256=expected_sha,requested_range=byte_range,body_bytes=0,
        started_utc=datetime.now(timezone.utc).isoformat(),status='RUNNING')
    hashed = hashlib.sha256()
    partial = target.with_name(target.name+'.part')
    with LOCK:
        HTTP_RECORDS.append(record)
    emit(dict(http_started={key:record[key] for key in ('label','url','expected_bytes','requested_range','started_utc')}))
    try:
        if target.exists() or target.is_symlink() or partial.exists() or partial.is_symlink():
            raise RuntimeError('acquisition target already exists; no overwrite or retry')
        headers = {'Accept-Encoding':'identity','User-Agent':'trnm-runtime527-native-exact-cache/3'}
        if byte_range is not None:
            headers.update(Range=byte_range,**{'If-Range':etag})
        opener = urllib.request.build_opener(FrozenRedirects())
        request = urllib.request.Request(url,headers=headers)
        with opener.open(request,timeout=max(0.01,min(15,DEADLINE-time.monotonic()))) as response:
            response_url = checked_url(response.geturl())
            record.update(http_status=response.status,response_url=response_url,
                first_response_seconds=time.monotonic()-started,
                headers={name:response.headers.get(name) for name in
                    ('Content-Length','Content-Range','Content-Encoding','ETag')})
            if response.headers.get('Content-Encoding') not in (None,'identity'):
                raise RuntimeError('encoded response is not the declared wheel bytes')
            if byte_range is None:
                if response.status!=200:
                    raise RuntimeError('whole wheel acquisition requires HTTP 200')
            else:
                expected_content_range='bytes '+byte_range.removeprefix('bytes=')+'/184378187'
                if response.status!=206 or response.headers.get('Content-Range')!=expected_content_range:
                    raise RuntimeError('resume response range or total differs; no full-download fallback')
                if response.headers.get('ETag')!=etag:
                    raise RuntimeError('resume representation validator differs')
            declared=response.headers.get('Content-Length')
            if declared is not None and declared!=str(expected_bytes):
                raise RuntimeError('HTTP length differs from the fixed payload boundary')
            with partial.open('xb') as destination:
                while record['body_bytes']<expected_bytes:
                    check_time()
                    block=response.read(min(1024*1024,expected_bytes-record['body_bytes']))
                    if not block:
                        break
                    record['body_bytes']+=len(block)
                    hashed.update(block)
                    destination.write(block)
                destination.flush()
                os.fsync(destination.fileno())
            if record['body_bytes']!=expected_bytes:
                raise RuntimeError('payload ended before the required exact length')
            if expected_sha is not None and hashed.hexdigest()!=expected_sha:
                raise RuntimeError('whole payload SHA256 differs from the frozen upstream hash')
        partial.rename(target)
        record.update(status='PASS',payload_sha256=hashed.hexdigest(),retained_path=str(target))
        return record
    except Exception as error:
        STOP.set()
        record.update(status='FAIL',error_type=type(error).__name__,error=str(error),
            partial_payload_sha256=hashed.hexdigest())
        raise
    finally:
        record['elapsed_seconds']=time.monotonic()-started
        emit(dict(http_completed=dict(record)))


def parallel(jobs):
    executor=ThreadPoolExecutor(max_workers=3)
    futures=[executor.submit(function,*args) for function,args in jobs]
    try:
        return [future.result() for future in as_completed(futures)]
    except Exception:
        STOP.set()
        for future in futures:
            future.cancel()
        raise
    finally:
        # Each active read has a <=15s socket timeout and observes STOP between
        # chunks. The independent HeptaRuntime 600s process-group limit remains.
        executor.shutdown(wait=True,cancel_futures=True)


def controls():
    relative=next(line.split(':',2)[2] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
    path=Path('/sys/fs/cgroup')/relative.lstrip('/')
    result=dict(path=str(path),cpu_max=(path/'cpu.max').read_text().strip(),memory_max=(path/'memory.max').read_text().strip())
    quota,period=result['cpu_max'].split()
    if quota=='max' or int(quota)>int(period) or result['memory_max']=='max' or int(result['memory_max'])>2147483648:
        raise RuntimeError('required native 1 CPU / 2 GiB supervisor boundary is absent')
    allowed=os.sched_getaffinity(0)
    os.sched_setaffinity(0,{min(allowed)})
    result['affinity']=sorted(os.sched_getaffinity(0))
    return result


def validate_input(value):
    if value['workflow_id']!=WORKFLOW or value['acquisition_root']!=str(ROOT):
        raise RuntimeError('workflow or private target identity differs')
    models=value['model_wheels']
    bootstrap=value['bootstrap']
    records=models+[bootstrap]
    if len(models)!=46 or sum(x['bytes'] for x in models)!=252321981 or len({x['name'] for x in records})!=47:
        raise RuntimeError('wrong complete model closure')
    if sum(x['bytes'] for x in records)!=254272932 or len({x['filename'] for x in records})!=47:
        raise RuntimeError('wrong total payload boundary')
    for item in records:
        if (not re.fullmatch(r'[A-Za-z0-9_.+%-]+\.whl',item['filename']) or
            not re.fullmatch('[0-9a-f]{64}',item['sha256']) or
            type(item['bytes']) is not int or item['bytes']<=0):
            raise RuntimeError('invalid frozen payload record')
        checked_url(item['url'])
        if urllib.parse.unquote(urllib.parse.urlsplit(item['url']).path.rsplit('/',1)[1])!=item['filename']:
            raise RuntimeError('payload URL filename differs')
    original=value['partial_input']
    if original['bytes']!=66846720 or original['sha256']!='b3bce149b8552aef6b9481e0ebd6c85e7c7e625ce31631baa7980eba56dc5409':
        raise RuntimeError('wrong preserved partial identity')
    ranges=value['torch_resume_ranges']
    position=original['bytes']
    if len(ranges)!=3:
        raise RuntimeError('exactly three new resume requests required')
    for index,part in enumerate(ranges):
        if part['index']!=index or part['start']!=position or part['bytes']!=part['end']-part['start']+1:
            raise RuntimeError('resume ranges overlap, leave a gap or have wrong order')
        position=part['end']+1
    if position!=184378187 or sum(x['bytes'] for x in ranges)!=117531467:
        raise RuntimeError('resume does not cover the exact remaining wheel')
    if value['maximum_network_payload_body_bytes']!=187426212:
        raise RuntimeError('wrong new acquisition body budget')
    return records


def source_integrity():
    rows=[]
    for relative,item in SOURCE_EXPECTED.items():
        row=dict(path=relative,expected_bytes=item['bytes'],expected_sha256=item['sha256'])
        try:
            path=ROOT/relative
            if path.parent.is_symlink():
                raise RuntimeError('prepared source parent changed type')
            row['actual_sha256']=file_sha(path,item['bytes'])
            row['matched']=row['actual_sha256']==item['sha256']
        except Exception as error:
            row.update(matched=False,error_type=type(error).__name__,error=str(error))
        rows.append(row)
    return dict(files=rows,all_matched=len(rows)==2 and all(row['matched'] for row in rows))


def make_archive(records):
    archive_path=ROOT/'runtime527-wheel-cache.zip'
    with zipfile.ZipFile(archive_path,'x',compression=zipfile.ZIP_STORED,allowZip64=False) as archive:
        for item in sorted(records,key=lambda x:x['filename']):
            check_time()
            path=ROOT/'wheelhouse'/item['filename']
            if file_sha(path,item['bytes'])!=item['sha256']:
                raise RuntimeError('cache payload changed before archive construction')
            info=zipfile.ZipInfo(item['filename'],date_time=(1980,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_STORED
            info.create_system=3
            info.external_attr=(stat.S_IFREG|0o600)<<16
            actual=0
            hashed=hashlib.sha256()
            with path.open('rb') as source,archive.open(info,'w') as destination:
                while actual<item['bytes']:
                    block=source.read(min(1024*1024,item['bytes']-actual))
                    if not block:
                        break
                    actual+=len(block)
                    hashed.update(block)
                    destination.write(block)
                if source.read(1):
                    raise RuntimeError('wheel grew while building transport cache')
            if actual!=item['bytes'] or hashed.hexdigest()!=item['sha256']:
                raise RuntimeError('bytes actually archived differ from the verified wheel')
    expected_bytes=254272932+sum(76+2*len(x['filename'].encode('ascii')) for x in records)+22
    if archive_path.stat().st_size!=expected_bytes:
        raise RuntimeError('deterministic stored cache ZIP shape differs')
    return dict(path=str(archive_path),bytes=expected_bytes,sha256=file_sha(archive_path,expected_bytes),
        member_count=47,compression='ZIP_STORED',payload_bytes=254272932)


def main():
    global OWNED,SOURCE_EXPECTED
    raw=sys.stdin.buffer.read(1024*1024+1)
    if len(raw)>1024*1024 or hashlib.sha256(raw).hexdigest()!=INPUT_SHA256:
        raise RuntimeError('frozen acquisition input bytes differ')
    value=json.loads(raw)
    records=validate_input(value)
    if ROOT.is_symlink() or not ROOT.is_dir() or (ROOT/'prepared.json').is_symlink():
        raise RuntimeError('new private preparation was not completed')
    prepared=json.loads((ROOT/'prepared.json').read_text())
    if prepared['workflow_id']!=WORKFLOW or prepared['input_sha256']!=INPUT_SHA256:
        raise RuntimeError('prepared workflow identity differs')
    SOURCE_EXPECTED=prepared['files']
    if set(SOURCE_EXPECTED)!={'source/acquire_runtime527_ai395_v3_once.py','source/runtime527-acquisition-native-v3-input.json'}:
        raise RuntimeError('prepared source roster differs')
    integrity=source_integrity()
    if not integrity['all_matched']:
        raise RuntimeError('prepared source bytes differ')
    if (ROOT/'started.json').exists() or (ROOT/'started.json').is_symlink():
        raise RuntimeError('this acquisition identity was already started; inspect it, never replay')
    if shutil.disk_usage(ROOT).free<2*1024**3:
        raise RuntimeError('insufficient space for the declared 1 GiB result plus transient I/O')
    environment=dict(workflow_id=WORKFLOW,python=sys.version,executable=sys.executable,
        machine=platform.machine(),libc=platform.libc_ver(),resource_controls=controls(),
        private_root=str(ROOT),free_bytes=shutil.disk_usage(ROOT).free,
        interpreter_used_for_acquisition_only=True,model_tests_executed=False,qualification=False)
    with (ROOT/'started.json').open('x') as stream:
        json.dump(dict(workflow_id=WORKFLOW,started_utc=datetime.now(timezone.utc).isoformat()),stream)
    OWNED=True
    store('environment.json',environment)
    store('source-start-integrity.json',integrity)
    for name in ('parts','wheelhouse'):
        (ROOT/name).mkdir(mode=0o700)
    partial=ROOT/'inputs/torch-partial.bin'
    original=value['partial_input']
    if file_sha(partial,original['bytes'])!=original['sha256']:
        raise RuntimeError('copied old partial differs; original source is not modified')
    store('copied-partial-validation.json',dict(bytes=original['bytes'],sha256=original['sha256'],
        copied_path=str(partial),whole_torch_wheel_verified=False))
    torch=next(x for x in records if x['name']=='torch')
    jobs=[]
    for part in value['torch_resume_ranges']:
        target=ROOT/'parts'/('torch-range-'+str(part['index'])+'.bin')
        jobs.append((fetch,('torch-resume-'+str(part['index']),value['torch_transport_url'],target,
            part['bytes'],None,f"bytes={part['start']}-{part['end']}",value['if_range_etag'])))
    parallel(jobs)
    complete=ROOT/'wheelhouse'/torch['filename']
    actual=0
    hashed=hashlib.sha256()
    sources=[partial]+[ROOT/'parts'/('torch-range-'+str(part['index'])+'.bin') for part in value['torch_resume_ranges']]
    with complete.open('xb') as destination:
        for source in sources:
            with source.open('rb') as stream:
                while True:
                    check_time()
                    block=stream.read(1024*1024)
                    if not block:
                        break
                    actual+=len(block)
                    if actual>torch['bytes']:
                        raise RuntimeError('resumed wheel exceeds the complete payload boundary')
                    hashed.update(block)
                    destination.write(block)
        destination.flush()
        os.fsync(destination.fileno())
    if actual!=torch['bytes'] or hashed.hexdigest()!=torch['sha256']:
        raise RuntimeError('resumed complete Torch wheel SHA256 does not match the upstream payload')
    PAYLOAD_RECORDS.append(dict(name='torch',filename=torch['filename'],bytes=actual,sha256=hashed.hexdigest(),
        verified=True,source='copied-frozen-partial-plus-three-confirmed-ranges'))
    emit(dict(complete_torch_payload=PAYLOAD_RECORDS[-1]))
    others=[item for item in records if item['name']!='torch']
    parallel([(fetch,(item['name'],item['url'],ROOT/'wheelhouse'/item['filename'],item['bytes'],item['sha256'])) for item in others])
    for item in others:
        observed=file_sha(ROOT/'wheelhouse'/item['filename'],item['bytes'])
        if observed!=item['sha256']:
            raise RuntimeError('retained complete payload changed: '+item['name'])
        PAYLOAD_RECORDS.append(dict(name=item['name'],filename=item['filename'],bytes=item['bytes'],sha256=observed,
            verified=True,source='complete-official-wheel'))
    if len(PAYLOAD_RECORDS)!=47 or sum(x['bytes'] for x in PAYLOAD_RECORDS)!=254272932:
        raise RuntimeError('complete cache roster differs')
    if len(HTTP_RECORDS)!=49 or sum(x['body_bytes'] for x in HTTP_RECORDS)!=187426212:
        raise RuntimeError('actual new HTTP body accounting differs')
    return make_archive(records)


if __name__=='__main__':
    archive=None
    failure=None
    try:
        archive=main()
    except Exception as error:
        STOP.set()
        failure=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        emit(dict(failure=failure))
    summary=dict(schema='trnm-runtime527-native-acquisition-result-v3',workflow_id=WORKFLOW,
        status='PASS' if archive and not failure else 'FAIL',cache_ready=bool(archive and not failure),
        elapsed_seconds=time.monotonic()-START,input_sha256=INPUT_SHA256,archive=archive,failure=failure,
        expected_payload_count=47,verified_payload_count=len(PAYLOAD_RECORDS),
        expected_complete_payload_bytes=254272932,expected_new_network_body_bytes=187426212,
        actual_new_network_body_bytes=sum(x.get('body_bytes',0) for x in HTTP_RECORDS),
        package_installation_executed=False,model_tests_executed=False,qualification=False,
        original_v2_directory_written_by_this_process=False,original_campaign_executed=False,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if OWNED:
        integrity=source_integrity()
        summary['prepared_source_end_integrity']=integrity['all_matched']
        size=sum(path.stat().st_size for path in ROOT.rglob('*') if path.is_file() and not path.is_symlink())
        summary.update(private_bytes_before_evidence=size,final_disk_budget_bytes=1073741824,
            disk_is_post_run_check_not_quota=True,within_disk_budget=size+2*1024**2<=1073741824)
        if not integrity['all_matched'] or not summary['within_disk_budget']:
            summary.update(status='FAIL',cache_ready=False)
        store('source-end-integrity.json',integrity)
        store('acquisition-evidence.json',dict(summary=summary,http_records=HTTP_RECORDS,payloads=PAYLOAD_RECORDS))
        store('acquisition-summary.json',summary)
    emit(summary)
    sys.exit(0 if summary['cache_ready'] else 1)
