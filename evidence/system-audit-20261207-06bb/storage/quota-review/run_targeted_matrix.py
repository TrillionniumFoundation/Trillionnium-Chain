#!/usr/bin/env python3
"""Bounded, source-frozen reproduction of four observed native test failures.

Reuses a hash-pinned existing build; does not rebuild or edit the source tree.
The two axes explicitly separate TMPDIR from libtest concurrency. A passing
subset cannot close a failure caused by the other 113 tests or host conditions.
All raw outcomes, including failures/timeouts, are retained without retries.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import time

ROOT = Path('/home/qian-qi/chain-storage-concurrency-06bb')
SOURCE_BINARY = Path('/home/qian-qi/chain-storage-audit-06bb/target-native/debug/deps/trnm_data_availability-2d3378139b7f857b')
BINARY_SHA256 = 'b3581526437c543ec29dcc9ca7f2dc909f14fa6aa849f674b7f0905bc8907a37'
SOURCE_MANIFEST_SHA256 = '9a50a82de330d97dc5c9859313bbdd60358ce7b78f3b89a522c081cd48c5cb97'
TESTS = [
 'cell::bep52_storage::peer::tests::native_tcp_4mib_pieces_use_16k_requests_and_preserve_two_original_cache_rows',
 'cell::bep52_storage::peer::tests::source::metered_source_normal_windowed_transfer_preserves_full_original_verification',
 'cell::bep52_storage::peer::tests::source::metered_source_one_byte_piece_thrashing_exhausts_work_while_cache_hits_are_free',
 'cell::bep52_storage::peer::tests::window::native_windows_preserve_original_four_mib_rows_and_complete_readback',
]

def digest(path):
 h = hashlib.sha256()
 with open(path, 'rb') as f:
  for b in iter(lambda: f.read(1024 * 1024), b''): h.update(b)
 return h.hexdigest()

def write_json(name, obj):
 path = ROOT / name
 path.write_text(json.dumps(obj, indent=2, sort_keys=True) + '\n')

def fs_stat(path):
 s, v = os.stat(path), os.statvfs(path)
 return {'path': str(path), 'device': s.st_dev,
  'available_bytes': v.f_bavail * v.f_frsize, 'free_inodes': v.f_favail}

def run(name, args, env, timeout):
 before = [fs_stat('/tmp'), fs_stat(ROOT)]
 t = time.monotonic_ns()
 timed_out = False
 try:
  p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
   env=env, cwd=ROOT, timeout=timeout, check=False)
  out, err, code = p.stdout, p.stderr, p.returncode
 except subprocess.TimeoutExpired as e:
  timed_out = True
  out, err, code = e.stdout or b'', e.stderr or b'', None
 elapsed = time.monotonic_ns() - t
 (ROOT / (name + '.stdout')).write_bytes(out)
 (ROOT / (name + '.stderr')).write_bytes(err)
 rec = {'name': name, 'argv': args, 'TMPDIR': env.get('TMPDIR'),
  'exit_code': code, 'timed_out': timed_out, 'elapsed_ns': elapsed,
  'stdout_sha256': hashlib.sha256(out).hexdigest(),
  'stderr_sha256': hashlib.sha256(err).hexdigest(),
  'filesystem_before': before,
  'filesystem_after': [fs_stat('/tmp'), fs_stat(ROOT)]}
 write_json(name + '.json', rec)
 print(json.dumps(rec, sort_keys=True), flush=True)
 return rec, out, err

def main():
 ROOT.mkdir(exist_ok=False)
 tmp = ROOT / 'tmp'
 tmp.mkdir()
 metadata = {'source_binary': str(SOURCE_BINARY),
  'source_binary_sha256': digest(SOURCE_BINARY),
  'source_manifest_sha256': SOURCE_MANIFEST_SHA256,
  'source_base': 'dc4bbc311e9aaba73cd3b94fdc100d7fa9de3236',
  'build_reused_not_rebuilt': True,
  'quota_cpu_percent': 200, 'quota_memory_bytes': 8589934592,
  'limits': {k: resource.getrlimit(getattr(resource, k))
   for k in ['RLIMIT_NOFILE', 'RLIMIT_FSIZE', 'RLIMIT_AS']},
  'environment': {k: os.environ.get(k)
   for k in ['TMPDIR', 'SQLITE_TMPDIR', 'RUST_TEST_THREADS']},
  'cpu_count': os.cpu_count(),
  'cpu_affinity_count': len(os.sched_getaffinity(0)),
  'strace': shutil.which('strace'),
  'matrix': [{'tmpdir': p, 'threads': n} for n in (1, 4)
   for p in ('/tmp', str(tmp))],
  'tests': TESTS,
  'scope': 'Four-selector single-pass factor control, not a full-suite closure or WAN experiment'}
 write_json('registration.json', metadata)
 assert metadata['source_binary_sha256'] == BINARY_SHA256
 binary = ROOT / 'trnm_data_availability'
 shutil.copyfile(SOURCE_BINARY, binary)
 binary.chmod(0o500)
 assert digest(binary) == BINARY_SHA256
 env = os.environ.copy()
 env.pop('RUST_TEST_THREADS', None)
 env.pop('SQLITE_TMPDIR', None)
 rec, out, err = run('list', [str(binary), '--list', '--exact'] + TESTS, env, 15)
 assert rec['exit_code'] == 0, 'preserved selector discovery failure'
 lines = [x.removesuffix(': test') for x in out.decode().splitlines()
  if x.endswith(': test')]
 assert sorted(lines) == sorted(TESTS), 'expected exactly four selected tests'
 records = []
 for threads in (1, 4):
  for label, path in [('system-tmp', Path('/tmp')), ('owned-home-tmp', tmp)]:
   testenv = env.copy()
   testenv['TMPDIR'] = str(path)
   name = f'{label}-threads-{threads}'
   rec, out, err = run(name, [str(binary), '--exact', '--nocapture',
    f'--test-threads={threads}'] + TESTS, testenv, 45)
   records.append(rec)
 write_json('matrix.json', {'registration': metadata, 'results': records,
  'qualification': 'NO_FULL_SUITE_CLOSURE; no result removed or retried'})

if __name__ == '__main__':
 main()
