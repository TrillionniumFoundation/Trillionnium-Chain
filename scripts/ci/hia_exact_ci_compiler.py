"""Recover the exact pinned compiler by ordinary self compilation only.

This is not the full upstream cold qualification. No source mutation, negative
fixture, dynamic ELF mutation or vulnerability experiment is invoked here.
"""
from pathlib import Path
from hashlib import sha256
import json
import subprocess
import sys
import traceback

import argparse

if sys.flags.optimize:
    raise RuntimeError('Ordinary compiler recovery requires unoptimized Python')
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--hepta', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
ROOT = args.hepta.resolve(strict=True)
OUT = args.output.resolve()
if OUT.exists() or OUT.is_relative_to(ROOT):
    raise RuntimeError('Use a fresh compiler output outside the source')
if subprocess.check_output(['git', '--no-replace-objects', '-C', str(ROOT), 'rev-parse', 'HEAD']).strip() != b'f33d8da316de8fdf27b504371f1a5310997ff548':
    raise RuntimeError('The actual upstream compiler checkout revision differs')
if subprocess.check_output(['git', '-C', str(ROOT), 'status', '--porcelain=v1', '--untracked-files=no']):
    raise RuntimeError('The actual upstream compiler source has tracked changes')
PIN = '87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'
sys.path.insert(0, str(ROOT))
from tools.qualify_hia_selfhost import build_seed, compile_stage
from tools.qualify_hia_selfhost_cli import inspect_executable

def digest(raw):
    return sha256(raw).hexdigest()

def main():
    OUT.mkdir(parents=True, exist_ok=False)
    source = (ROOT/'examples/hia_bootstrap/selfhost.hepta').read_bytes()
    before = {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in ROOT.rglob('*.py') if '.git' not in p.parts}
    before['docs/HIA_SELFHOST_CORE_SUPPORT.json'] = digest((ROOT/'docs/HIA_SELFHOST_CORE_SUPPORT.json').read_bytes())
    before['examples/hia_bootstrap/selfhost.hepta'] = digest(source)
    result = {'schema': 'trnm.exact-compiler-recovery.v1', 'status': 'FAIL',
              'toolchain_commit': 'f33d8da316de8fdf27b504371f1a5310997ff548',
              'full_cold_qualification': False, 'required_compiler_sha256': PIN,
              'source_sha256': digest(source), 'stages': [],
              'source_mutations': False, 'negative_fixtures': False,
              'production_activation': False}
    try:
        previous, receipt = build_seed(OUT, source)
        result['seed'] = receipt
        print('B0_BUILT', flush=True)
        for label in ('B1', 'B2', 'B3'):
            previous, receipt = compile_stage(OUT, label, previous, source,
                image_format='seed-shared' if label == 'B1' else 'flat-x86-64',
                workspace_fill=0x5a if label == 'B3' else 0)
            result['stages'].append(receipt)
            print(label, receipt['produced_bytes'], receipt['produced_sha256'], flush=True)
        assert len({s['produced_sha256'] for s in result['stages']}) == 1
        executable_source = source.replace(b'v8 selfhost\n', b'v8 selfhost_exec\n', 1)
        assert executable_source != source
        executable, receipt = compile_stage(OUT, 'E1', previous, executable_source,
                                           output_extension='.elf')
        result['executable_build'] = receipt
        raw = executable.read_bytes()
        result['executable_inspection'] = inspect_executable(raw)
        result['compiler_bytes'] = len(raw)
        result['compiler_sha256'] = digest(raw)
        assert len(raw) == 673903 and digest(raw) == PIN, result['compiler_sha256']
        executable.chmod(0o500)
        print('E1_PIN_MATCH', len(raw), digest(raw), flush=True)
        for label in ('E2', 'E3'):
            process = subprocess.run([str(executable)], input=executable_source,
                                     capture_output=True, env={'PATH': ''},
                                     cwd=OUT, timeout=30, check=False)
            (OUT/(label+'.stderr.raw')).write_bytes(process.stderr)
            (OUT/(label+'.stdout.raw')).write_bytes(process.stdout)
            assert process.returncode == 0 and not process.stderr
            assert process.stdout == raw
            executable = OUT/(label+'.elf')
            executable.write_bytes(process.stdout)
            executable.chmod(0o500)
            print(label+'_PIN_MATCH', digest(process.stdout), flush=True)
        result.update(status='EXACT_COMPILER_RECOVERED', executable=str(executable),
                      flat_fixed_point=True, executable_fixed_point=True)
    except BaseException as exc:
        result['failure'] = repr(exc)
        (OUT/'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        changed = [p for p, h in before.items() if digest((ROOT/p).read_bytes()) != h]
        result['source_unchanged'] = not changed
        result['changed_inputs'] = changed
        (OUT/'result.json').write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    assert result['source_unchanged']

if __name__ == '__main__':
    main()
