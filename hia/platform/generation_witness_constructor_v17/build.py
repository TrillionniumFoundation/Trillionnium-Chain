"""Fresh repository composition of the actual native PQ, binding and request owners."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback
from types import SimpleNamespace

PROFILE = Path(__file__).resolve().parent
ROOT = PROFILE.parents[2]
REFERENCE = ROOT
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from hia.platform.generation_witness_constructor_v17.binding import bind_sources,frozen_inputs
from hia.platform.pq_auth.build_owned import Build as PqBuild
from hia.platform.generation_witness_request_v16.build import LinkedRequest
from hia.tools import toolchain as tooling
COMPILER_SHA = '87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), 'Actual regular source/artifact required: ' + str(path))
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    need(spec is not None and spec.loader is not None, 'Actual build helper required')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(backend, output):
    output=Path(output)
    need(backend in ('selfhost','direct') and output.is_absolute() and output.resolve()==output
         and not output.exists() and output!=ROOT and ROOT not in output.parents,
         'Fresh canonical native output outside the source checkout required')
    output.mkdir(mode=0o700,parents=True)
    args=SimpleNamespace(backend=backend,output=output,
        pq_build=output/'native-pq-dependency',request_build=output/'native-request-dependency')
    report = {'schema': 'trnm.generation-witness-constructor-native-build.v17', 'status': 'FAIL',
              'backend': args.backend, 'native_pq_dependency_backend': 'selfhost',
              'source_layout':'repository','fresh_native_dependencies':True,
              'runtime_c_carrier': False, 'host_crypto_callback_used': False,
              'constructor_composition_executed': False, 'normal_protocol_qualified': False,
              'provider_boundaries_retired': False, 'whole_chain_native': False,
              'production_activation': False, 'commands': [], 'units': {}}
    sources = {}
    source_capsule = {}

    def capture(path):
        path = Path(path).resolve(strict=True)
        value = identity(path)
        if str(path) in sources:
            need(sources[str(path)] == value, 'Source changed during capture')
            return
        sources[str(path)] = value
        label = hashlib.sha256(str(path).encode()).hexdigest()[:32]
        captured = output / 'inputs' / label / path.name
        captured.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, captured)
        need(identity(captured) == value, 'Actual source capsule copy differs')
        source_capsule[str(path)] = {'path': captured.relative_to(output).as_posix(),
                                    'mode': path.stat().st_mode & 0o777, **value}

    def execute(argv, raw=None):
        args_ = list(map(str, argv))
        label = f'command-{len(report["commands"]):03}'
        row = {'argv': args_, 'cwd': str(REFERENCE), 'timeout_seconds': 60}
        before = raw or b''
        (output / (label + '.stdin.raw')).write_bytes(before)
        stdout = stderr = b''
        try:
            result = subprocess.run(args_, cwd=REFERENCE, input=raw, capture_output=True, timeout=60)
            stdout, stderr = result.stdout, result.stderr
            row.update(returncode=result.returncode, timed_out=False)
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b'', error.stderr or b''
            row.update(returncode=None, timed_out=True)
            raise
        finally:
            for stream, body in [('stdout', stdout), ('stderr', stderr)]:
                path = output / (label + '.' + stream + '.raw')
                path.write_bytes(body)
                row[stream] = {'path': path.name, **identity(path)}
            report['commands'].append(row)
            (output / (label + '.json')).write_text(json.dumps(row, sort_keys=True, indent=2) + '\n')
        result.check_returncode()
        return stdout

    try:
        execute(['bash', REFERENCE / 'scripts/project-preflight.sh', '--dev'])
        need(not sys.flags.optimize and not os.environ.get('PYTHONOPTIMIZE'),'Ordinary Python semantics required')
        args.compiler=Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True)
        need(identity(args.compiler)['sha256']==COMPILER_SHA and os.environ['HIA_NATIVE_COMPILER_SHA256']==COMPILER_SHA,
             'Actual fixed E3 compiler and explicit pin required')
        capture(args.compiler)
        inputs=bind_sources();frozen=frozen_inputs()
        for path,raw in inputs.items():
            need(path.read_bytes()==raw,'Repository source changed while capturing');capture(path)
        capture(REFERENCE/'hia/platform/generation_sqlite_owner_v2/link_readback.py')
        capture(REFERENCE/'hia/platform/task_kernel/readback_provider.py')
        pq=PqBuild(args.pq_build).run()
        with LinkedRequest(args.backend,output=args.request_build) as owner:
            request=dict(owner.receipt)
        capture(args.pq_build/'build.json');capture(args.request_build/'build.json')
        report['dependency_builds']={'pq':identity(args.pq_build/'build.json'),
                                     'request':identity(args.request_build/'build.json')}
        need(pq['status'] == 'PASS' and pq['source_before'] == pq['source_after'],
             'Actual unchanged PQ build is incomplete')
        for name, expected in pq['source_before'].items():
            need(identity(REFERENCE / name) == expected, 'Actual original PQ source changed: ' + name)
            capture(REFERENCE / name)
        need(request['status'] == 'PASS' and request['backend'] == args.backend
             and request['actual_native_emitted_carrier'] is True
             and request['private_rename_text_equal'] is True,
             'Actual v16 native source emission is incomplete')
        request_source_bindings = {}
        for path,expected in request['sources'].items():
            need(identity(path)['sha256']==expected,'Actual freshly built V16 source changed: '+path)
            capture(path);request_source_bindings[path]={'actual_capture':path,'sha256':expected}
        dependencies = []
        for name, anchor in [('owned.o', 'trnm_pq_seed_copy'),
                             ('auth-private.o', 'trnm_pq_auth_private'),
                             ('verify-private.o', 'trnm_pq_verify_private'),
                             ('profile-private.o', 'trnm_pq_profile_private')]:
            original = args.pq_build / name
            need(identity(original) == pq['artifacts'][name], 'Actual PQ object differs')
            capture(original)
            target = output / ('pq-' + name)
            shutil.copy2(original, target)
            dependencies.append((target, anchor))
        for name, anchor, expected in [
            ('carrier.o', 'trnm_witness_request_v16_new', request['carrier_emitter']['emitted_object_sha256']),
            ('step-private.o', 'trnm_generation_witness_request_v16_step', request['units']['step']['private_sha256'])]:
            original = args.request_build / name
            need(identity(original)['sha256'] == expected, 'Actual v16 object differs')
            capture(original)
            target = output / ('v16-' + name)
            shutil.copy2(original, target)
            dependencies.append((target, anchor))
        execute([sys.executable, '-I', '-S', '-B', PROFILE / 'authoring/generate_admission.py', '--check'])
        execute([sys.executable, '-I', '-S', '-B', ROOT / 'hia/platform/generation_witness_binding_v15/authoring/generate_owner.py', '--check'])
        execute([sys.executable, '-I', '-S', '-B', PROFILE / 'authoring/generate_carrier.py', '--check',
                 '--receipt', output / 'carrier-authoring.json'])
        authoring = json.loads((output / 'carrier-authoring.json').read_bytes())
        tooling.pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols
        options = {} if args.backend == 'direct' else {'compiler': str(args.compiler), 'compiler_sha256': COMPILER_SHA}
        units = [('binding', ROOT / 'hia/platform/generation_witness_binding_v15/owner.hepta',
                  'trnm_generation_witness_binding_v15_private'),
                 ('admission', PROFILE / 'admission.hepta', 'trnm_witness_constructor_v17_admission_private')]
        for label, source, symbol in units:
            raw, private = output / (label + '.o'), output / (label + '-private.o')
            receipt, program = tooling.build_native(source, raw, kind='object', byte_exports=('f0',),
                                                     backend=args.backend, **options)
            need(receipt['ok'] and not receipt['claims']['fallback_used'], 'Actual HIA object emission failed')
            need(receipt['chain_migration']['core_sha256']==frozen['qualified_draft_cores'][args.backend][label],
                 'Repository integration changed a frozen qualified HIA program')
            symbols = inspect_object_symbols(raw.read_bytes(), 'ELF64', 62)
            need('f0' in symbols['defined'] and symbols['undefined'] <= {'abort', 'calloc', 'free', 'memcpy', 'memset', 'memmove'},
                 'Unexpected raw HIA native object dependency')
            execute(['/usr/bin/objcopy', '--redefine-sym', 'f0=' + symbol,
                     *['--localize-symbol=' + name for name in sorted(symbols['defined'] - {'f0'})], raw, private])
            after = inspect_object_symbols(private.read_bytes(), 'ELF64', 62)
            need(after == {**symbols, 'defined': frozenset({symbol})}, 'Private HIA object symbol binding changed')
            report['units'][label] = {'receipt': receipt, 'raw': identity(raw), 'private': identity(private),
                                      'anchor': symbol, 'functions': len(program['functions'])}
            dependencies.append((private, symbol))
        emitter = output / 'carrier-emitter.so'
        emitted, _program = tooling.build_native(PROFILE / 'carrier_emitter.hepta', emitter,
            kind='shared', byte_exports=('f0',), backend=args.backend, **options)
        need(emitted['ok'] and not emitted['claims']['fallback_used']
             and emitted['chain_migration']['core_sha256']==frozen['qualified_draft_cores'][args.backend]['carrier'],
             'Actual carrier emission or frozen qualified Core differs')
        carrier = output / 'carrier.o'
        raw = json.dumps({'image': str(emitter), 'sha256': identity(emitter)['sha256'],
                          'object_bytes': authoring['object_bytes'], 'output': str(carrier)}).encode()
        emission = json.loads(execute([sys.executable, '-I', '-S', '-B', PROFILE / 'emit_host.py'], raw))
        reference_object = output / 'carrier-reference.o'
        execute(['/usr/bin/as', '--64', PROFILE / 'carrier_linux_x64.S', '-o', reference_object])
        need(emission['status'] == 'PASS' and emission['sealed_memfd'] is True
             and carrier.read_bytes() == reference_object.read_bytes()
             and identity(carrier)['sha256'] == authoring['object_sha256'],
             'Actually executed HIA carrier differs from ISA reference')
        dependencies.append((carrier, 'trnm_witness_constructor_v17_new'))
        report['carrier'] = {'authoring': authoring, 'native_build': emitted, 'native_execution': emission,
                             'assembler_reference_linked': False, 'actual_native_carrier_linked': True}
        image = output / 'witness-constructor-v17.so'
        execute(['/usr/bin/cc', '-shared', '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions',
                 '-Wl,--version-script=' + str(PROFILE / 'exports.map'),
                 *[path for path, _anchor in dependencies], '-o', image])
        exports = json.loads((PROFILE / 'exports.json').read_bytes())
        wanted = set(exports['pq_auth']) | set(exports['constructor'])
        actual = {row.split()[-1] for row in execute(['/usr/bin/nm', '-D', '--defined-only', image]).decode().splitlines() if row.strip()}
        need(actual == wanted and len(actual) == 61, 'Public owned native surface differs')
        sys.path.insert(0, str(REFERENCE))
        reader = load_module('repository_v17_linked_readback', PROFILE / 'link_readback.py')
        permitted = wanted | {'trnm_witness_request_v16_' + name for name in ('new', 'request', 'is_unavailable', 'close')}
        permitted |= {anchor for _path, anchor in dependencies}
        readbacks = {path.name: reader.check_object(image.read_bytes(), path.read_bytes(), anchor, permitted)
                     for path, anchor in dependencies}
        need(all(identity(path) == value for path, value in sources.items()), 'Actual composition source interval changed')
        bind_sources()
        report.update(status='NATIVE_COMPOSITION_EMITTED_NOT_EXECUTED', image=str(image), image_identity=identity(image),
                      public_exports=sorted(actual), dependency_objects={path.name: identity(path) for path, _ in dependencies},
                      linked_machine_readback=readbacks, source_interval_unchanged=True, sources=sources,
                      source_capsule=source_capsule,
                      request_producer_source_bindings=request_source_bindings,
                      request_source_relocated=False,
                      qualified_draft_image=frozen['qualified_draft_images'][args.backend],
                      qualified_draft_image_equal=identity(image)==frozen['qualified_draft_images'][args.backend],
                      qualified_hia_programs_preserved=True,
                      native_pq_calls_bound_to_same_image=True, authority_decisions_in_hia=True,
                      constructor_raw_wcn1_input_exposed=False,
                      physical_callback_actions=[1, 2, 4], internal_native_crypto_actions=[3, 5])
    except BaseException as error:
        report['error'] = repr(error)
        (output / 'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        (output / 'build.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
        print(json.dumps({key: report[key] for key in ('status', 'backend', 'image', 'image_identity', 'error') if key in report}, sort_keys=True))

    return image,report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend',choices=('selfhost','direct'),required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();build(args.backend,args.output)

if __name__=='__main__':main()
