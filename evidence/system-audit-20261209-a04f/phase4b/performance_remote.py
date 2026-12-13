import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import tarfile
import time

BASE = pathlib.Path('/home/qian-qi/chain-audit-20261209-a04f')
ROOT = pathlib.Path('/home/qian-qi/chain-strong-hash-opt-20261209-a04f')
OUT = pathlib.Path('/home/qian-qi/chain-strong-hash-opt-results-20261209-a04f')
PRIOR = pathlib.Path('/home/qian-qi/chain-strong-matched-results-20261209-a04f')
TARGET = pathlib.Path('/home/qian-qi/chain-audit-target-20261209-a04f')
PATCH = pathlib.Path('/home/qian-qi/chain-strong-hash-opt-patch-20261209-a04f.patch')
HEAD = 'bf8121942397043195a1f82e295786f668668b0b'
CARGO = '/home/qian-qi/.cargo/bin/cargo'
ENV = dict(os.environ, CARGO_TARGET_DIR=str(TARGET), CARGO_BUILD_JOBS='2', CARGO_NET_OFFLINE='true')
ALLOWED = {
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_storage.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/version_content.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/tests.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/tests/strong_content.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/version_content/tests.rs',
}
assert OUT.is_dir()


def run(name, argv, cwd=ROOT, stdin=None, expected_tests=None, timeout=600):
    start = time.monotonic_ns()
    result = subprocess.run(argv, cwd=cwd, env=ENV, input=stdin, capture_output=True, timeout=timeout)
    (OUT / (name + '.stdout')).write_bytes(result.stdout)
    (OUT / (name + '.stderr')).write_bytes(result.stderr)
    summary = [dict(zip(['status', 'passed', 'failed', 'ignored'], [m[0], *map(int, m[1:])])) for m in
               re.findall(r'test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored;', result.stdout.decode())]
    count_ok = expected_tests is None or (sum(x['passed'] for x in summary) == expected_tests and all(x['failed'] == 0 and x['ignored'] == 0 for x in summary))
    receipt = {'argv': argv, 'cwd': str(cwd), 'returncode': result.returncode, 'elapsed_ns': time.monotonic_ns() - start,
               'test_summaries': summary, 'expected_tests': expected_tests, 'test_count_gate': count_ok,
               'stdout_sha256': hashlib.sha256(result.stdout).hexdigest(), 'stderr_sha256': hashlib.sha256(result.stderr).hexdigest()}
    (OUT / (name + '.receipt.json')).write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'step': name, **receipt}), flush=True)
    assert result.returncode == 0 and count_ok, name + ' failed; all original logs retained'
    return result.stdout


def snapshot(name):
    expected = json.loads((PRIOR / 'inputs/expected-production-manifest.json').read_text())
    changed = {}
    for path, meta in expected['files'].items():
        actual = (ROOT / path).read_bytes()
        digest = hashlib.sha256(actual).hexdigest()
        if digest != meta['sha256']:
            changed[path] = {'sha256': digest, 'bytes': len(actual), 'reference_sha256': meta['sha256']}
    assert set(changed) <= ALLOWED, sorted(set(changed) - ALLOWED)
    observer = {}
    for source in sorted((PRIOR / 'formatted-observer').rglob('*')):
        if source.is_file():
            path = 'trillionnium/crates/trnm-data-availability/examples/' + str(source.relative_to(PRIOR / 'formatted-observer'))
            data = (ROOT / path).read_bytes()
            assert data == source.read_bytes(), path
            observer[path] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    record = {'base': HEAD, 'production_files_checked': len(expected['files']), 'changed_files': changed,
              'unchanged_observer_files': observer, 'cargo_lock_sha256': hashlib.sha256((ROOT / 'trillionnium/Cargo.lock').read_bytes()).hexdigest()}
    (OUT / (name + '.source.json')).write_text(json.dumps(record, indent=2) + '\n')
    return record



import datetime

