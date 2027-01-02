"""One launch, hard time bound, persistent logs; no automatic retry."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

STUDY = Path(__file__).resolve().parent
ROOT = STUDY.parents[1]
RUN = STUDY/'attempt02_executor_recovery'
with (RUN/'benchmark_preflight.log').open('xb') as preflight_log:
    preflight = subprocess.run(['bash', 'scripts/project-preflight.sh'], cwd=ROOT,
                               stdout=preflight_log, stderr=subprocess.STDOUT, timeout=30)
if preflight.returncode:
    raise RuntimeError('BENCHMARK_PREFLIGHT_FAILED')
command = [sys.executable, '-B', str(STUDY/'run_fixed_workload_benchmark_attempt02.py')]
started = time.perf_counter()
returncode, timed_out = None, False
with (RUN/'benchmark_stdout.log').open('xb') as out, (RUN/'benchmark_stderr.log').open('xb') as err:
    process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=err)

    def tee_stdout():
        for chunk in iter(lambda: process.stdout.read1(4096), b''):
            out.write(chunk)
            out.flush()
            sys.stdout.buffer.write(chunk)
            sys.stdout.buffer.flush()

    reader = threading.Thread(target=tee_stdout, daemon=True)
    reader.start()
    try:
        returncode = process.wait(timeout=600)
    except subprocess.TimeoutExpired:
        timed_out = True
        process.kill()
        returncode = process.wait(timeout=10)
    reader.join(timeout=5)
receipt = dict(observation_kind='new-environment-fixed-workload-cost-study',
    command=command, hard_timeout_seconds=600, timed_out=timed_out, returncode=returncode,
    subprocess_wall_seconds=time.perf_counter()-started, preflight_returncode=preflight.returncode,
    recovery_attempt=2, automatic_numeric_retry_performed=False, launcher_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
with (RUN/'benchmark_process_receipt.json').open('x') as target:
    json.dump(receipt, target, indent=2, sort_keys=True)
    target.write('\n')
print(json.dumps(receipt, sort_keys=True))
if timed_out or returncode:
    print((RUN/'benchmark_stderr.log').read_text())
    raise SystemExit(1)
