"""Fresh HIA-emitted Linux physical I/O with complete linked-text readback."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.tools import toolchain
from hia.platform.generation_witness_constructor_v17.link_readback import check_object
COMPILER_SHA = '87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'
EXPORTS = sorted('trnm_witness_linux_io_v26_' + name for name in ('new','local','transport','close','release'))


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    raw = Path(path).read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def sources():
    required_profile = (
        'README.md', 'api.h', 'authoring/generate.py', 'build.py',
        'component-fragment.json', 'emit_host.py', 'exports.map',
        'foundation-fragment.json', 'io_emitter.hepta', 'qualify.py',
        'readback.py', 'reader_negative_controls.py', 'unix_linux_x64.S', 'worker.py',
    )
    required_other = (
        'hia/components.json', 'config/hia-migration-additions-v2.json',
        'hia/platform/generation_witness_physical_result_v23/api.h',
        'hia/platform/generation_witness_constructor_v17/link_readback.py',
        'hia/platform/generation_sqlite_owner_v2/link_readback.py',
        'hia/platform/model_state_owner/authoring/structured_ssa.py',
        'hia/platform/worker_private_consumer_v3_qualification/contract.py',
        'hia/toolchain.lock.json', 'hia/tools/toolchain.py',
        'scripts/project-preflight.sh', 'scripts/ci/project_boundary.py',
        'scripts/ci/hia_exact_ci_inputs.py', 'scripts/ci/hia_exact_ci_compiler.py',
        'scripts/ci/run_generation_witness_linux_io_v26.py',
        '.github/workflows/generation-witness-linux-io-v26.yml',
    )
    paths = {HERE / name for name in required_profile}
    paths.update(ROOT / name for name in required_other)
    for path in HERE.rglob('*'):
        if '__pycache__' in path.parts:
            continue
        need(not path.is_symlink(), 'Linked V26 source directory entry: ' + str(path))
        if path.is_file():
            paths.add(path)
    captured = {}
    for path in sorted(paths):
        info = path.lstat()
        need(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
             and info.st_nlink == 1, 'Canonical single-link V26 source required: ' + str(path))
        captured[path.relative_to(ROOT).as_posix()] = identity(path)
    need(len(captured) >= len(required_profile) + len(required_other), 'Incomplete V26 source roster')
    return captured

def build(backend, output):
    output = Path(output)
    need(backend in ('selfhost','direct') and output.is_absolute()
         and output.resolve() == output and not output.exists()
         and not output.is_relative_to(ROOT), 'Fresh external native output required')
    output.mkdir(parents=True, mode=0o700)
    report = {'schema':'trnm.witness-linux-io-build.v26', 'status':'FAIL',
              'backend':backend, 'commands':[], 'runtime_c_carrier':False,
              'host_physical_callback':False, 'assembler_reference_linked':False,
              'actual_socket_execution_qualified':False, 'owned_authentication_qualified':False,
              'whole_chain_native':False, 'production_activation':False}
    def execute(args, raw=None):
        args = list(map(str,args)); index = len(report['commands'])
        label = 'command-' + str(index).zfill(3)
        (output / (label + '.stdin.raw')).write_bytes(raw or b'')
        row = {'argv':args,'cwd':str(ROOT),'timeout_seconds':60}
        began = time.monotonic()
        stdout = stderr = b''
        try:
            result = subprocess.run(args, input=raw, cwd=ROOT, capture_output=True, timeout=60)
            stdout,stderr = result.stdout,result.stderr
            row.update(returncode=result.returncode,timed_out=False)
        except subprocess.TimeoutExpired as error:
            stdout,stderr = error.stdout or b'',error.stderr or b''
            row.update(returncode=None,timed_out=True)
            raise
        finally:
            row['elapsed_seconds'] = time.monotonic()-began
            for name,data in (('stdout',stdout),('stderr',stderr)):
                path = output/(label+'.'+name+'.raw');path.write_bytes(data)
                row[name] = {'path':path.name,**identity(path)}
            report['commands'].append(row)
        result.check_returncode()
        return stdout
    try:
        execute(['bash',ROOT/'scripts/project-preflight.sh','--dev'])
        need(not sys.flags.optimize and not os.environ.get('PYTHONOPTIMIZE'),
             'Ordinary Python validation semantics required')
        need(os.uname().sysname=='Linux' and os.uname().machine=='x86_64',
             'Linux x86-64 physical syscall ABI required')
        before=sources()
        compiler=Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True)
        need(identity(compiler)['sha256']==COMPILER_SHA
             and os.environ['HIA_NATIVE_COMPILER_SHA256']==COMPILER_SHA,
             'Exact pinned native compiler required')
        toolchain.pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols
        authoring=output/'authoring.json'
        execute([sys.executable,'-I','-S','-B',HERE/'authoring/generate.py',
                 '--check','--receipt',authoring])
        authored=json.loads(authoring.read_bytes())
        emitter=output/'io-emitter.so'
        options={} if backend=='direct' else {'compiler':str(compiler),'compiler_sha256':COMPILER_SHA}
        emitted_build,program=toolchain.build_native(HERE/'io_emitter.hepta',emitter,
            kind='shared',byte_exports=('f0',),backend=backend,**options)
        need(emitted_build['ok'] and not emitted_build['claims']['fallback_used'],
             'Actual native HIA emitter build failed')
        object_path=output/'io-emitted.o'
        emission=json.loads(execute([sys.executable,'-I','-S','-B',HERE/'emit_host.py'],
            json.dumps({'image':str(emitter),'sha256':identity(emitter)['sha256'],
                        'object_bytes':authored['object_bytes'],'output':str(object_path)}).encode()))
        reference=output/'io-assembler-reference.o'
        execute(['/usr/bin/as','--64',HERE/'unix_linux_x64.S','-o',reference])
        need(emission['actual_native_emission'] is True and emission['sealed_memfd'] is True
             and object_path.read_bytes()==reference.read_bytes()
             and identity(object_path)['sha256']==authored['object_sha256'],
             'Actually emitted HIA object differs from the independent ISA reference')
        symbols=inspect_object_symbols(object_path.read_bytes(),'ELF64',62)
        need(symbols['defined']==frozenset(EXPORTS) and not symbols['undefined'],
             'Physical object has an unexpected import or export')
        image=output/'witness-linux-io-v26.so'
        execute(['/usr/bin/ld','-shared','--build-id=none','-z','defs','-z','relro',
                 '-z','now','-z','noexecstack','--no-relax',
                 '--version-script='+str(HERE/'exports.map'),object_path,'-o',image])
        actual=sorted(line.split()[-1] for line in execute(
            ['/usr/bin/nm','-D','--defined-only',image]).decode().splitlines() if line.strip())
        need(actual==EXPORTS,'Actual physical I/O export roster differs')
        dynamic=execute(['/usr/bin/readelf','-d','-W',image]).decode()
        need('(NEEDED)' not in dynamic,'Physical I/O unexpectedly delegates to a runtime library')
        linked=check_object(image.read_bytes(),object_path.read_bytes(),
                            'trnm_witness_linux_io_v26_new',set(EXPORTS))
        need(sources()==before,'Physical source interval changed during the actual build')
        report.update(status='NATIVE_PHYSICAL_IO_EMITTED_NOT_EXECUTED', image=str(image),
            image_identity=identity(image),emitted_object=identity(object_path),
            assembler_reference=identity(reference),authoring=authored,native_emission=emission,
            emitter_build=emitted_build,emitter_functions=len(program['functions']),
            linked_machine_readback=linked,public_exports=actual,undefined_symbols=[],
            runtime_needed_libraries=[],sources=before,source_interval_unchanged=True,
            direct_linux_syscalls=True)
        return image,report
    except BaseException as error:
        report['error']=repr(error)
        (output/'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        (output/'build.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend',choices=('selfhost','direct'),required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    _,report=build(args.backend,args.output)
    print(json.dumps({k:report[k] for k in ('status','backend','image_identity')},sort_keys=True))
