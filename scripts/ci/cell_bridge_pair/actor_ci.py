#!/usr/bin/env python3
"""Fresh public engineering tests. Run only on an empty, disposable Ubuntu 24.04 runner."""
from hashlib import sha1, sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import fromstring
import argparse
import json
import os
import re
import subprocess
import sys
import time
import tomllib

HEPTA='34eacaec1c94032f4980807e4a6f7c3516a7dafc'
CHAIN='660e56ddb933c9a30740599d86ea932d07dc6f5e'
ROOT={HEPTA:'fdfed48155d664ef3f56c84a6972f2d746e46587',CHAIN:'2cf04cbc100c84c59eb8c834532816dcbf116673'}
RUST='ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96'
CARGO='30a34c6821b57de0aaec83a901aca39f88f6778c'
NEXT='9849ad24192005e6bea8180681ceb80686fcd5ee'
HOST='x86_64-unknown-linux-gnu'
LIB='codex-hepta-agentd'
SOURCE='codex-rs/hepta-agentd/src/'
CAPTURE='scripts/capture_cell_learning_completion.py'
READER='scripts/test_cell_learning_completion_join.py'
FIXTURE='evidence/cell-learning-completion-20261108/native-readbacks'
ACTOR_NAMES=['neuron_generation_runtime::tests::update::adopted_learning::updated_actor_rechecks_current_withdrawal_and_revocation',
 'neuron_generation_runtime::tests::update::adopted_learning::updated_candidate_uses_original_actor_and_recovers_without_another_reset',
 'neuron_generation_runtime::tests::update::learning::ordinary_actor_reads_actual_use_and_cold_recovery_without_reexecution',
 'neuron_generation_runtime::tests::update::learning::running_actor_refuses_current_withdrawal_and_revocation',
 'neuron_generation_runtime::tests::update::learning::unpublished_actor_refuses_learning_readback_and_keeps_transport_errors']
READER_NAMES=['test_acknowledged_output_does_not_invent_model_stop_or_episode_end',
 'test_another_distinct_next_run_is_not_the_observed_original_run',
 'test_capture_refuses_missing_or_duplicate_native_completion',
 'test_changed_prior_evidence_is_refused_after_attacker_rehashes_every_receipt',
 'test_cli_requires_all_five_materials_and_their_separate_pins',
 'test_completed_bytes_require_exact_pin_and_bounded_original_codec',
 'test_extra_rehashed_next_use_cannot_complete_twice',
 'test_final_journal_and_use_fields_must_match_original_actor_after_rehash',
 'test_final_stage_still_requires_original_actor_predecessor_and_time',
 'test_foreign_original_completed_checkpoint_is_refused',
 'test_original_native_terminal_bytes_bind_retained_and_adopted_use',
 'test_original_pending_output_is_refused_even_with_completed_checkpoint',
 'test_selection_cut_cannot_stand_in_for_final_receipt']
READER_BLOBS={'scripts/capture_cell_learning_completion.py': 'cc5d2dd2b50b7b8646db47839b8c08727687ee58',
 'scripts/cell_adoption_readback.py': '73d0b637bd4877a14588b9bc6f7575712cd1611d',
 'scripts/cell_learning_completion_join.py': 'b7b359a5bcb71fca7a355182e0317e28d7af932f',
 'scripts/cell_learning_iteration_join.py': '17a89ecc7d99d6a703854e5944c55db0ca86bfd5',
 'scripts/cell_learning_scope_join.py': '5e1fdb9d04ecc5e484317f525f6cee9de3bcf9fc',
 'scripts/test_cell_learning_completion_join.py': '149064d957c90d5e7b29eeec99afb5c9599bd6e7',
 'scripts/test_cell_learning_iteration_join.py': '1e2ea3f221b304c8a296f666059e4718dda9d053'}
SELECT=' | '.join('test(='+k+')' for k in ACTOR_NAMES)
ARGS=['-p',LIB,'--lib','--locked','--offline','--retries','0','--no-capture','--show-progress','none','-E',SELECT]


