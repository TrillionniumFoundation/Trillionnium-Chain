"""Link the optimized V30 authority into the retained native persistent mutation."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import traceback

from hia.platform.generation_optimized_native_mutation_v31.binding import ROOT, bind_sources, identity, need
from hia.platform.generation_optimized_native_mutation_v31.contract import (
    BUILD_SCHEMA, BUILD_STATUS, COMPILER_SHA, IMAGE_NAME, LINK_FLAGS, MUTATION_PROFILE,
    NATIVE_OBJECTS, PROVIDER_OBJECTS, REMOVED_OBJECTS, RETAINED_OBJECTS, V30_OBJECTS,
    object_origin, profile)
from hia.platform.generation_native_mutation_v29.build import build as build_retained
from hia.platform.generation_witness_optimized_native_stack_v30.build import build as build_witness
from hia.platform.generation_witness_constructor_v17.link_readback import check_object
from hia.platform.generation_sqlite_fenced_prepare_v21.link_readback import check_carrier
from hia.platform.generation_sqlite_owner_v2.link_readback import check_linked_provider
from hia.tools import toolchain
from hia.platform.generation_optimized_native_mutation_v31.elf_exports import public_exports as actual_public_exports


def build(backend, output):
    output = Path(output)
    need(backend in ('selfhost', 'direct') and output.is_absolute()
         and output.resolve() == output and not output.exists() and not output.is_relative_to(ROOT),
         'Fresh external optimized mutation output required')
    output.mkdir(parents=True, mode=0o700)
    report = {
        'schema': BUILD_SCHEMA, 'status': 'FAIL', 'backend': backend, 'commands': [],
        'native_constructor_execution_qualified': False, 'native_mutation_execution_qualified': False,
        'runtime_c_carrier': False, 'host_business_decision_proxy': False,
        'host_crypto_callback_used': False, 'host_physical_callback_used': False,
        'predecessor_qualification_inherited': False,
        'whole_chain_native': False, 'production_activation': False,
    }

    def execute(argv):
        argv = list(map(str, argv))
        prefix = 'command-' + str(len(report['commands'])).zfill(3)
        (output / (prefix + '.stdin.raw')).write_bytes(b'')
        row = {'argv': argv, 'cwd': str(ROOT), 'timeout_seconds': 60}
        stdout = stderr = b''
        try:
            done = subprocess.run(argv, cwd=ROOT, stdin=subprocess.DEVNULL,
                                  capture_output=True, timeout=60)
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
                path = output / (prefix + '.' + name + '.raw')
                path.write_bytes(raw)
                row[name] = {'path': path.name, **identity(path)}
            report['commands'].append(row)
        done.check_returncode()
        return stdout

    before = None
    interval_error = None
    try:
        execute(['bash', ROOT / 'scripts/project-preflight.sh'])
        before = bind_sources()
        compiler = Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True)
        need(identity(compiler)['sha256'] == COMPILER_SHA
             and os.environ['HIA_NATIVE_COMPILER_SHA256'] == COMPILER_SHA,
             'The actual pinned native compiler is required')
        toolchain.pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols

        retained_directory = output / 'retained-v29' / (backend + '-build')
        _, retained = build_retained(backend, retained_directory)
        need(retained['schema'] == 'trnm.generation-native-mutation-build.v29'
             and retained['status'] == 'NATIVE_MUTATION_EMITTED_NOT_EXECUTED'
             and retained['source_interval_unchanged'] is True
             and retained['original_mutation_program_preserved'] is True
             and retained['native_object_count'] == 33 and retained['provider_object_count'] == 3
             and set(retained['dependency_objects']) == set(RETAINED_OBJECTS + REMOVED_OBJECTS)
             and set(retained['provider_objects']) == set(PROVIDER_OBJECTS),
             'The fresh retained mutation build or exact object roster differs')
        witness_directory = output / 'optimized-v30' / (backend + '-build')
        _, witness = build_witness(backend, witness_directory)
        need(witness['schema'] == 'trnm.generation-witness-optimized-native-stack-build.v30'
             and witness['status'] == 'OPTIMIZED_NATIVE_STACK_EMITTED_NOT_EXECUTED'
             and witness['source_interval_unchanged'] is True
             and witness['native_object_count'] == 13
             and witness['v24_owned_cache_carrier_integrated'] is True
             and witness['v28_optimized_auth_integrated'] is True
             and witness['direct_linux_physical_integrated'] is True
             and tuple(witness['dependency_objects']) == V30_OBJECTS,
             'The fresh optimized Witness build or authority profile differs')
        selected_profile = profile()
        need(witness['authority_profile'] == selected_profile['signing_authority'],
             'The actual optimized authority is not the declared V31 authority')
        report['predecessor_builds'] = {
            'retained_mutation': {'receipt': identity(retained_directory / 'build.json'),
                'image': retained['image_identity'], 'native_object_count': 33, 'provider_object_count': 3},
            'optimized_witness': {'receipt': identity(witness_directory / 'build.json'),
                'image': witness['image_identity'], 'native_object_count': 13},
        }
        predecessors = {'retained_mutation': retained, 'optimized_witness': witness}
        dependencies = []
        origins = {}
        for name in NATIVE_OBJECTS:
            role, source = object_origin(name, retained_directory, witness_directory)
            parent = predecessors[role]
            expected = parent['dependency_objects'][source.name]
            anchor = parent['linked_machine_readback'][source.name]['anchor']
            need(identity(source) == expected, 'An actual predecessor object changed: ' + name)
            target = output / name
            shutil.copy2(source, target)
            need(identity(target) == expected, 'A final native object copy differs: ' + name)
            dependencies.append((target, anchor))
            origins[name] = {'predecessor': role, 'path': str(source), 'identity': expected, 'anchor': anchor}
        provider_paths = []
        provider_origins = {}
        for name in PROVIDER_OBJECTS:
            source, target = retained_directory / name, output / name
            expected = retained['provider_objects'][name]
            need(identity(source) == expected, 'The retained SQLite provider changed')
            shutil.copy2(source, target)
            need(identity(target) == expected, 'The final SQLite provider copy differs')
            provider_paths.append(target)
            provider_origins[name] = {'path': str(source), 'identity': expected}
        need(len(dependencies) == 33 and len(provider_paths) == 3
             and not set(REMOVED_OBJECTS).intersection(path.name for path, _ in dependencies),
             'The complete optimized mutation link roster differs')
        image = output / IMAGE_NAME
        execute(['/usr/bin/cc', '-shared', LINK_FLAGS,
                 '-Wl,--version-script=' + str(ROOT / MUTATION_PROFILE / 'exports.map'),
                 *[path for path, _ in dependencies], *provider_paths,
                 '-lm', '-ldl', '-lpthread', '-o', image])
        exports = json.loads((ROOT / MUTATION_PROFILE / 'exports.json').read_bytes())
        wanted = set(exports['pq_auth']) | set(exports['composition'])
        actual = sorted(line.split()[-1] for line in
                        execute(['/usr/bin/nm', '-D', '--defined-only', image]).decode().splitlines()
                        if line.strip())
        need(len(actual) == 62 and set(actual) == wanted,
             'The retained mutation ABI and complete PQ exports differ')
        permitted = {'trnm_task_provider', 'trnm_task_provider_new', 'trnm_task_provider_reset',
                     'trnm_task_provider_free'}
        for path, _ in dependencies:
            permitted.update(inspect_object_symbols(path.read_bytes(), 'ELF64', 62)['defined'])
        raw_image = image.read_bytes()
        elf_exports = actual_public_exports(raw_image, wanted)
        need(elf_exports == actual, 'The actual ELF public symbols differ from the retained ABI')
        links = {}
        for path, anchor in dependencies:
            if path.name == 'v21-carrier.o':
                links[path.name] = {'anchor': anchor,
                    **check_carrier(raw_image, path.read_bytes(), observed=False)}
            else:
                links[path.name] = check_object(raw_image, path.read_bytes(), anchor, permitted)
        provider_links = check_linked_provider(raw_image,
            (output / 'provider-provider.o').read_bytes(), (output / 'provider-witness.o').read_bytes(),
            (output / 'provider-sqlite.o').read_bytes())
        need(bind_sources() == before, 'The actual optimized mutation source interval changed')
        report.update(
            status=BUILD_STATUS, profile=selected_profile, image=str(image), image_identity=identity(image),
            native_object_count=33, provider_object_count=3, public_exports=actual,
            elf_public_exports=elf_exports, actual_elf_exports_verified=True,
            dependency_objects={path.name: identity(path) for path, _ in dependencies},
            provider_objects={path.name: identity(path) for path in provider_paths},
            object_origins=origins, provider_origins=provider_origins,
            removed_witness_objects=list(REMOVED_OBJECTS),
            linked_machine_readback=links, sqlite_direct_targets=provider_links,
            source_interval_unchanged=True, sources={str(path): identity(path) for path in before},
            same_image_native_pq=True, same_image_fenced_prepare=True, same_image_physical_checkpoint=True,
            same_image_typed_transport=True, same_image_direct_linux_io=True,
            v24_owned_cache_carrier_integrated=True, v28_optimized_auth_integrated=True,
            factory_descriptor_bytes=32, host_physical_callback_functions=0,
            original_mutation_program_preserved=True, retained_public_abi_unchanged=True)
    except BaseException as error:
        report['error'] = repr(error)
        (output / 'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        if before is not None:
            try:
                report['source_interval_unchanged'] = bind_sources() == before
                need(report['source_interval_unchanged'], 'Source interval changed, including a failed build')
            except BaseException as error:
                interval_error = error
                report.update(status='FAIL', source_interval_failure=repr(error))
                (output / 'source-interval-failure.txt').write_text(traceback.format_exc())
        (output / 'build.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
        if interval_error is not None:
            raise interval_error
    return image, report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', choices=('selfhost', 'direct'), required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    _, result = build(args.backend, args.output)
    need(result['status'] == BUILD_STATUS, 'The actual optimized mutation build failed')
    print(json.dumps({key: result[key] for key in ('status', 'backend', 'image_identity')}, sort_keys=True))