identity=json.loads((OUT/'24-build-identity.json').read_text())
formatted=json.loads((OUT/'12-formatted.source.json').read_text())
assert snapshot('25-before-performance') == formatted == identity['source']
binary=pathlib.Path(identity['executable'])
assert hashlib.sha256(binary.read_bytes()).hexdigest() == identity['executable_sha256']
run('25-preflight-before-performance',['bash','scripts/project-preflight.sh'])
raw=OUT/'26-strong-matched.stdout.jsonl'
error=OUT/'26-strong-matched.stderr'
assert not raw.exists() and not error.exists()
cgroup_line=next(line for line in pathlib.Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
cgroup=pathlib.Path('/sys/fs/cgroup')/cgroup_line.split('::',1)[1].lstrip('/')
resources={}
for name in ['cpu.max','memory.max','pids.max','cpuset.cpus.effective']:
    p=cgroup/name;resources[name]=p.read_text().strip() if p.is_file() else None
prior_plan=json.loads((PRIOR/'16-execution-plan.json').read_text())
assert resources['cpu.max']==prior_plan['actual_resources']['cpu.max']=='200000 100000'
assert resources['memory.max']==prior_plan['actual_resources']['memory.max']=='8589934592'
assert os.getpriority(os.PRIO_PROCESS,0)==prior_plan['actual_nice']==10
command=[str(binary),'--strong-content-matched-v1']
plan={'schema':'trnm-strong-matched-optimization-comparison-v1','status':'PREREGISTERED_BEFORE_EXECUTION',
      'reference_commit':HEAD,'production_patch_sha256':hashlib.sha256((OUT/'checked-storage-formatted.patch').read_bytes()).hexdigest(),
      'expected_observations':12,'expected_registrations':1,'expected_source_finals':2,'payload_bytes':33554432,
      'original_deadline_seconds':500,'request_timeout_seconds':5,'source_cpu_seconds_per_owner':10,'source_connections':[12,6],
      'observer_unchanged_from_completed_phase4':True,'observer_files':formatted['unchanged_observer_files'],
      'baseline_raw_sha256':'24f2b6219da1fa913ff581237c1834e1150e06a968edb40a47692fc7da1bcef9',
      'same_profile_not_continuation_or_retry_of_prior_owner':True,
      'command':command,'executable_sha256':identity['executable_sha256'],'actual_resources':resources,
      'actual_nice':os.getpriority(os.PRIO_PROCESS,0),'cpu_affinity':sorted(os.sched_getaffinity(0)),
      'load_average_before':os.getloadavg(),'qualification':'HOLD_NO_GO','production_activation':False,
      'root_review':'approved exact f3e4ac patch after targeted native controls; mandatory full gates completed before this run',
      'scope':'one fixed matched matrix; same-host synthetic member; no pressure/time expansion; no WAN/p99/model/SLA/PQ qualification'}
(OUT/'25-execution-plan.json').write_text(json.dumps(plan,indent=2)+'\n')
start_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()
start=time.monotonic_ns();timed_out=False
with raw.open('xb') as stdout,error.open('xb') as stderr:
    try:
        p=subprocess.run(command,cwd=ROOT/'trillionnium',env=ENV,stdout=stdout,stderr=stderr,timeout=550)
        rc=p.returncode
    except subprocess.TimeoutExpired:
        rc=None;timed_out=True
elapsed=time.monotonic_ns()-start
after=snapshot('27-after-performance')
source_unchanged=after==formatted
binary_unchanged=hashlib.sha256(binary.read_bytes()).hexdigest()==identity['executable_sha256']
receipt={'command':command,'start_utc':start_utc,'elapsed_ns':elapsed,'exit_code':rc,'timed_out':timed_out,
         'source_unchanged':source_unchanged,'binary_unchanged':binary_unchanged,'observer_unchanged':True,
         'raw_sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),'stderr_sha256':hashlib.sha256(error.read_bytes()).hexdigest(),
         'raw_lines':len(raw.read_bytes().splitlines()),'load_average_after':os.getloadavg(),
         'qualification':'HOLD_NO_GO','production_activation':False}
(OUT/'27-execution-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt),flush=True)
assert rc==0 and not timed_out and source_unchanged and binary_unchanged
records=[json.loads(line) for line in raw.read_text().splitlines()]
assert len(records)==15 and sum(r.get('event')=='observation' for r in records)==12
print(json.dumps({'result':'OPTIMIZATION_MATRIX_COMPLETED_REQUIRES_INDEPENDENT_READBACK','observations':12}),flush=True)

