"""Execute V31 optimized persistent mutation before the unchanged original Node."""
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

from hia.platform.generation_optimized_native_mutation_v31.binding import HERE, ROOT, bind_sources, need
from hia.platform.generation_optimized_native_mutation_v31.contract import profile
from hia.platform.generation_owned_mutation_v22.checkpoint_build import identity
from hia.platform.generation_native_mutation_v29.original_build import REFERENCE, original_reference, original_snapshot

TEST = ROOT / 'hia/tests/test_generation_optimized_native_mutation_v31.py'
BACKENDS = ('selfhost', 'direct')
TRUE_FLAGS = ('source_interval_unchanged', 'original_source_interval_unchanged',
    'all_native_calls_before_original', 'fresh_native_builds', 'fresh_original_build',
    'native_constructor_execution_qualified', 'native_mutation_execution_qualified',
    'original_node_mutation_differential_qualified', 'factory_ownership_qualified',
    'native_mutation_error_cases_qualified', 'original_error_differential_qualified',
    'v24_signing_cache_integrated', 'direct_linux_physical_integrated',
    'v24_owned_cache_carrier_integrated', 'v28_optimized_auth_integrated',
    'retained_public_abi_unchanged')
FALSE_FLAGS = ('oracle_result_supplied_to_native', 'old_native_images_reused',
    'old_original_libraries_reused', 'runtime_c_carrier', 'host_business_decision_proxy',
    'host_crypto_callback_used', 'host_physical_callback_used', 'test_fault_wrapper_linked',
    'all_constructor_error_domains_qualified', 'all_error_domains_qualified',
    'crash_recovery_qualified', 'concurrency_failure_domain_qualified',
    'inherited_deadline_profile_qualified', 'late_receipt_timing_experiment',
    'deadline_performance_closed', 'production_syscall_provider_retired',
    'full_original_constructor_retired', 'external_independent_administration_qualified',
    'node_owner_retirement_accepted', 'whole_chain_native', 'production_activation',
    'predecessor_qualification_inherited')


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
            (self.directory / (label + '.json')).write_text(json.dumps(row, indent=2, sort_keys=True) + '\n')
            with self.lock:
                self.rows[index] = row
        if check:
            done.check_returncode()
        return done


def qualification_sources():
    sources = bind_sources()
    paths = [REFERENCE, TEST, ROOT / 'hia/tests/test_generation_optimized_native_mutation_v31_exports.py',
             ROOT / 'hia/components.json', ROOT / 'hia/toolchain.lock.json',
             ROOT / 'config/hia-migration-additions-v2.json',
             ROOT / 'scripts/ci/run_generation_optimized_native_mutation_v31.py',
             ROOT / '.github/workflows/generation-optimized-native-mutation-v31.yml']
    paths += [path for path in HERE.rglob('*') if path.is_file() and '__pycache__' not in path.parts]
    for path in paths:
        identity(path)
        need(not path.is_symlink() and path.resolve(strict=True) == path,
             'Canonical actual mutation qualification source required')
        sources[path] = path.read_bytes()
    return sources


def directory_identity(directory):
    files = {}
    for path in sorted(directory.rglob('*')):
        need(not path.is_symlink(), 'Linked qualification fixture or result')
        if path.is_file():
            files[str(path.relative_to(directory))] = identity(path)
    return files


def native_build(backend, output, execute):
    execute([sys.executable, '-B', '-m', 'hia.platform.generation_optimized_native_mutation_v31.build',
             '--backend', backend, '--output', output], timeout=1200)
    receipt = json.loads((output / 'build.json').read_bytes())
    need(receipt['schema'] == 'trnm.generation-optimized-native-mutation-build.v31'
         and receipt['status'] == 'OPTIMIZED_NATIVE_MUTATION_EMITTED_NOT_EXECUTED'
         and receipt['backend'] == backend and receipt['source_interval_unchanged'] is True
         and receipt['native_object_count'] == 33 and receipt['provider_object_count'] == 3
         and len(receipt['public_exports']) == 62 and len(receipt['linked_machine_readback']) == 33
         and receipt['runtime_c_carrier'] is False and receipt['host_business_decision_proxy'] is False
         and receipt['host_physical_callback_used'] is False
         and receipt['host_physical_callback_functions'] == 0
         and receipt['same_image_typed_transport'] is True
         and receipt['same_image_direct_linux_io'] is True
         and receipt['original_mutation_program_preserved'] is True
         and receipt['factory_descriptor_bytes'] == 32
         and receipt['profile'] == profile()
         and receipt['v24_owned_cache_carrier_integrated'] is True
         and receipt['v28_optimized_auth_integrated'] is True
         and receipt['retained_public_abi_unchanged'] is True
         and receipt['predecessor_qualification_inherited'] is False,
         'Fresh complete native mutation build did not pass')
    image = output / 'generation-optimized-native-mutation-v31.so'
    need(identity(image) == receipt['image_identity'] and Path(receipt['image']) == image,
         'Actual native mutation image changed before execution')
    for row in receipt['linked_machine_readback'].values():
        need(row['complete_text_equal_after_exact_relocations'] is True,
             'A complete native object lacks actual linked-text evidence')
    return image, receipt


