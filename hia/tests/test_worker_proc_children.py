"""Actual original child_ids token loop versus both stock native emitters."""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import random
import re
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import traceback
import unittest

from hia.platform.build import sealed_executable
from hia.src.worker_agent.authoring.generate_proc_children import generate
from hia.tests.test_worker_proc_identity import ORIGINAL, ORIGINAL_SHA256, WHITESPACE
from hia.tools.toolchain import build_native

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'hia/src/worker_agent/proc_children.hepta'
DRIVER = Path(__file__).with_name('rust_worker_proc_children.rs')
MAXIMUM = 1 << 20
TOKENS = re.compile('[' + re.escape(WHITESPACE) + ']+')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def record(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + '\n')


def fixture_source(original=None, driver=None):
    raw = ORIGINAL.read_bytes() if original is None else original
    require(identity(raw)['sha256'] == ORIGINAL_SHA256, 'Frozen active Worker owner changed')
    owners = re.findall(rb'(?ms)^        fn child_ids\(deadline: Instant\) -> Result<\(BTreeSet<u32>, bool\)> \{\n.*?^        \}\n', raw)
    require(len(owners) == 1, 'Ambiguous original child_ids owner')
    loops = re.findall(rb'(?ms)^                for value in std::str::from_utf8\(&bytes\)\?\.split_whitespace\(\) \{\n.*?^                \}\n', owners[0])
    require(len(loops) == 1, 'Ambiguous original child_ids token loop')
    source = DRIVER.read_bytes() if driver is None else driver
    marker = b'    include_original_children_loop!();\n'
    require(source.count(marker) == 1, 'Ambiguous original loop insertion')
    return source.replace(marker, loops[0]), {
        'original_owner_sha256': identity(owners[0])['sha256'],
        'original_loop_sha256': identity(loops[0])['sha256'],
        'original_source_sha256': ORIGINAL_SHA256,
    }


