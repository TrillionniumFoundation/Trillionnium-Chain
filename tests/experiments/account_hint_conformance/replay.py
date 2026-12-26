"""Run both Python suites against each release executor and retain test-level results."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from fix import read, sha, edit, patch, FORMAL

HERE = Path(__file__).resolve().parent


def run_case(source, native, root, name):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'test_native_execution.py'
        path.write_bytes(source.encode())
        env = {k:v for k,v in os.environ.items() if not k.startswith(('TRNM_', 'PYTHON'))}
        env.update(PYTHONPATH=str(root/FORMAL), PYTHONDONTWRITEBYTECODE='1',
                   TRNM_NATIVE_MODE='release', TRNM_NATIVE_EXECUTOR=str(native), TMPDIR=tmp)
        proc = subprocess.run([sys.executable,'-B',path],cwd=tmp,stdin=subprocess.DEVNULL,
                              env=env,capture_output=True,timeout=400)
        text = proc.stderr.decode()
        lines = re.findall(r'^([a-z0-9_]+) \([^\n]*?\) \.\.\. (ok|FAIL|ERROR|skipped).*$', text, re.M)
        if len(dict(lines)) != len(lines) or not lines or proc.stdout:
            raise ValueError('test output format')
        tail = re.findall(r'^Ran (\d+) tests in .+?s$', text, re.M)
        if tail != [str(len(lines))]:
            raise ValueError('missing final count')
        outcome = ('OK' if proc.returncode == 0 else 'FAILED')
        if outcome != text.strip().splitlines()[-1].split(' ')[0]:
            raise ValueError('missing outcome')
        differences = re.findall(r'^AssertionError: (\d+) != (\d+)$', text, re.M)
        if proc.returncode and name != 'original':
            print(text[-1600:], file=sys.stderr)
        return dict(source=sha(path.read_bytes()), exit=proc.returncode,
                    log_sha256=sha(proc.stderr), cases=dict(lines), mismatch=differences)


def run(root, arms):
    original = read(root)
    runs = {}
    for arm, binary in arms.items():
        before = sha(binary.read_bytes())
        old = run_case(original, binary, root, 'original')
        new = run_case(edit(original), binary, root, 'candidate')
        if before != sha(binary.read_bytes()) or original != read(root):
            raise ValueError('input drift')
        runs[arm] = dict(executor=before, original=old, candidate=new)
    return dict(runs=runs, patch_sha256=sha(patch(original).encode()),
                runner={n:sha((HERE/n).read_bytes()) for n in ('replay.py','fix.py')})


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',required=True,type=Path)
    p.add_argument('--baseline',required=True,type=Path)
    p.add_argument('--candidate',required=True,type=Path)
    args = p.parse_args()
    result = run(args.source.resolve(), {'main_source':args.baseline.resolve(),
                                       'v10b_source':args.candidate.resolve()})
    print(json.dumps(result,indent=2,sort_keys=True))