class Stop(Exception):
    pass


def need(ok,reason):
    if not ok:
        raise Stop(reason)


def sha(data):
    return sha256(data).hexdigest()


def blob(raw):
    return sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()


def run(cwd,env,*args,timeout=120,emit=False):
    start=time.monotonic()
    child=subprocess.run(args,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT,timeout=timeout)
    if emit:
        print(json.dumps(dict(phase=emit,exit=child.returncode,seconds=round(time.monotonic()-start,2),
                              output_sha256=sha(child.stdout),bytes=len(child.stdout))),file=sys.stderr,flush=True)
    if child.returncode and emit:
        # Restrict diagnostics to counts and fixed categories.
        terms=('failed to get', 'failed to download', 'failed to fetch', 'could not compile',
               'no space left', 'linking with', 'permission denied', 'not found',
               'no tests to run', 'unexpected argument', 'failed to run custom build',
               'test run failed', 'failed to load', 'could not find', 'unknown option')
        codes=re.findall(r'error\[(E[0-9]{4})\]',child.stdout.decode(errors='replace'))
        print(json.dumps(dict(categories=[t for t in terms if t.encode() in child.stdout.lower()],
                              compiler_codes=sorted(set(codes)))),file=sys.stderr,flush=True)
    need(child.returncode==0, str(emit or args[0])+' failed with '+str(child.returncode))
    return child.stdout


def git(repo,env,*args):
    return run(repo,env,'git','--no-lazy-fetch',*args)


def sources(repo,env,ref,*paths):
    need(git(repo,env,'rev-parse',ref+'^{tree}').decode().strip()==ROOT[ref],'Git root')
    records={}
    for row in git(repo,env,'ls-tree','-rz',ref,'--',*paths).split(b'\0'):
        if row:
            left,name=row.split(b'\t',1)
            mode,kind,h=left.decode().split()
            need(kind=='blob' and mode in ('100644','100755','120000'),'Git mode')
            records[name.decode()]=(mode,h)
    return records


def snapshot(repo,env,entries):
    need(git(repo,env,'rev-parse','HEAD').decode().strip()==HEPTA,'worktree HEAD')
    need(len(entries)==11190 and not git(repo,env,'status','--porcelain=v1','--untracked-files=all','--ignored'),
         'tracked source inventory')
    observed=[]
    for p,(mode,h) in sorted(entries.items()):
        f=repo/p
        if mode=='120000':
            need(f.is_symlink(),'source symlink')
            raw=os.fsencode(os.readlink(f))
        else:
            need(f.is_file() and not f.is_symlink() and bool(f.stat().st_mode&0o111)==(mode=='100755'),'source mode')
            raw=f.read_bytes()
        need(blob(raw)==h,'tracked source content')
        observed.append([p,mode,sha(raw)])
    return sha(json.dumps(observed,separators=(',',':')).encode())