def scripted_cases():
    rows = []

    def add(name, raw):
        require(len(raw) <= MAXIMUM, 'Original case exceeds retained read limit')
        rows.append((name, raw))

    for name, raw in (
        ('empty', b''), ('whitespace-only', WHITESPACE.encode()),
        ('zero', b'0'), ('small-dedup', b'3 0 +3 0000 1 2 1'),
        ('partition-boundary', b'4294967295 10000 9999 0 10000 +9999 1 4294967295'),
        ('utf8-before-earlier-integer', b'broken 0 \xff'),
        ('overflow-before-later-digit', b'4294967296 x'),
        ('digit-before-later-overflow', b'x 4294967296'),
        ('trailing-nul', b'1 2 3\x00'),
    ):
        add(name, raw)
    for index, space in enumerate(WHITESPACE):
        add('unicode-space-%02d' % index, (space + '10000' + space + '0' + space + '+9999' + space + '10000' + space).encode())
    for index, space in enumerate(('\x1c', '\x1d', '\x1e', '\x1f', '\u180e', '\u200b', '\ufeff')):
        add('non-space-%02d' % index, ('1' + space + '2').encode())
    numerals = (b'+', b'-0', b'-1', b'++1', b'+0', b'+000001', b'1_0', b'4294967295',
                b'4294967296', b'42949672960x', b'429496729x0', b'9999999999x', b'00000',
                b'0' * 100, b'0' * 100 + b'4294967295', b'9' * 100, '\uff11'.encode(), b'\xff')
    for index, numeral in enumerate(numerals):
        add('number-%02d' % index, b'17 ' + numeral + b' 10000 0')
    generator = random.Random(0x57435031)
    for index in range(120):
        values = [generator.choice((generator.randrange(10000), generator.randrange(1 << 32)))
                  for _ in range(generator.randrange(1, 90))]
        values.extend(values[:len(values) // 2])
        generator.shuffle(values)
        parts = [('+' if generator.randrange(4) == 0 else '') + '0' * generator.randrange(3) + str(value)
                 for value in values]
        delimiter = generator.choice(WHITESPACE)
        add('mixed-%03d' % index, delimiter.join(parts).encode())
    add('max-small-duplicates', b'0 ' * (MAXIMUM // 2))
    add('max-large-duplicates', (b'10000 ' * (MAXIMUM // 6)).ljust(MAXIMUM, b' '))
    add('max-leading-zero-token', b'0' * MAXIMUM)
    # This exact ascending roster fills the original 1 MiB source with 165,669
    # distinct IDs. Reverse order exercises the complete in-place heapsort.
    distinct = b' '.join(str(value).encode() for value in range(165669))
    require(len(distinct) <= MAXIMUM, 'Maximum distinct child roster differs')
    add('max-distinct-ascending', distinct.ljust(MAXIMUM, b' '))
    add('max-distinct-descending', b' '.join(str(value).encode() for value in range(165668, -1, -1)).ljust(MAXIMUM, b' '))
    return rows


def physical_cases():
    path = Path('/proc/self/task') / str(threading.get_native_id()) / 'children'
    rows = []
    descriptor = None
    with subprocess.Popen([sys.executable, '-IB', '-c',
            'import os,sys;os.write(1,b"r");assert sys.stdin.buffer.read(1)==b"x"'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True) as child:
        try:
            descriptor = os.pidfd_open(child.pid)
            require(select.select([child.stdout], [], [], 10)[0] == [child.stdout]
                    and child.stdout.read(1) == b'r', 'Owned child did not become ready')
            rows.append(('physical-live-child', path.read_bytes()))
            child.stdin.write(b'x'); child.stdin.flush()
            require(select.select([descriptor], [], [], 10)[0] == [descriptor], 'Owned child did not exit')
            rows.append(('physical-unreaped-child', path.read_bytes()))
            require(child.wait(timeout=10) == 0 and child.stderr.read() == b'', 'Owned child failed')
            rows.append(('physical-after-reap', path.read_bytes()))
        finally:
            if descriptor is not None:
                os.close(descriptor)
            if child.poll() is None:
                child.kill(); child.wait(timeout=10)
    return rows, child.pid


def original_observations(directory, rows):
    source, proof = fixture_source()
    driver, binary = directory / 'original.rs', directory / 'original'
    driver.write_bytes(source)
    rustc = os.environ.get('RUSTC', 'rustc')
    version = subprocess.check_output([rustc, '--version'], timeout=10)
    pin = tomllib.loads((ROOT / 'rust-toolchain.toml').read_text())['toolchain']['channel']
    require(version.decode().split()[:2] == ['rustc', pin], 'Exact retained Rust compiler required')
    (directory / 'rustc-version.stdout').write_bytes(version)
    built = subprocess.run([rustc, '--edition=2021', '-Dwarnings', driver, '-o', binary],
                           capture_output=True, timeout=30)
    (directory / 'rustc.stdout').write_bytes(built.stdout)
    (directory / 'rustc.stderr').write_bytes(built.stderr)
    require(built.returncode == 0 and not built.stdout and not built.stderr, 'Original loop compilation failed')
    wire = b''.join(struct.pack('<I', len(raw)) + raw for _, raw in rows)
    (directory / 'original.stdin').write_bytes(wire)
    descriptor = sealed_executable(binary.read_bytes(), 'worker-original-children')
    try:
        observed = subprocess.run(['/proc/self/fd/' + str(descriptor)], input=wire,
                                  pass_fds=(descriptor,), capture_output=True, timeout=30)
    finally:
        os.close(descriptor)
    (directory / 'original.stdout').write_bytes(observed.stdout)
    (directory / 'original.stderr').write_bytes(observed.stderr)
    require(observed.returncode == 0 and not observed.stderr, 'Original loop execution failed')
    answers, offset = [], 0
    for _ in rows:
        require(offset + 8 <= len(observed.stdout), 'Incomplete original response')
        status, count = struct.unpack_from('<II', observed.stdout, offset)
        end = offset + 8 + count * 4
        require(end <= len(observed.stdout) and (status == 0 or count == 0), 'Invalid original response extent')
        values = observed.stdout[offset + 8:end]
        answers.append((status, struct.pack('<Q', count) + values))
        offset = end
    require(offset == len(observed.stdout), 'Unexpected original response suffix')
    proof.update(compiler_version=version.decode().strip(), driver=identity(source),
                 executable=identity(binary.read_bytes()), input=identity(wire),
                 output=identity(observed.stdout), cases=len(rows))
    record(directory / 'original-receipt.json', proof)
    return answers, proof


def capacities(raw):
    # Only test-buffer allocation. Acceptance and expected values come from the
    # compiled unchanged original; this is never a native execution substitute.
    # Original success is already known. Removing its accepted leading zeros
    # avoids Python's unrelated decimal-string length limit in this allocator.
    values = [int(token.removeprefix('+').lstrip('0') or '0')
              for token in TOKENS.split(raw.decode()) if token]
    small = sum(value < 10000 for value in values)
    large = len(values) - small
    return 8 + 4 * (min(small, 10000) + large), (1250 if small else 0) + 4 * large


def native_observations(directory, library, artifact, requests):
    directory.mkdir()
    request = {'library': str(library), 'sha256': artifact['sha256'], 'cpu_seconds': 60,
        'cases': [{'function': 'f0', 'returns': ['u32'], 'byte_abi': True,
            'arguments': [{'type': kind, 'bytes': base64.b64encode(value).decode()}
                for kind, value in zip(('readbuf', 'mutbuf', 'mutbuf'), args, strict=True)]}
            for args in requests]}
    raw = json.dumps(request, sort_keys=True, separators=(',', ':')).encode()
    (directory / 'stdin.raw').write_bytes(raw)
    started = time.monotonic_ns()
    completed = None
    stdout = stderr = b''
    failure = None
    try:
        completed = subprocess.run([sys.executable, '-I', '-S', '-B',
            str(ROOT / 'hia/tests/native_support.py'), '--worker'], input=raw,
            capture_output=True, timeout=60)
        stdout, stderr = completed.stdout, completed.stderr
        require(completed.returncode == 0 and not stderr, 'Native process failed')
    except BaseException as error:
        failure = repr(error)
        if isinstance(error, subprocess.TimeoutExpired):
            stdout, stderr = error.stdout or b'', error.stderr or b''
        raise
    finally:
        (directory / 'stdout.raw').write_bytes(stdout)
        (directory / 'stderr.raw').write_bytes(stderr)
        record(directory / 'receipt.json', {'schema': 'trnm.worker-children-native-process.v1',
            'artifact': artifact, 'elapsed_ns': time.monotonic_ns() - started,
            'wall_limit_seconds': 60, 'exit_code': None if completed is None else completed.returncode,
            'failure': failure, 'streams': {name: identity((directory / name).read_bytes())
                for name in ('stdin.raw', 'stdout.raw', 'stderr.raw')}})
    observed = json.loads(stdout)
    require(observed['artifact_sha256'] == artifact['sha256']
            and observed['host_compiler_modules_loaded'] == []
            and len(observed['cases']) == len(requests), 'Unbound native process output')
    answers = []
    for before, result in zip(requests, observed['cases'], strict=True):
        require(result['function'] == 'f0' and result['abi_status'] == 0, 'Native ABI did not return')
        after = [base64.b64decode(arg['bytes'], validate=True) for arg in result['arguments']]
        require(len(after) == 3 and after[0] == before[0]
                and list(map(len, after)) == list(map(len, before)), 'Native argument extent changed')
        answers.append((result['value'], after))
    require(identity(library.read_bytes()) == artifact, 'Native artifact changed')
    return answers


class WorkerProcChildrenTests(unittest.TestCase):
    def test_actual_original_loop_both_emitters_and_complete_extents(self):
        retained = os.environ.get('HIA_WORKER_PROC_CHILDREN_EVIDENCE')
        directory = Path(retained) if retained else Path(tempfile.mkdtemp(prefix='trnm-worker-children-'))
        if retained:
            self.assertTrue(directory.is_absolute() and directory.resolve() == directory and ROOT not in directory.parents)
            directory.mkdir(mode=0o700)
        started = time.monotonic_ns()
        try:
            self.qualify(directory, started)
        except BaseException:
            (directory / 'failure.txt').write_text(traceback.format_exc())
            print('Preserved failed Worker children evidence: ' + str(directory), file=sys.stderr)
            raise
        else:
            if not retained:
                shutil.rmtree(directory)

    def qualify(self, directory, started):
        generated, authoring = generate()
        self.assertEqual(SOURCE.read_bytes(), generated)
        names = (SOURCE, DRIVER, Path(__file__), ORIGINAL, ROOT / 'rust-toolchain.toml',
                 ROOT / 'hia/src/worker_agent/authoring/proc_children.py',
                 ROOT / 'hia/src/worker_agent/authoring/generate_proc_children.py',
                 ROOT / 'hia/src/worker_agent/PROC_CHILDREN.md',
                 ROOT / 'hia/platform/model_state_owner/authoring/structured_ssa.py',
                 ROOT / 'hia/platform/build.py', ROOT / 'hia/tests/test_worker_proc_identity.py',
                 ROOT / 'hia/tests/native_support.py', ROOT / 'hia/tools/toolchain.py')
        inputs = {str(path.relative_to(ROOT)): identity(path.read_bytes()) for path in names}
        record(directory / 'source-before.json', inputs)
        rows = scripted_cases()
        physical, child = physical_cases()
        rows.extend(physical)
        record(directory / 'corpus.json', [{'name': name, **identity(raw)} for name, raw in rows])
        expected, original = original_observations(directory, rows)
        self.assertEqual(expected[0], (0, bytes(8)))
        for status, values in expected[-3:-1]:
            self.assertEqual(status, 0)
            self.assertIn(child, struct.unpack('<' + 'I' * ((len(values) - 8) // 4), values[8:]))
        self.assertNotIn(child, struct.unpack('<' + 'I' * ((len(expected[-1][1]) - 8) // 4), expected[-1][1][8:]))
        comparisons, builds, closures = [], {}, []
        for backend in ('direct', 'selfhost'):
            target = directory / backend
            target.mkdir()
            library = target / 'children.so'
            options = {'compiler': os.environ.get('HIA_NATIVE_COMPILER'),
                       'compiler_sha256': os.environ.get('HIA_NATIVE_COMPILER_SHA256')} if backend == 'selfhost' else {}
            build, _ = build_native(SOURCE, library, byte_exports=('f0',), backend=backend, **options)
            artifact = identity(library.read_bytes())
            builds[backend] = {'build': build, 'artifact': artifact}
            closures.append(build['chain_migration']['inputs'])
            record(target / 'build.json', builds[backend])
            for index, ((name, raw), (code, value)) in enumerate(zip(rows, expected, strict=True)):
                out_size, work_size = capacities(raw) if code == 0 else (19, 17)
                self.assertLessEqual(max(out_size, work_size), MAXIMUM)
                arguments = [raw, b'Q' * (out_size + 7), b'S' * (work_size + 13)]
                actual, after = native_observations(target / ('case-%03d' % index), library, artifact, [arguments])[0]
                self.assertEqual(actual, code, name)
                if code:
                    self.assertEqual(after, arguments, name)
                else:
                    self.assertEqual(after[1], value + arguments[1][len(value):], name)
                    self.assertEqual(after[2][work_size:], arguments[2][work_size:], name)
                comparisons.append({'backend': backend, 'name': name, 'status': 'PASS',
                                    'original_status': code, 'value': identity(value)})
            valid = b'3 3 10000 10000'
            needed_out, needed_work = capacities(valid)
            controls = [([valid, b'Q' * size, b'S' * needed_work], 102)
                        for size in (0, 7, needed_out - 1)]
            controls += [([valid, b'Q' * needed_out, b'S' * size], 103)
                         for size in (0, 1249, needed_work - 1)]
            controls += [([b'bad \xff', b'', b''], 1), ([b'bad 4294967296', b'', b''], 5),
                         ([b'4294967296 bad', b'', b''], 6), ([valid, b'', b''], 102)]
            if backend == 'selfhost':
                controls.append(([b'0' * (MAXIMUM + 1), b'Q' * 8, b'S' * 8], 100))
            observed = native_observations(target / 'atomic-controls', library, artifact,
                                          [args for args, _ in controls])
            for (before, wanted), (code, after) in zip(controls, observed, strict=True):
                self.assertEqual((code, after), (wanted, before))
            comparisons.append({'backend': backend, 'name': 'atomic-controls', 'status': 'PASS', 'cases': len(controls)})
            print('Worker children', backend, len(rows), 'actual original cases; atomic controls', len(controls), flush=True)
        self.assertEqual(closures[0], closures[1])
        for item in closures[0]:
            path = ROOT / 'hia' / item['path']
            self.assertFalse(path.is_symlink())
            self.assertEqual(identity(path.read_bytes())['sha256'], item['sha256'])
        self.assertEqual(inputs, {str(path.relative_to(ROOT)): identity(path.read_bytes()) for path in names})
        self.assertEqual(SOURCE.read_bytes(), generate()[0])
        record(directory / 'source-after.json', {'status': 'PASS', 'inputs': inputs,
                                               'composed_source_inputs': closures[0]})
        report = {'schema': 'trnm.worker-proc-children-qualification.v1', 'status': 'PASS',
                  'elapsed_ns': time.monotonic_ns() - started, 'authoring': authoring,
                  'original': original, 'original_cases': len(rows), 'native_comparisons': 2 * len(rows),
                  'physical_proc_rows': len(physical), 'builds': builds, 'comparisons': comparisons,
                  'scope': {'actual_original_token_loop': True, 'native_directory_acquisition': False,
                            'whole_child_ids_owner': False, 'cross_file_set_owner': False,
                            'descendant_supervision': False, 'production_activation': False}}
        record(directory / 'report.json', report)

    def test_original_binding_and_authored_source_are_exact(self):
        generated, _ = generate()
        self.assertEqual(SOURCE.read_bytes(), generated)
        fixture_source()
        with self.assertRaisesRegex(ValueError, 'Frozen active Worker'):
            fixture_source(original=ORIGINAL.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'Ambiguous original loop insertion'):
            fixture_source(driver=DRIVER.read_bytes().replace(b'include_original_children_loop!();', b''))
        with self.assertRaisesRegex(ValueError, 'Ambiguous original loop insertion'):
            fixture_source(driver=DRIVER.read_bytes() + b'    include_original_children_loop!();\n')


if __name__ == '__main__':
    unittest.main()
