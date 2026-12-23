from pathlib import Path, PurePosixPath
import base64,hashlib,io,json,re,tarfile,time
root=Path('/tmp/chain-audit-0fcd639f67e3/native-v1')
capture=json.loads((root/'transport-capture.json').read_text())
def digest(data): return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
def write_new(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f: f.write(data)
def write_json(path,value): write_new(path,(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode())
chunk=capture['archive_binary_chunk']; info=capture['remote_archive_file_info']; remote=capture['remote_transfer_receipt']
raw=base64.b64decode(chunk['data_base64'],validate=True)
identity=digest(raw)
assert chunk['eof'] is True and chunk['offset']==0 and chunk['next_offset']==info['size']==len(raw)
assert chunk['version']==info['version']
assert identity['sha256']==chunk['chunk_sha256']==info['sha256']==remote['sha256']
assert identity['bytes']==remote['bytes']
write_new(root/'native-candidate-v1.tar.gz',raw)
members={}
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as tf:
    for entry in tf.getmembers():
        rel=PurePosixPath(entry.name)
        assert entry.isfile() and not rel.is_absolute() and '..' not in rel.parts
        assert entry.name not in members and entry.size<=1024*1024
        stream=tf.extractfile(entry); assert stream is not None
        data=stream.read(); assert len(data)==entry.size
        members[entry.name]=data
assert sum(map(len,members.values()))<32*1024*1024
manifest=json.loads(members['remote-manifest.json'])
assert digest(members['remote-manifest.json'])==remote['manifest']
assert set(members)==set(manifest['files'])|{'remote-manifest.json'}
for rel,expected in manifest['files'].items(): assert digest(members[rel])==expected,rel
for rel,data in members.items(): write_new(root/rel,data)
write_json(root/'remote-transfer-receipt.json',remote)
job_receipts={}
for job_id,job in {**capture['jobs'],capture['archive_job']['job_id']:capture['archive_job']}.items():
    dest=root/'jobs'/job_id
    state=job['status']; read=job['read']
    assert state['output_complete'] is True and state['output_durable'] is True
    assert state['state'] in ('succeeded','failed')
    streams={}
    for name in ('stdout','stderr'):
        s=read[name]; data=bytes.fromhex(s['bytes_hex'])
        assert s['offset']==0 and s['eof'] is True and s['next_offset']==s['size']==len(data)
        assert state['log_bytes'][name]['stored']==len(data) and state['log_truncated'][name] is False
        assert data.decode('utf-8')==s['text']
        write_new(dest/(name+'.txt'),data)
        streams[name]=digest(data)
    write_json(dest/'status.json',state)
    write_json(dest/'read.json',read)
    job_receipts[job_id]={'state':state['state'],'exit_code':state['exit_code'],'output_complete':True,'output_durable':True,'streams':streams}
stages=['account-query','readback-final-write','readback-cancellation','readback-roles','error-classification','active-state-integration']
test_results=[]
for stage in stages:
    p=root/'node-epoch-candidate-v1'
    stdout=(p/(stage+'.stdout')).read_text()
    meta=json.loads((p/(stage+'.json')).read_text())
    matches=re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;',stdout)
    assert len(matches)==1
    passed,failed,ignored=map(int,matches[0])
    assert meta['exit_code']==0 and meta['passed'] is True and passed==meta['expected_tests'] and failed==ignored==0
    test_results.append({'stage':stage,'passed':passed,'failed':failed,'ignored':ignored})
assert sum(v['passed'] for v in test_results)==21
p=root/'node-epoch-candidate-v1'
clippy=json.loads((p/'clippy.json').read_text())
clippy_stderr=(p/'clippy.stderr').read_text()
assert clippy['exit_code']==101 and clippy['passed'] is False
assert 'vectors/header.bin' in clippy_stderr and 'vectors/work.bin' in clippy_stderr and 'No such file or directory' in clippy_stderr
assert job_receipts['1a2a283a5b0-d253-124f1']['state']=='failed'
assert job_receipts['1a2a2962176-d253-1273c']['state']=='failed'
assert job_receipts['1a2a297cb4f-d253-12763']['state']=='succeeded'
receipt={
 'schema':'native-v1-local-retrieval-receipt-v1','created_unix_seconds':time.time(),
 'operation':'Archive and verify previously executed outputs; no Native tests rerun; no repository changes.',
 'remote_archive':remote['archive_path'],'archive_version':info['version'],
 'local_archive':str(root/'native-candidate-v1.tar.gz'),'archive_identity':identity,
 'all_remote_files_match':True,'remote_file_count':len(manifest['files']),
 'source_unchanged_during_remote_archive':remote['source_unchanged_during_archive'],
 'jobs':job_receipts,'observed_test_results':test_results,'total_native_tests_passed':21,
 'native_candidate_job_overall_state':'failed','clippy_exit_code':101,
 'clippy_failure':'Two include_bytes! files absent in sparse checkout: formal/pon-nakamoto-v1/vectors/header.bin and work.bin.',
 'subsequent_fixture_restore_job':'1a2a297cb4f-d253-12763',
 'first_failed_fixture_restore_job':'1a2a2962176-d253-1273c',
 'restored_fixtures_receipt':'fixed-original-fixtures.json',
 'claim_boundary':'Does not establish later Clippy, HIA native-feature qualification, throughput, or deployment readiness.',
 'files':{str(p.relative_to(root)):digest(p.read_bytes()) for p in sorted(root.rglob('*')) if p.is_file()}
}
write_json(root/'retrieval-receipt.json',receipt)
print(json.dumps({k:receipt[k] for k in ('archive_identity','all_remote_files_match','remote_file_count','total_native_tests_passed','native_candidate_job_overall_state','clippy_exit_code')},indent=2))
print('fixture receipt structure:',json.dumps(json.loads((root/'fixed-original-fixtures.json').read_text()),ensure_ascii=False)[:10000])
