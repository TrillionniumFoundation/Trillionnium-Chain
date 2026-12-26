"""Reconstruct authored candidate inputs without consuming retained outcome labels."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import tempfile

from scope import REV, TREE, need, checked, entries, git, digest

TESTS = 'trillionnium/crates/trnm-pon-node/tests/'
FIXTURES = TESTS+'fixtures/'
CASES = (
    ('hepta_cell_head', 'hepta-cell-head-fresh-current-v1', None),
    ('hepta_head_grading', 'hepta-head-grading-fresh-current-v1', 'fresh-grade-panels.json'),
    ('pft', 'pft-fresh-current-v1', None),
)
VECTORS = 'scripts/experiments/native_cell_task_computation_dev_v1/encoding_vectors.py'
DATA = TESTS+'data/native_cell_task_computation_dev_v1.json'


def collect(repo, root):
    need(git(repo, 'rev-parse', REV+'^{tree}').decode().strip() == TREE, 'candidate tree')
    files = entries(repo, REV, 'scripts/', TESTS)
    get = lambda n: checked(root, files, n)
    out = {}
    with tempfile.TemporaryDirectory() as d:
        home = Path(d)
        for short, name, single in CASES:
            script = 'scripts/generate_'+short+'_fresh_current_fixture.py'
            source = get(script)
            prefix = FIXTURES+name+'/'
            expected = {f[len(prefix):]: get(f) for f in files if f.startswith(prefix)}
            dest = home/name
            if single:
                dest.mkdir()
            cmd = [sys.executable, '-IB', root/script, dest/single if single else dest]
            result = subprocess.run(cmd, capture_output=True, timeout=60, cwd=home, check=True)
            got = {p.relative_to(dest).as_posix(): p.read_bytes() for p in dest.rglob('*') if p.is_file()}
            need(got == expected and got, 'reconstructed file set '+short)
            out[name] = dict(generator_sha256=digest(source), count=len(got),
                             files={n:digest(b) for n,b in got.items()},
                             stdout=result.stdout.decode().strip())
        source = get(VECTORS)
        oracle = get(TESTS+'data/cell_native_v1_oracle.json')
        expected = get(DATA)
        result = subprocess.run([sys.executable, '-IB', root/VECTORS],
                                cwd=home, capture_output=True, timeout=60, check=True)
        need(result.stdout == expected, 'native Cell binding encoding vector')
        obj = json.loads(result.stdout)
        need(obj['native_execution'] is False and obj['production_activation'] is False, 'authority')
        out['native-cell-task'] = dict(generator_sha256=digest(source), count=1, oracle_sha256=digest(oracle),
                                       files={DATA:digest(result.stdout)})
    return dict(revision=REV, generated=out, native_execution=False, live_grader=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo', type=Path)
    parser.add_argument('--root', type=Path)
    args = parser.parse_args()
    print(json.dumps(collect(args.repo.resolve(), (args.root or args.repo).resolve()),
                     indent=2, sort_keys=True))
