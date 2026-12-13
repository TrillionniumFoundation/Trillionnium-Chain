import hashlib
import json
import os
import pathlib
import platform
import subprocess
import time

ROOT = pathlib.Path('/home/qian-qi/chain-strong-matched-20261209-a04f')
OUT = pathlib.Path('/home/qian-qi/chain-strong-matched-results-20261209-a04f')
TARGET = pathlib.Path('/home/qian-qi/chain-audit-target-20261209-a04f')
WORKSPACE = ROOT / 'trillionnium'
CARGO = '/home/qian-qi/.cargo/bin/cargo'
RUSTFMT = '/home/qian-qi/.cargo/bin/rustfmt'
EXAMPLE = 'strong_parallel_throughput_observer'
PREFIX = 'trillionnium/crates/trnm-data-availability/examples/'
EXPERIMENT_FILES = [PREFIX + EXAMPLE + '.rs', PREFIX + EXAMPLE + '/fixture.rs', PREFIX + EXAMPLE + '/sources.rs']
EXPECTED = json.loads((OUT / 'inputs/expected-production-manifest.json').read_text())
ENV = dict(os.environ, CARGO_TARGET_DIR=str(TARGET), CARGO_BUILD_JOBS='2', CARGO_NET_OFFLINE='true')


def snapshot(name):
    mismatches = []
    for path, meta in EXPECTED['files'].items():
        p = ROOT / path
        if p.stat().st_size != meta['bytes'] or hashlib.sha256(p.read_bytes()).hexdigest() != meta['sha256']:
            mismatches.append(path)
    source = {path: {'sha256': hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), 'bytes': (ROOT / path).stat().st_size} for path in EXPERIMENT_FILES}
    record = {'reference_commit': EXPECTED['reference_commit'], 'production_files_checked': len(EXPECTED['files']), 'production_mismatches': mismatches, 'observer_files': source,
              'cargo_lock_sha256': hashlib.sha256((WORKSPACE / 'Cargo.lock').read_bytes()).hexdigest()}
    (OUT / (name + '.source.json')).write_text(json.dumps(record, indent=2) + '\n')
    assert not mismatches, mismatches
    return record


def run(name, args, cwd, timeout=600):
    snapshot(name + '-before')
    start = time.monotonic_ns()
    p = subprocess.run(args, cwd=cwd, env=ENV, capture_output=True, timeout=timeout)
    (OUT / (name + '.stdout')).write_bytes(p.stdout)
    (OUT / (name + '.stderr')).write_bytes(p.stderr)
    receipt = {'argv': args, 'cwd': str(cwd), 'elapsed_ns': time.monotonic_ns() - start, 'returncode': p.returncode,
               'environment': {k: ENV[k] for k in ['CARGO_TARGET_DIR', 'CARGO_BUILD_JOBS', 'CARGO_NET_OFFLINE']}}
    (OUT / (name + '.receipt.json')).write_text(json.dumps(receipt, indent=2) + '\n')
    snapshot(name + '-after')
    print(json.dumps({'step': name, **receipt}), flush=True)
    if p.returncode:
        raise RuntimeError(name + ' failed; original logs retained')
    return p.stdout



import datetime

identity = json.loads((OUT / '15-built-identity.json').read_text())
executable = pathlib.Path(identity['executable'])
assert hashlib.sha256(executable.read_bytes()).hexdigest() == identity['executable_sha256']
assert snapshot('16-execution-before') == identity['source']
run('16-preflight-before-experiment', ['bash', 'scripts/project-preflight.sh'], ROOT)
command = [str(executable), '--strong-content-matched-v1']
raw = OUT / '17-strong-matched.stdout.jsonl'
stderr = OUT / '17-strong-matched.stderr'
assert not raw.exists() and not stderr.exists()
cgroup_line = next(line for line in pathlib.Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
cgroup = pathlib.Path('/sys/fs/cgroup') / cgroup_line.split('::',1)[1].lstrip('/')
resources = {}
for name in ['cpu.max','memory.max','pids.max','cpuset.cpus.effective']:
    path = cgroup / name
    resources[name] = path.read_text().strip() if path.is_file() else None
cpu_model = next((line.split(':',1)[1].strip() for line in pathlib.Path('/proc/cpuinfo').read_text().splitlines() if line.startswith('model name')), None)
plan = {'schema':'trnm-strong-matched-execution-plan-v1','status':'PREREGISTERED_BEFORE_EXECUTION','reference_commit':EXPECTED['reference_commit'],
        'expected_observations':12,'expected_registrations':1,'expected_source_finals':2,'payload_bytes':33554432,
        'apis':['original_parallel_v1','explicit_parallel_with_content_v2'],'peer_counts':[1,2],'window':64,'repeats':3,'source_budget_on':True,
        'source_connections':[12,6],'original_deadline_seconds':500,'request_timeout_seconds':5,'source_cpu_seconds_per_owner':10,
        'proxy_one_way_delay_ms':10,'proxy_segment_bytes':16384,'proxy_queue_segments':64,'command':command,
        'build_identity_sha256':hashlib.sha256((OUT/'15-built-identity.json').read_bytes()).hexdigest(),'executable_sha256':identity['executable_sha256'],
        'actual_resources':resources,'actual_nice':os.getpriority(os.PRIO_PROCESS,0),'cpu_model':cpu_model,
        'load_average_before':os.getloadavg(),'cpu_affinity':sorted(os.sched_getaffinity(0)),
        'qualification':'HOLD_NO_GO','production_activation':False,
        'measurements':['native fetch','native fetch plus source/proxy completion','native fetch through independent destination readback'],
        'scope':'same-host, warm/unspecified source pages, synthetic valid member, no WAN/SLA/PQ certification'}
(OUT/'16-execution-plan.json').write_text(json.dumps(plan,indent=2)+'\n')
start_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
start = time.monotonic_ns()
timed_out = False
with raw.open('xb') as out, stderr.open('xb') as err:
    try:
        result = subprocess.run(command,cwd=WORKSPACE,env=ENV,stdout=out,stderr=err,timeout=550)
        rc = result.returncode
    except subprocess.TimeoutExpired:
        rc = None
        timed_out = True
elapsed = time.monotonic_ns() - start
after = snapshot('18-execution-after')
source_unchanged = after == identity['source']
binary_unchanged = hashlib.sha256(executable.read_bytes()).hexdigest() == identity['executable_sha256']
receipt = {'command':command,'start_utc':start_utc,'elapsed_ns':elapsed,'exit_code':rc,'timed_out':timed_out,
           'source_unchanged':source_unchanged,'binary_unchanged':binary_unchanged,'raw_log_sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),
           'stderr_sha256':hashlib.sha256(stderr.read_bytes()).hexdigest(),'raw_lines':len(raw.read_bytes().splitlines()),
           'load_average_after':os.getloadavg(),'qualification':'HOLD_NO_GO','production_activation':False}
(OUT/'18-execution-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt),flush=True)
assert rc == 0 and not timed_out and source_unchanged and binary_unchanged
records = [json.loads(line) for line in raw.read_text().splitlines()]
assert len(records)==15 and sum(row.get('event')=='observation' for row in records)==12
print(json.dumps({'result':'NATIVE_MATRIX_COMPLETED_NOT_INDEPENDENTLY_ANALYZED','observations':12}),flush=True)

