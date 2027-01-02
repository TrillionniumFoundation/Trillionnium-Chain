"""One bounded comparison launch with persistent stdout and live progress."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

HERE=Path(__file__).resolve().parent
CHAIN=HERE.parents[2]
with (HERE/'comparison_preflight.log').open('xb') as log:
    preflight=subprocess.run(['bash','scripts/project-preflight.sh'],cwd=CHAIN,stdout=log,stderr=subprocess.STDOUT,timeout=30)
if preflight.returncode:
    raise RuntimeError('COMPARISON_PREFLIGHT_FAILED')
command=[sys.executable,'-B',str(HERE/'run_context_comparison.py')]
started=time.perf_counter()
timed_out=False
with (HERE/'comparison_stdout.log').open('xb') as out,(HERE/'comparison_stderr.log').open('xb') as err:
    process=subprocess.Popen(command,cwd=CHAIN,stdout=subprocess.PIPE,stderr=err)
    def tee():
        for chunk in iter(lambda:process.stdout.read1(4096),b''):
            out.write(chunk);out.flush()
            sys.stdout.buffer.write(chunk);sys.stdout.buffer.flush()
    reader=threading.Thread(target=tee,daemon=True);reader.start()
    try:
        returncode=process.wait(timeout=300)
    except subprocess.TimeoutExpired:
        timed_out=True;process.kill();returncode=process.wait(timeout=10)
    reader.join(timeout=5)
receipt=dict(returncode=returncode,timed_out=timed_out,hard_timeout_seconds=300,
    wall_seconds_with_imports=time.perf_counter()-started,retry_performed=False,
    preflight_returncode=preflight.returncode,launcher_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
with (HERE/'comparison_process_receipt.json').open('x') as f:
    json.dump(receipt,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps(receipt),flush=True)
if returncode or timed_out:
    print((HERE/'comparison_stderr.log').read_text())
    raise SystemExit(1)
