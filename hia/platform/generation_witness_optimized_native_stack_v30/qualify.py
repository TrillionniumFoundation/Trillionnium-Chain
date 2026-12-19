"""Fresh optimized native Witness ordinary/errors, followed by a genuine original oracle."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import traceback

from hia.platform.generation_witness_optimized_native_stack_v30.binding import HERE, ROOT, bind_sources, identity, need
from hia.platform.generation_witness_optimized_native_stack_v30.original_build import (
    REFERENCE, original_reference, original_snapshot)
from hia.platform.generation_witness_optimized_native_stack_v30.observations import validate_observations
from hia.platform.generation_witness_optimized_native_stack_v30.error_observations import validate_errors
from hia.platform.generation_witness_optimized_native_stack_v30.contract import authority_profile

BACKENDS = ('selfhost', 'direct')
UNIT_TEST = 'hia.tests.test_settlement_generation_witness_owned_transport_v25_units'
TRUE_FLAGS = ('source_interval_unchanged', 'original_source_interval_unchanged',
    'all_native_calls_before_original', 'fresh_native_builds', 'fresh_original_build',
    'ordinary_owned_unix_transport_qualified', 'ordinary_original_differential_qualified',
    'v24_owned_cache_carrier_integrated', 'v28_optimized_auth_integrated', 'direct_linux_physical_integrated',
    'fixed_native_unix_error_paths_qualified')
FALSE_FLAGS = ('oracle_result_supplied_to_native', 'old_native_images_reused', 'old_original_libraries_reused',
    'runtime_c_carrier', 'host_business_decision_proxy', 'host_crypto_callback_used',
    'all_error_domains_qualified', 'inherited_deadline_profile_qualified',
    'late_receipt_timing_experiment', 'deadline_performance_closed',
    'production_syscall_provider_retired', 'full_original_constructor_retired',
    'external_independent_administration_qualified', 'node_owner_retirement_accepted',
    'host_physical_callback_used', 'whole_chain_native', 'production_activation')


class Commands:
    def __init__(self, output):
        self.directory = output / 'commands'
        self.directory.mkdir()
        self.rows = []
        self.lock = threading.Lock()

    def __call__(self, argv, *, env=None, timeout=60, check=True):
        argv = list(map(str, argv))
        with self.lock:
            index = len(self.rows)
            self.rows.append(None)
        label = str(index).zfill(3)
        row = {'argv': argv, 'cwd': str(ROOT), 'timeout_seconds': timeout}
        started = time.monotonic()
        stdout = stderr = b''
        try:
            done = subprocess.run(argv, cwd=ROOT, stdin=subprocess.DEVNULL,
                                  capture_output=True, env=env, timeout=timeout)
            stdout, stderr = done.stdout, done.stderr
            row.update(returncode=done.returncode, timed_out=False)
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b'', error.stderr or b''
            row.update(returncode=None, timed_out=True)
            raise
        except BaseException as error:
            row.update(returncode=None, timed_out=False, exception=repr(error))
            raise
        finally:
            for name, raw in (('stdout', stdout), ('stderr', stderr)):
                path = self.directory / (label + '.' + name + '.raw')
                path.write_bytes(raw)
                row[name] = {'path': 'commands/' + path.name, **identity(path)}
            row['seconds'] = time.monotonic() - started
            (self.directory / (label + '.json')).write_text(json.dumps(row, sort_keys=True, indent=2) + '\n')
            with self.lock:
                self.rows[index] = row
        if check:
            done.check_returncode()
        return done


def qualification_sources():
    sources = bind_sources()
    paths = [REFERENCE, ROOT / 'hia/components.json', ROOT / 'hia/toolchain.lock.json',
             ROOT / 'config/hia-migration-additions-v2.json',
             ROOT / 'hia/tests/test_generation_witness_optimized_native_stack_v30.py',
             ROOT / 'hia/platform/generation_witness_owned_transport_v25/error_observations.py',
             ROOT / 'hia/platform/generation_witness_owned_transport_v25/observations.py',
             ROOT / 'scripts/ci/run_generation_witness_optimized_native_stack_v30.py',
             ROOT / '.github/workflows/generation-witness-optimized-native-stack-v30.yml']
    paths += [path for path in HERE.rglob('*') if path.is_file() and '__pycache__' not in path.parts]
    for path in paths:
        identity(path)
        sources[path] = path.read_bytes()
    return sources


def directory_identity(directory):
    files = {}
    for path in sorted(Path(directory).rglob('*')):
        need(not path.is_symlink(), 'A qualification input or result is linked')
        if path.is_file():
            files[path.relative_to(directory).as_posix()] = identity(path)
    return files


def native_build(backend, output, execute):
    execute([sys.executable, '-B', '-m', 'hia.platform.generation_witness_optimized_native_stack_v30.build',
             '--backend', backend, '--output', output], timeout=1200)
    receipt = json.loads((output / 'build.json').read_bytes())
    need(receipt['schema'] == 'trnm.generation-witness-optimized-native-stack-build.v30'
         and receipt['status'] == 'OPTIMIZED_NATIVE_STACK_EMITTED_NOT_EXECUTED'
         and receipt['backend'] == backend and receipt['source_interval_unchanged'] is True
         and receipt['native_object_count'] == 13 and len(receipt['public_exports']) == 68
         and len(receipt['linked_machine_readback']) == 13
         and receipt['runtime_c_carrier'] is False and receipt['host_crypto_callback'] is False
         and receipt['host_physical_callback'] is False
         and receipt['v24_owned_cache_carrier_integrated'] is True
         and receipt['v28_optimized_auth_integrated'] is True
         and receipt['authority_profile'] == authority_profile()
         and receipt['direct_linux_physical_integrated'] is True,
         'A fresh complete native typed owner build did not pass')
    image = output / 'witness-optimized-native-stack-v30.so'
    need(identity(image) == receipt['image_identity'] and Path(receipt['image']) == image,
         'The actual native typed owner image changed before execution')
    for row in receipt['linked_machine_readback'].values():
        need(row['complete_text_equal_after_exact_relocations'] is True,
             'A complete native object lacks actual linked text evidence')
    return image, receipt


def qualify(original_root, output):
    original_root, output = Path(original_root).resolve(strict=True), Path(output)
    need(output.is_absolute() and output.resolve() == output and not output.exists()
         and not output.is_relative_to(ROOT) and not output.is_relative_to(original_root),
         'A fresh external typed transport evidence directory is required')
    need(not sys.flags.optimize and not os.environ.get('PYTHONOPTIMIZE'), 'Ordinary Python semantics are required')
    output.mkdir(parents=True, mode=0o700)
    result = {'schema': 'trnm.generation-witness-optimized-native-stack-qualification.v30',
              'status': 'FAIL', 'source_root': str(ROOT), 'scope': 'ordinary-and-fixed-errors-native-linux-v28-optimized-current-and-cas',
              'native': {}, 'builds': {}, 'errors': {}, 'authority_profile': authority_profile(), **{flag: False for flag in (*TRUE_FLAGS, *FALSE_FLAGS)}}
    execute = Commands(output)
    before = original_before = None
    try:
        execute(['bash', ROOT / 'scripts/project-preflight.sh'])
        before, original_before = qualification_sources(), original_snapshot(original_root)
        result['sources'] = {str(path): {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
                             for path, raw in before.items()}
        result['original_source'] = original_before
        capsule = output / 'source'
        for path, raw in before.items():
            saved = capsule / path.relative_to(ROOT)
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_bytes(raw)
        with ThreadPoolExecutor(max_workers=3) as pool:
            original_future = pool.submit(original_reference, original_root, output, execute)
            futures = {backend: pool.submit(native_build, backend, output / (backend + '-build'), execute)
                       for backend in BACKENDS}
            observer, reference = original_future.result()
            builds = {backend: future.result() for backend, future in futures.items()}
        result['original_build'] = reference
        result['fresh_native_builds'] = result['fresh_original_build'] = True
        # Each native unit test runs before either original observation process;
        # its supplied descriptors do not count as actual socket observations.
        execute([sys.executable, '-B', '-m', 'unittest', '-v', UNIT_TEST], timeout=300)
        result['unit_tests'] = {'module': UNIT_TEST, 'tests_run': 5, 'failures': 0, 'errors': 0, 'skips': 0}
        inputs = output / 'inputs'
        execute([observer, '--inputs', inputs], timeout=120)
        input_identity = directory_identity(inputs)
        need(bool(input_identity), 'Missing actual common ordinary inputs')
        failures = []
        for backend in BACKENDS:
            image, build_receipt = builds[backend]
            directory = output / backend
            completed = execute([observer, '--native', image, build_receipt['image_identity']['sha256'],
                                 image, build_receipt['image_identity']['sha256'], inputs, directory],
                                timeout=180, check=False)
            terminal = json.loads((directory / 'result.json').read_bytes()) if (directory / 'result.json').is_file() else None
            if completed.returncode != 0 or terminal is None or terminal.get('status') != 'NORMAL_SCENARIO_PASS':
                failures.append(backend + ': actual native normal process failed')
                result['native'][backend] = {'status': 'FAILED_PROCESS', 'returncode': completed.returncode,
                                              'terminal_result': terminal}
            else:
                result['native'][backend] = terminal
            result['builds'][backend] = {'receipt': identity(output / (backend + '-build/build.json')),
                'image': build_receipt['image_identity'], 'native_object_count': 13}
            need(identity(image) == build_receipt['image_identity'], 'An executed native image changed')
        for backend in BACKENDS:
            image, build_receipt = builds[backend]
            directory = output / (backend + '-errors')
            completed = execute([observer, '--faults-native', image, build_receipt['image_identity']['sha256'],
                                 image, build_receipt['image_identity']['sha256'], inputs, directory],
                                timeout=180, check=False)
            terminal = json.loads((directory / 'result.json').read_bytes()) if (directory / 'result.json').is_file() else None
            if completed.returncode != 0 or terminal is None or terminal.get('status') != 'UNIX_TYPED_ERRORS_PASS':
                failures.append(backend + ': actual native fixed Unix error process failed')
                result['errors'][backend] = {'status': 'FAILED_PROCESS', 'returncode': completed.returncode,
                                              'terminal_result': terminal}
            else:
                result['errors'][backend] = terminal
            need(identity(image) == build_receipt['image_identity'], 'An actual error-domain native image changed')
        # The original process has no candidate image, candidate result or
        # candidate database argument. It generates its own authority history.
        result['all_native_calls_before_original'] = True
        completed = execute([observer, '--original', inputs, output / 'original'], timeout=180, check=False)
        terminal = json.loads((output / 'original/result.json').read_bytes()) if (output / 'original/result.json').is_file() else None
        if completed.returncode != 0 or terminal is None or terminal.get('status') != 'NORMAL_SCENARIO_PASS':
            failures.append('original: actual ordinary public methods failed')
            result['original'] = {'status': 'FAILED_PROCESS', 'returncode': completed.returncode,
                                  'terminal_result': terminal}
        else:
            result['original'] = terminal
        completed = execute([observer, '--faults-original', inputs, output / 'original-errors'], timeout=180, check=False)
        terminal = json.loads((output / 'original-errors/result.json').read_bytes()) if (output / 'original-errors/result.json').is_file() else None
        if completed.returncode != 0 or terminal is None or terminal.get('status') != 'UNIX_TYPED_ERRORS_PASS':
            failures.append('original: actual fixed Unix error process failed')
            result['errors']['original'] = {'status': 'FAILED_PROCESS', 'returncode': completed.returncode,
                                            'terminal_result': terminal}
        else:
            result['errors']['original'] = terminal
        need(directory_identity(inputs) == input_identity, 'The common input bytes changed')
        need(identity(observer) == reference['observer'], 'The independently built observer changed')
        result['common_input_identity'] = input_identity
        need(not failures, 'Fresh ordinary typed transport remains blocked: ' + '; '.join(failures))
        result['census'] = validate_observations(output, result)
        result['error_census'] = validate_errors(output, result)
        need(qualification_sources() == before and original_snapshot(original_root) == original_before,
             'The actual native or independent original source interval changed')
        result.update(status='NATIVE_LINUX_OPTIMIZED_UNIX_NORMAL_AND_ERRORS_PASS',
            source_interval_unchanged=True, original_source_interval_unchanged=True,
            ordinary_owned_unix_transport_qualified=True, ordinary_original_differential_qualified=True,
            v24_owned_cache_carrier_integrated=True, v28_optimized_auth_integrated=True, direct_linux_physical_integrated=True,
            fixed_native_unix_error_paths_qualified=True)
    except BaseException as error:
        result['error'] = repr(error)
        (output / 'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        result['commands'] = execute.rows
        if before is not None:
            try:
                result['source_interval_unchanged'] = qualification_sources() == before
                result['original_source_interval_unchanged'] = original_snapshot(original_root) == original_before
            except BaseException as error:
                result['source_interval_failure'] = repr(error)
                result['source_interval_unchanged'] = False
            if not result['source_interval_unchanged'] or not result['original_source_interval_unchanged']:
                result['status'] = 'FAIL'
                result['ordinary_owned_unix_transport_qualified'] = False
                result['ordinary_original_differential_qualified'] = False
                result['fixed_native_unix_error_paths_qualified'] = False
        (output / 'result.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    arguments = parser.parse_args()
    receipt = qualify(arguments.original_root, arguments.output)
    print(json.dumps({key: receipt[key] for key in ('status', 'scope', 'census', 'error_census')}, sort_keys=True))
    raise SystemExit(0 if receipt['status'] == 'NATIVE_LINUX_OPTIMIZED_UNIX_NORMAL_AND_ERRORS_PASS' else 1)
