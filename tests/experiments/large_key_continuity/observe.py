#!/usr/bin/env python3
"""Run each unmodified capacity regression under an independent progress monitor."""
import argparse,hashlib,json,os,shutil,sqlite3,subprocess,tempfile,time
from pathlib import Path
CASES=['store::continuity_tests::actual_65536_key_native_chain_rejects_growth_keeps_nonce_and_reopens','store::continuity_tests::actual_capacity_reclaimed_after_refund_admits_new_account_and_reorganizes']
PIN='660e56ddb933c9a30740599d86ea932d07dc6f5e'
BINARY='a91e6c568a24d842ea755d9415519349961bd2b90aebe41b0636045ea42ad4b9'
def digest(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def sqlite_stamp(root):
    return [(p.name,p.stat().st_size,p.stat().st_mtime_ns) for p in sorted(root.glob('native.sqlite*')) if p.name in ('native.sqlite','native.sqlite-wal') and p.is_file()]
def observe_copy(root,base):
    stamp=sqlite_stamp(root)
    if not stamp:return None
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        dest=Path(tmp)/'native.sqlite'
        for name,_,_ in stamp:shutil.copyfile(root/name,dest.parent/name)
        if stamp!=sqlite_stamp(root):return None
        db=sqlite3.connect(dest.as_uri()+'?mode=ro',uri=True,timeout=0)
        try:
            db.execute('pragma query_only=on')
            active=db.execute('select generation,state_slot,height,lower(hex(tip)),lower(hex(state_root)) from active join blocks on tip=id').fetchone()
            if not active:return None
            gen,slot,h,tip,root_id=active
            total,high=db.execute('select count(*),max(height) from blocks').fetchone()
            rowcount,account_count,rewards=db.execute("select count(*),sum(key like 'account:%'),sum(key like 'reward:%') from kv where slot=?",(slot,)).fetchone()
            quota=[json.loads(r[0]) for r in db.execute("select value from kv where slot=? and key like 'quota:%'",(slot,))]
            reorg=db.execute('select generation,cursor,done from reorg').fetchone()
            return {'height':h,'generation':gen,'tip':tip,'state_root':root_id,'blocks_with_genesis':total,'max_admitted_height':high,'keys':rowcount,'accounts':account_count,'rewards':rewards,'quota':[(q['status'],q['remaining']) for q in quota],'reorg':reorg}
        finally:db.close()
def metrics(pid):
    stat=Path('/proc')/str(pid)/'stat'
    values=stat.read_text().split(') ')[-1].split()
    return {'cpu_seconds':round((int(values[11])+int(values[12]))/os.sysconf('SC_CLK_TCK'),3),'rss_kib':int(values[21])*os.sysconf('SC_PAGE_SIZE')//1024}
def run(binary,package,reader,base,output,i):
    case=CASES[i-1]
    log=output/f'test-{i}.log'
    next_poll=5
    observation=None
    last_seen=None
    count=0
    stop=None
    start=time.monotonic()
    last_progress=0
    argv=[str(binary),'--exact','--test-threads=1',case]
    with tempfile.TemporaryDirectory(dir=base,prefix='continuity-') as instance:
        env=dict(os.environ,TMPDIR=instance)
        env.pop('MALLOC_CONF',None)
        with log.open('xb') as out,(output/f'progress-{i}.jsonl').open('x') as journal:
            proc=subprocess.Popen(argv,cwd=package,env=env,stdout=out,stderr=subprocess.STDOUT)
            try:
                while proc.poll() is None:
                    try:proc.wait(timeout=next_poll)
                    except subprocess.TimeoutExpired:pass
                    if proc.poll() is not None:break
                    elapsed=round(time.monotonic()-start,3)
                    event={'seconds':elapsed}
                    try:event.update(metrics(proc.pid))
                    except (OSError,ValueError,IndexError):event['metrics_not_sampled']=True
                    candidates=list(Path(instance).glob('.tmp*/native.sqlite'))
                    if len(candidates)==1:
                        try:
                            dbdir=candidates[0].parent
                            stamp=sqlite_stamp(dbdir)
                            if stamp!=last_seen:
                                current=observe_copy(dbdir,base)
                                if current is not None:
                                    last_seen=stamp
                                    if current!=observation:
                                        last_progress=elapsed
                                        observation=current
                                        count+=1
                                        event['committed']=current
                                        print('case',i,'at',elapsed,'s, active',current['height'],'admitted',current['max_admitted_height'],'generation',current['generation'],'rows',current['keys'],flush=True)
                        except (OSError,sqlite3.Error,ValueError) as exc:event['snapshot_skipped']=type(exc).__name__
                    journal.write(json.dumps(event,sort_keys=True)+'\n')
                    journal.flush()
                    if elapsed-last_progress>210:stop='no newly observed durable transition for 210 seconds'
                    if elapsed>1500:stop='absolute observation bound of 1500 seconds'
                    if stop:
                        proc.terminate()
                        try:proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:proc.kill();proc.wait()
                        break
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        elapsed=round(time.monotonic()-start,3)
        checked=subprocess.run(['python3',reader,log,'--test',case],capture_output=True,text=True)
        approved=checked.returncode==0
        if approved:
            record=json.loads(checked.stdout)
            assert record['test']==case and record['result']=='PASS'
        summary={'commit':PIN,'selector':case,'binary_sha256':digest(binary),'test_log_sha256':digest(log),'samples_sha256':digest(output/f'progress-{i}.jsonl'),'native_exit':proc.returncode,'reader_exit':checked.returncode,'test_passed':proc.returncode==0 and approved and not stop,'stop_reason':stop,'wall_seconds':elapsed,'observed_state_transitions_including_initial':count,'argv':['<binary>']+argv[1:]}
        (output/f'case-{i}.json').write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n')
        print('completed',summary,flush=True)
        assert summary['binary_sha256']==BINARY
    return summary['test_passed']
def main():
    p=argparse.ArgumentParser()
    for key in ('binary','package','reader','scratch','output'):p.add_argument(key,type=Path)
    a=p.parse_args()
    binary,package,reader,base,output=[v.resolve() for v in (a.binary,a.package,a.reader,a.scratch,a.output)]
    assert digest(binary)==BINARY
    data=reader.read_bytes()
    assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()=='277137b9e6ced74e9ec81061040ebfbb3949ffaf'
    assert shutil.disk_usage(base).free>180*1024*1024
    output.mkdir(exist_ok=False)
    result=[run(binary,package,reader,base,output,i) for i in [1,2]]
    return int(not all(result))
if __name__=='__main__':raise SystemExit(main())
