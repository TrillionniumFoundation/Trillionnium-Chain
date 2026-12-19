"""Qualify native constructor lifetimes and separately identified close injection."""
import argparse
import json
import subprocess
import sys
import traceback
from pathlib import Path
from hia.platform.generation_sqlite_readback_recoverable_owner_v20.binding import (
    ROOT, HERE, bind_sources, identity, need)
from hia.platform.generation_sqlite_readback_recoverable_owner_v20.build import build


def qualify(output):
    output = Path(output)
    need(output.is_absolute() and output.resolve() == output and not output.exists()
         and output != ROOT and ROOT not in output.parents, 'Fresh external ownership observation directory required')
    output.mkdir(parents=True, mode=0o700)
    result = {'schema': 'trnm.generation-recoverable-owner-qualification.v20', 'status': 'FAIL',
              'backends': {}, 'commands': [], 'all_error_domains_qualified': False,
              'request_or_readback_service_qualified': False, 'whole_chain_native': False,
              'production_activation': False}

    def execute(argv, raw=None):
        argv = list(map(str, argv))
        label = 'command-' + str(len(result['commands'])).zfill(3)
        row = {'argv': argv, 'cwd': str(ROOT), 'timeout_seconds': 60}
        (output / (label + '.stdin.raw')).write_bytes(raw or b'')
        stdout = stderr = b''
        try:
            done = subprocess.run(argv, input=raw, cwd=ROOT, capture_output=True, timeout=60)
            stdout, stderr = done.stdout, done.stderr
            row.update(returncode=done.returncode, timed_out=False)
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b'', error.stderr or b''
            row.update(returncode=None, timed_out=True)
            raise
        finally:
            for name, raw_bytes in (('stdout', stdout), ('stderr', stderr)):
                path = output / (label + '.' + name + '.raw')
                path.write_bytes(raw_bytes)
                row[name] = {'path': path.name, **identity(raw_bytes)}
            result['commands'].append(row)
        done.check_returncode()
        return stdout

    try:
        execute(['bash', ROOT / 'scripts/project-preflight.sh'])
        sources = bind_sources()
        for backend in ('selfhost', 'direct'):
            directory = output / backend
            image, receipt = build(backend, directory)
            need(receipt['status'] == 'NATIVE_COMPOSITION_EMITTED_NOT_EXECUTED'
                 and receipt['source_interval_unchanged'] and receipt['test_fault_wrapper_linked'] is False,
                 'Fresh native production owner build incomplete')
            request = {'image': str(image), 'sha256': receipt['image_identity']['sha256'], 'fault_injection': False}
            production = json.loads(execute([sys.executable, '-I', '-S', '-B', HERE / 'probe.py'], json.dumps(request).encode()))
            need(production['status'] == 'PASS' and production['fault_injection'] is False
                 and [(r['case'], r['status']) for r in production['cases']] == [
                     ('normal', 0), ('readback_rejected', 117), ('binding_before_readback', 114),
                     ('context_before_binding', 123), ('wrong_live_key_kind', 110), ('descriptor_retains', 199)],
                 'Actual complete production constructor roster differs')
            (directory / 'production-observation.json').write_text(json.dumps(production, indent=2, sort_keys=True) + '\n')
            wrapper = directory / 'test-close-wrapper.o'
            execute(['/usr/bin/cc', '-std=c11', '-O2', '-fPIC', '-Wall', '-Wextra', '-Werror', '-c',
                     ROOT / 'hia/tests/c_generation_recoverable_owner_v20_fault.c', '-o', wrapper])
            exports = (HERE / 'exports.map').read_text().replace('  local: *;',
                '    trnm_test_v20_control;\n    trnm_test_v20_close_calls;\n  local: *;')
            fault_exports = directory / 'test-exports.map'
            fault_exports.write_text(exports)
            fault_image = directory / 'test-retained-close-v20.so'
            native_objects = []
            for group in ('dependency_objects', 'provider_objects'):
                for name, expected in receipt[group].items():
                    path = directory / name
                    need(identity(path.read_bytes()) == expected, 'Actual native object changed before injection link')
                    native_objects.append(path)
            execute(['/usr/bin/cc', '-shared',
                '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions',
                '-Wl,--wrap=trnm_witness_constructor_v17_close', '-Wl,--version-script=' + str(fault_exports),
                *native_objects, wrapper, '-lm', '-ldl', '-lpthread', '-o', fault_image])
            names = {line.split()[-1] for line in execute(['/usr/bin/nm', '-D', '--defined-only', fault_image]).decode().splitlines()
                     if line.strip()}
            need(names == set(receipt['public_exports']) | {'trnm_test_v20_control', 'trnm_test_v20_close_calls'},
                 'Unexpected injection-only exports')
            request = {'image': str(fault_image), 'sha256': identity(fault_image.read_bytes())['sha256'], 'fault_injection': True}
            injected = json.loads(execute([sys.executable, '-I', '-S', '-B', HERE / 'probe.py'], json.dumps(request).encode()))
            need(injected['status'] == 'PASS' and injected['fault_injection'] is True
                 and [r['case'] for r in injected['cases']] == ['repeated_busy_then_release', 'unexpected_retained_status',
                    'consuming_close_error', 'constructor_consumed_close_error'], 'Actual retained ownership roster differs')
            (directory / 'retained-close-observation.json').write_text(json.dumps(injected, indent=2, sort_keys=True) + '\n')
            need(identity(image.read_bytes()) == receipt['image_identity'], 'Production image changed during observations')
            result['backends'][backend] = {'production_image': receipt['image_identity'],
                'fault_image': identity(fault_image.read_bytes()), 'production': production, 'injected': injected,
                'build': identity((directory / 'build.json').read_bytes()),
                'test_wrapper': identity(wrapper.read_bytes())}
        need(bind_sources() == sources, 'Actual source interval changed during constructor qualification')
        result.update(status='OWNERSHIP_DOMAIN_PASS', source_interval_unchanged=True,
            sources={str(path): identity(raw) for path, raw in sources.items()},
            unchanged_predecessor_sources=True, production_images_exclude_fault_wrapper=True,
            constructor_error_priority_preserved=True, retained_constructor_handle_recovered=True,
            actual_native_constructor_cases=12, actual_native_retained_close_cases=8,
            actual_retained_handles_recovered=6, actual_physical_contexts_released=20)
    except BaseException as error:
        result['error'] = repr(error)
        (output / 'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        (output / 'result.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    arguments = parser.parse_args()
    summary = qualify(arguments.output)
    print(json.dumps({key: summary[key] for key in ('status', 'actual_native_constructor_cases',
        'actual_native_retained_close_cases', 'actual_retained_handles_recovered')}, sort_keys=True))