def static_check(repo,reader,env,temp):
    entries=sources(repo,env,HEPTA)
    need(len(entries)==11190,'Git entries')
    def get(p):
        data=git(repo,env,'cat-file','blob',entries[p][1])
        need(blob(data)==entries[p][1],'Git blob')
        return data
    for p,pin in READER_BLOBS.items():
        need(blob((reader/p).read_bytes())==pin,'reader source')
    need(sorted(re.findall(r'^    def (test_\w+)\(',(reader/READER).read_text(),re.M))==READER_NAMES,'reader declarations')
    lock=get('codex-rs/Cargo.lock')
    need(sha(lock)=='4165307bb6c41d08e6c1c362060f2a958c8200ea43fdab2b8b1e6220ad82b55c','lock')
    need(tomllib.loads(get('codex-rs/rust-toolchain.toml').decode())['toolchain']['channel']=='1.96.0','toolchain')
    need(b'NEXTEST_PROFILE=local' in get('justfile') and b'run-nextest.py' in get('justfile'),'Just wrapper')
    need(b'#[cfg(unix)]\n#[path = "neuron_generation_update_runtime_tests.rs"]\nmod update;' in
         get(SOURCE+'neuron_generation_runtime_tests.rs'),'Unix entry')
    mods=get(SOURCE+'neuron_generation_update_runtime_tests.rs')
    for key in ACTOR_NAMES:
        module,leaf=key.split('::')[-2:]
        name='neuron_generation_'+('learning_runtime' if module=='learning' else 'adopted_learning')+'_tests.rs'
        need(f'#[path = "{name}"]\nmod {module};'.encode() in mods and
             get(SOURCE+name).count(f'#[tokio::test]\nasync fn {leaf}('.encode())==1,'actor declaration')
    helper=get(SOURCE+'neuron_generation_learning_readback_test_support.rs')
    need(helper.count(b'HEPTA_GENERATION_LEARNING_READBACK_STDOUT')==2,'native markers')
    # Ask the pinned owner wrapper how it would select metadata. No Cargo call here.
    mirror=temp/'declared'
    for p in ('scripts/run-nextest.py','codex-rs/.config/nextest.toml'):
        (mirror/p).parent.mkdir(parents=True,exist_ok=True)
        (mirror/p).write_bytes(get(p))
    check_code=('import runpy,sys,pathlib; fn=runpy.run_path("scripts/run-nextest.py")["use_scoped_metadata"]; '
                'sys.exit(0 if fn(sys.argv[1:],pathlib.Path("codex-rs")) else 1)')
    run(mirror,env,sys.executable,'-I','-B','-c',check_code,*ARGS)
    return entries


def selected_reader(repo,reader,env):
    files=sources(repo,env,CHAIN,*READER_BLOBS)
    need({p:h for p,(_,h) in files.items()}==READER_BLOBS,'Chain input identity')
    for p,h in READER_BLOBS.items():
        target=reader/p
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(git(repo,env,'cat-file','blob',h))


def fetch(repo,env,ref):
    repo.mkdir()
    run(repo,env,'git','init','-q')
    name='hepta-private-ci' if ref==HEPTA else 'Trillionnium-Chain'
    run(repo,env,'git','remote','add','origin','https://github.com/TrillionniumFoundation/'+name+'.git')
    if ref==CHAIN:
        run(repo,env,'git','config','remote.origin.promisor','true')
        run(repo,env,'git','config','remote.origin.partialclonefilter','blob:none')
    extra=[] if ref==HEPTA else ['--filter=blob:none']
    run(repo,env,'git','fetch','--no-tags','--depth=1',*extra,'origin',ref,timeout=720,emit='source '+name)
    if ref==HEPTA:
        run(repo,env,'git','checkout','--detach',ref,timeout=300)
    else:
        run(repo,env,'git','fetch','--no-tags','--no-write-fetch-head','--filter=blob:none','origin',
            *READER_BLOBS.values(),timeout=300,emit='seven public Chain inputs')


def report_paths(work, target):
    # Nextest's default store is relative to the workspace. The Cargo output
    # directory is explicitly separate on this runner.
    return {'workspace': work/'target/nextest/local/junit.xml',
            'cargo': target/'nextest/local/junit.xml'}


def fresh_junit(paths, destination):
    found=[key for key,path in paths.items() if path.is_file()]
    need(len(found)==1,'missing or multiple fresh JUnit files')
    key=found[0]
    src=paths[key]
    need(not destination.exists() and not src.is_symlink() and
         not any(d.is_symlink() for d in list(src.parents)[:3]),'JUnit path')
    need(0<src.stat().st_size<=4*1024**2,'JUnit size')
    src.rename(destination)
    if key=='workspace':
        # The pre-run snapshot requires a pristine checkout. Remove only
        # empty generated directories. Keep unrelated files visible to Git.
        for directory in list(src.parents)[:3]:
            if any(directory.iterdir()):
                break
            directory.rmdir()
    return key,destination.read_bytes()