def read_terminal_result(directory, failure=None):
    """Preserve terminal-read diagnostics without replacing a process failure."""
    observed = None
    try:
        observed = json.loads((directory / 'result.json').read_bytes())
        need(type(observed) is dict and type(observed.get('schema')) is str
             and type(observed.get('status')) is str,
             'Terminal result is not a complete schema/status object')
        if failure is None:
            return observed
    except Exception as terminal_error:
        return {'status': 'FAILED_PROCESS',
                'error': repr(terminal_error if failure is None else failure),
                'terminal_result': observed, 'terminal_read_error': repr(terminal_error)}
    return {'status': 'FAILED_PROCESS', 'error': repr(failure), 'terminal_result': observed}


def observe_errors(execute, argv, directory, expected_status, failures, label):
    """Retain a failed process and continue to its independent physical inspection."""
    try:
        completed = execute(argv, timeout=180, check=False)
        need(completed.returncode == 0, label + ' exited ' + str(completed.returncode))
        observed = read_terminal_result(directory)
        need(observed['status'] == expected_status, label + ' did not complete its observed matrix')
        return observed
    except Exception as error:
        failures.append(label + ': ' + repr(error))
        return read_terminal_result(directory, failure=error)


def qualify(original_root, output):
    from hia.platform.generation_native_mutation_v29.observations import (
        validate_observations, validate_factory_ownership)
    from hia.platform.generation_native_mutation_v29.error_observations import validate_error_observations
    original_root, output = Path(original_root).resolve(strict=True), Path(output)
    need(output.is_absolute() and output.resolve() == output and not output.exists()
         and not output.is_relative_to(ROOT) and not output.is_relative_to(original_root),
         'Fresh external mutation evidence directory required')
    need(not sys.flags.optimize and not os.environ.get('PYTHONOPTIMIZE'),
         'Ordinary Python semantics are required')
    output.mkdir(parents=True, mode=0o700)
    result = {'schema': 'trnm.generation-optimized-native-mutation-qualification.v31',
              'status': 'FAIL', 'source_root': str(ROOT), 'profile': profile(), 'native': {},
              'candidate_inspections': {}, 'builds': {}, 'factory_ownership': {},
              'errors': {}, 'error_inspections': {},
              **{flag: False for flag in (*TRUE_FLAGS, *FALSE_FLAGS)}}
    execute = Commands(output)
    before = original_before = None
    try:
        execute(['bash', ROOT / 'scripts/project-preflight.sh'])
        before, original_before = qualification_sources(), original_snapshot(original_root)
        result['sources'] = {str(path): {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
                             for path, raw in before.items()}
        result['original_source'] = original_before
        for path, raw in before.items():
            saved = output / 'source' / path.relative_to(ROOT)
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_bytes(raw)
        with ThreadPoolExecutor(max_workers=3) as pool:
            original_future = pool.submit(original_reference, original_root, output, execute)
            futures = {backend: pool.submit(native_build, backend, output / (backend + '-build'), execute)
                       for backend in BACKENDS}
            observer, original_build = original_future.result()
            builds = {backend: future.result() for backend, future in futures.items()}
        result['original_build'] = original_build
        result['fresh_native_builds'] = result['fresh_original_build'] = True
        inputs = output / 'inputs'
        execute([observer, '--inputs', inputs], timeout=120)
        input_identity = directory_identity(inputs)
        need(bool(input_identity), 'Missing actual common mutation inputs')
        failures = []
        for backend in BACKENDS:
            image, build_receipt = builds[backend]
            directory = output / backend
            try:
                completed = execute([observer, '--native', image, build_receipt['image_identity']['sha256'],
                                     inputs, directory], timeout=180, check=False)
                need(completed.returncode == 0, backend + ' native exited ' + str(completed.returncode))
                result['native'][backend] = read_terminal_result(directory)
                need(result['native'][backend]['status'] == 'NATIVE_NORMAL_PASS',
                     backend + ' did not complete the normal matrix')
            except Exception as error:
                failures.append(backend + ': ' + repr(error))
                result['native'][backend] = read_terminal_result(directory, failure=error)
            result['builds'][backend] = {
                'receipt': identity(output / (backend + '-build/build.json')),
                'image': build_receipt['image_identity'], 'native_object_count': 33, 'provider_object_count': 3,
            }
            need(identity(image) == build_receipt['image_identity'], 'Executed candidate image changed')
        for backend in BACKENDS:
            image, build_receipt = builds[backend]
            directory = output / (backend + '-errors')
            result['errors'][backend] = observe_errors(execute,
                [observer, '--faults-native', image, build_receipt['image_identity']['sha256'],
                 inputs, directory], directory, 'NATIVE_MUTATION_ERRORS_PASS', failures,
                backend + ' mutation errors')
            need(identity(image) == build_receipt['image_identity'],
                 'The native image changed during actual mutation error observations')
        for backend in BACKENDS:
            image, build_receipt = builds[backend]
            directory = output / (backend + '-factory-ownership')
            try:
                completed = execute([observer, '--factory-ownership', image,
                                     build_receipt['image_identity']['sha256'], inputs, directory],
                                    timeout=180, check=False)
                need(completed.returncode == 0,
                     backend + ' factory ownership exited ' + str(completed.returncode))
                result['factory_ownership'][backend] = read_terminal_result(directory)
                need(result['factory_ownership'][backend]['status'] == 'FACTORY_OWNERSHIP_PASS',
                     backend + ' did not complete actual factory ownership observations')
            except Exception as error:
                failures.append(backend + ' factory ownership: ' + repr(error))
                result['factory_ownership'][backend] = read_terminal_result(directory, failure=error)
            need(identity(image) == build_receipt['image_identity'],
                 'The native image changed during actual factory ownership observations')
        # Complete every native normal/error/ownership process before original APIs.
        result['all_native_calls_before_original'] = True
        try:
            original_call = execute([observer, '--original', inputs, output / 'original'], timeout=180, check=False)
            need(original_call.returncode == 0, 'Original V3 process exited ' + str(original_call.returncode))
            result['original'] = read_terminal_result(output / 'original')
            need(result['original']['status'] == 'ORIGINAL_NORMAL_PASS', 'Original V3 normal matrix failed')
        except Exception as error:
            failures.append('original: ' + repr(error))
            result['original'] = read_terminal_result(output / 'original', failure=error)
        directory = output / 'original-errors'
        result['errors']['original'] = observe_errors(execute,
            [observer, '--faults-original', inputs, directory], directory,
            'ORIGINAL_MUTATION_ERRORS_PASS', failures, 'original mutation errors')
        for backend in BACKENDS:
            if result['native'][backend]['status'] != 'NATIVE_NORMAL_PASS':
                inspection = output / (backend + '-failure-inspection')
                checked = execute([observer, '--inspect-failure', inputs, output / backend, inspection],
                                  timeout=180, check=False)
                result.setdefault('failure_inspections', {})[backend] = {
                    'returncode': checked.returncode,
                    'result': read_terminal_result(inspection)}
                continue
            inspection = output / (backend + '-inspection')
            checked = execute([observer, '--inspect-candidate', inputs, output / backend, inspection],
                              timeout=180, check=False)
            if checked.returncode:
                failures.append(backend + ' normal inspection exited ' + str(checked.returncode))
            result['candidate_inspections'][backend] = read_terminal_result(inspection)
        for backend in BACKENDS:
            inspection = output / (backend + '-error-inspection')
            result['error_inspections'][backend] = observe_errors(execute,
                [observer, '--inspect-errors', inputs, output / (backend + '-errors'), inspection],
                inspection, 'MUTATION_ERROR_INSPECTION_PASS', failures,
                backend + ' mutation error inspection')
        need(directory_identity(inputs) == input_identity, 'Common original/candidate inputs changed')
        result['common_input_identity'] = input_identity
        need(not failures, 'Fresh native mutation remains blocked: ' + '; '.join(failures))
        census = validate_observations(output, result)
        factory_census = validate_factory_ownership(output, result)
        error_census = validate_error_observations(output, result)
        need(directory_identity(inputs) == input_identity, 'Common original/candidate inputs changed')
        need(identity(observer) == original_build['observer'], 'Actual original observer executable changed')
        need(qualification_sources() == before and original_snapshot(original_root) == original_before,
             'Actual mutation or original source interval changed')
        result.update(status='OPTIMIZED_NATIVE_MUTATION_DOMAIN_PASS',
            source_interval_unchanged=True, original_source_interval_unchanged=True,
            all_native_calls_before_original=True, common_input_identity=input_identity,
            native_constructor_execution_qualified=True, native_mutation_execution_qualified=True,
            original_node_mutation_differential_qualified=True,
            factory_ownership_qualified=True,
            native_mutation_error_cases_qualified=True, original_error_differential_qualified=True,
            v24_signing_cache_integrated=True, direct_linux_physical_integrated=True,
            v24_owned_cache_carrier_integrated=True, v28_optimized_auth_integrated=True,
            retained_public_abi_unchanged=True,
            factory_ownership_census=factory_census,
            error_census=error_census,
            census=census, sources={str(path): identity(path) for path in before},
            original_source=original_before)
    except BaseException as error:
        result['error'] = repr(error)
        (output / 'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        interval_error = None
        if before is not None and original_before is not None:
            try:
                result['source_interval_unchanged'] = qualification_sources() == before
                result['original_source_interval_unchanged'] = original_snapshot(original_root) == original_before
                need(result['source_interval_unchanged'] and result['original_source_interval_unchanged'],
                     'Actual mutation/original source interval changed, including failed observations')
            except Exception as error:
                interval_error = error
                result.update(status='FAIL', source_interval_failure=repr(error))
                (output / 'source-interval-failure.txt').write_text(traceback.format_exc())
        result['commands'] = execute.rows
        (output / 'result.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
        if interval_error is not None:
            raise interval_error
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-root', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    result = qualify(args.original_root, args.output)
    print(json.dumps({'status': result['status'], 'census': result['census'],
                      'factory_ownership_census': result['factory_ownership_census'],
                      'error_census': result['error_census']}, sort_keys=True))
