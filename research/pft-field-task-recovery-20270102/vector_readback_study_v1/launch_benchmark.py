"""One launch, hard time bound, persistent logs; no automatic retry."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

STUDY = Path(__file__).resolve().parent
ROOT = STUDY.parents[1]
with (STUDY/'benchmark_preflight.log').open('xb') as preflight_log:
    preflight = subprocess.run(['bash', 'scripts/project-preflight.sh'], cwd=ROOT,
                               stdout=preflight_log, stderr=subprocess.STDOUT, timeout=30)
if preflight.returncode:
    raise RuntimeError('BENCHMARK_PREFLIGHT_FAILED')
command = [sys.executable, '-B', str(STUDY/'run_fixed_workload_benchmark.py')]
started = time.perf_counter()
returncode, timed_out = None, False
with (STUDY/'benchmark_stdout.log').open('xb') as out, (STUDY/'benchmark_stderr.log').open('xb') as err:
    try:
        process = subprocess.run(command, cwd=ROOT, stdout=out, stderr=err, timeout=600)
        returncode = process.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
receipt = dict(observation_kind='new-environment-fixed-workload-cost-study',
    command=command, hard_timeout_seconds=600, timed_out=timed_out, returncode=returncode,
    subprocess_wall_seconds=time.perf_counter()-started, preflight_returncode=preflight.returncode,
    retry_performed=False, launcher_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
with (STUDY/'benchmark_process_receipt.json').open('x') as target:
    json.dump(receipt, target, indent=2, sort_keys=True)
    target.write('\n')
print(json.dumps(receipt, sort_keys=True))
if timed_out or returncode:
    print((STUDY/'benchmark_stderr.log').read_text())
    raise SystemExit(1)
print((STUDY/'benchmark_stdout.log').read_text())