def verify_native(log,xml):
    need(len(log)<=64*1024**2 and len(xml)<=4*1024**2,'output size')
    text=log.decode()
    names=re.findall(r'^\s*PASS\s+\[[^\]]+\]\s+codex-hepta-agentd\s+(\S+)\s*$',text,re.M)
    total=re.findall(r'Summary .*? (\d+) tests run: (\d+) passed, (\d+) skipped',text)
    print(json.dumps(dict(nextest_pass_lines=len(names), summary_count=len(total),
                          expected_actors_observed=sorted(names)==ACTOR_NAMES)),file=sys.stderr,flush=True)
    need(sorted(names)==ACTOR_NAMES and len(total)==1 and total[0][:2]==('5','5'),'nextest roster and summary')
    # Other platform-specific tests can change this count. Require the runner and libtest to agree.
    skipped=int(total[0][2])
    filtered=re.findall(r'^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out;',text,re.M)
    need(filtered==[str(skipped+4)]*5,'single-binary libtest case counts')
    need(b'<!DOCTYPE' not in xml.upper() and b'<!ENTITY' not in xml.upper(),'JUnit type')
    root=fromstring(xml)
    need(root.tag=='testsuites' and root.get('tests')=='5' and
         all(root.get(k)=='0' for k in ('errors','failures','skipped')),'JUnit counts')
    cases=list(root.iter('testcase'))
    need(sorted(c.get('name') for c in cases)==ACTOR_NAMES and all(c.get('classname')==LIB for c in cases) and
         not any(t.tag in {'error','failure','skipped','flakyFailure','flakyError','rerunFailure','rerunError'}
                 for t in root.iter()),'JUnit cases')
    ids=re.findall(r'Nextest run ID (\S+) with nextest profile: local',text)
    need(ids==[root.get('uuid')],'nextest identity')
    return dict(passed=5,skipped=skipped,run_id=ids[0],log_sha256=sha(log),junit_sha256=sha(xml))


def capture_and_read(reader,env,log):
    raw=reader/'new.stdout'
    raw.write_bytes(log)
    records=reader/FIXTURE
    run(reader,env,sys.executable,'-B',CAPTURE,'--native-source',HEPTA,'--log',str(raw),
        '--output',str(records),emit='capture fresh test output')
    manifest=(records/'fixture-manifest.json').read_bytes()
    f=json.loads(manifest)
    need(f['source_log_sha256']==sha(log) and f['native_source']==HEPTA and
         (records/'native.stdout').read_bytes()==log and len(list(records.iterdir()))==32 and
         sum(len(r['captures']) for r in f['exports'].values())==10 and
         f['pins_are_fixture_derived'] is True and f['qualification']=='HOLD_NO_GO','fresh export inventory')
    result=run(reader,env,sys.executable,'-B',READER,'-v',emit='thirteen original reader cases')
    names=re.findall(r'^(test_\w+) \(__main__\.CompletedNativeLearningTests\.\1\) \.\.\. ok$',result.decode(),re.M)
    need(sorted(names)==READER_NAMES and b'Ran 13 tests' in result and result.rstrip().endswith(b'OK'),'reader names')
    need(all(blob((reader/p).read_bytes())==h for p,h in READER_BLOBS.items()),'post-run reader sources')
    return dict(passed=13,manifest_sha256=sha(manifest),log_sha256=sha(result),fixtures=32,markers=10)


def hosted(temp,env,toolbin):
    need(sys.platform=='linux' and os.uname().machine=='x86_64','Linux x86-64 required')
    repo,chain,reader=temp/'hepta',temp/'chain',temp/'reader'
    fetch(repo,env,HEPTA)
    fetch(chain,env,CHAIN)
    selected_reader(chain,reader,env)
    entries=static_check(repo,reader,env,temp)
    before=snapshot(repo,env,entries)
    work=repo/'codex-rs'
    env=dict(env,PATH=str(toolbin)+':/usr/local/bin:/usr/bin:/bin',CARGO_HOME=str(temp/'cargo'),
             CARGO_TARGET_DIR=str(temp/'target'),CARGO_BUILD_JOBS='2',CARGO_INCREMENTAL='0',
             CARGO_TERM_COLOR='never',CARGO_PROFILE_TEST_DEBUG='0',CARGO_PROFILE_DEV_DEBUG='0')
    for tool,expected in [('rustc',RUST),('cargo',CARGO)]:
        output=run(work,env,tool,'-Vv').decode()
        need('commit-hash: '+expected in output and 'host: '+HOST in output and 'release: 1.96.0' in output,tool)
    need(run(work,env,'just','--version').strip()==b'just 1.46.0','Just version')
    need('commit-hash: '+NEXT in run(work,env,'cargo','nextest','--version').decode(),'Nextest version')
    run(work,env,'cargo','fetch','--locked','--target',HOST,timeout=1200,emit='fetch locked dependencies')
    env.update(CARGO_NET_OFFLINE='true',HEPTA_GENERATION_LEARNING_READBACK_STDOUT='1')
    paths=report_paths(work,temp/'target')
    need(not (work/'target').exists() and
         all(not p.exists() and not p.is_symlink() for p in paths.values()),'earlier target or JUnit')
    log=run(work,env,'just','test',*ARGS,timeout=5400,emit='execute five original actors')
    origin,xml=fresh_junit(paths,temp/'actor-junit.xml')
    print(json.dumps(dict(junit_location=origin,junit_bytes=len(xml))),file=sys.stderr,flush=True)
    actor=verify_native(log,xml)
    actor['junit_location']=origin
    after=snapshot(repo,env,entries)
    need(before==after,'Hepta changes')
    parsed=capture_and_read(reader,env,log)
    return dict(status='FRESH_ENGINEERING_TESTS_PASSED',source_table_sha256=before,actor=actor,reader=parsed,
                test_and_dev_debuginfo=0,cargo_jobs=2,incremental=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--static',nargs=3,metavar=('HEPTA_GIT','CHAIN_GIT','CHAIN_FILES'),type=Path)
    mode.add_argument('--run',metavar='TOOL_BIN',type=Path)
    args=parser.parse_args()
    with TemporaryDirectory(prefix='act-',dir='/tmp') as d:
        temp=Path(d).resolve()
        home=temp/'home'
        home.mkdir()
        env=dict(HOME=str(home),TMPDIR=str(temp),LANG='C.UTF-8',LC_ALL='C.UTF-8',PATH='/usr/local/bin:/usr/bin:/bin',
                 PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0',
                 GIT_CONFIG_GLOBAL='/dev/null')
        if args.static:
            repo,chain,reader=[p.resolve() for p in args.static]
            files=sources(chain,env,CHAIN,*READER_BLOBS)
            need({p:h for p,(_,h) in files.items()}==READER_BLOBS,'Chain sources')
            count=len(static_check(repo,reader,env,temp))
            outcome=dict(status='STATIC_ONLY',git_entries=count,complete_checkout_checked=False,
                         fresh_actor_run=False,fresh_reader_run=False,argv=['just','test',*ARGS])
        else:
            outcome=hosted(temp,env,args.run.resolve(strict=True))
        print(json.dumps(dict(hepta=HEPTA,chain=CHAIN,qualification='HOLD_NO_GO',authority='DENY_ALL',
              private_requalification=False,real_model_execution_verified=False,production_activation=False,
              **outcome),indent=2,sort_keys=True))


if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        reason=str(exc) if isinstance(exc,Stop) else type(exc).__name__
        print(json.dumps(dict(status='INCOMPLETE',reason=reason,qualification='HOLD_NO_GO',
                              production_activation=False,private_requalification=False)),flush=True)
        sys.exit(1)
