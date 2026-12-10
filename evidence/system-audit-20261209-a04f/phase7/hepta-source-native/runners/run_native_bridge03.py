#!/usr/bin/env python3
"""Bounded offline build and existing integration-contract tests; no activation."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import tarfile
import time
import traceback

ROOT = Path('/home/qian-qi/trnm-6e512-integration-bridge-01')
INPUTS = Path('/home/qian-qi/trnm-6e512-integration-inputs-01')
PREFIX = Path('integrations/hepta-selected-cell-source-v1')
HELPER_SHA = '480853be1ad3655a5cab112d1f7ef5443063b09b13137764c1d17d963b344c0c'
FROZEN_SHA = 'dacbdf145fc0a380af36afc63fd542bd931a7cd6e468bbafabf1f1c3177dd86a'
LOCK_SHA = 'abae3c91c4ec1a498ead142b8afa925ef5a14ed0c6eaf9971e6910ff2bf1d350'


def main():
    helper = INPUTS / 'prepare_base.py'
    if hashlib.sha256(helper.read_bytes()).hexdigest() != HELPER_SHA:
        raise ValueError('reviewed helper identity')
    spec = importlib.util.spec_from_file_location('prepare_base', helper)
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    base.PROCESS_DEADLINE = time.monotonic() + 1100
    evidence = ROOT / 'native-evidence-03'
    evidence.mkdir(exist_ok=False)
    checkout = ROOT / 'checkout'
    integration = checkout / PREFIX
    manifest = json.loads((ROOT / 'source-manifest.json').read_text())
    freeze = ROOT / 'candidate03-freeze-evidence/frozen-input-readback.json'
    state = {
        'schema': 'trnm.integration.native.v1', 'status': 'RUNNING', 'phase': 'frozen_inputs',
        'chain_source': 'da605300b1c8c6810b27805236e3aedb00a3c519',
        'hepta_source': '7b19b2269f57776d464d0f5364dd601a2765ba2b',
        'candidate': '03-public-pack-file-and-strict-clippy', 'planned_tests': 22, 'tests_executed': 0, 'qualification': False,
        'production_activation': False, 'consensus_authority': False,
        'final_use_authority': False, 'network_downloads': False, 'prior_failures_retained': True,
    }
    binaries = {}
    expected = None
    try:
        if base.digest(freeze)['sha256'] != FROZEN_SHA:
            raise ValueError('frozen source receipt identity')
        expected = json.loads(freeze.read_text())
        actual = base.input_inventory(ROOT, manifest)
        base.save(evidence / 'initial-source-readback.json', actual)
        if actual != expected:
            raise ValueError('frozen source changed before native run')
        if base.digest(integration / 'Cargo.lock')['sha256'] != LOCK_SHA:
            raise ValueError('reviewed genuine combined lock changed')
        base.save(evidence / 'lock-identity.json', base.digest(integration / 'Cargo.lock'))
        binaries = json.loads((ROOT / 'prepare-evidence/toolchain-binary-identities.json').read_text())
        for name, row in binaries.items():
            if base.digest(Path(row['path'])) != {k: row[k] for k in ('bytes', 'sha256')}:
                raise ValueError('previously identified tool changed: ' + name)
        cargo_dir = Path(binaries['cargo']['path']).parent
        clippy = cargo_dir / 'cargo-clippy'
        binaries['cargo-clippy'] = dict(path=str(clippy), **base.digest(clippy))
        base.save(evidence / 'toolchain-binary-identities.json', binaries)
        target = ROOT / 'target-native-03'
        target.mkdir(exist_ok=False)
        env = {k: v for k, v in os.environ.items() if not k.startswith('CARGO_')}
        for key in ('RUSTC', 'RUSTDOC', 'RUSTFMT', 'RUSTC_WRAPPER', 'RUSTC_WORKSPACE_WRAPPER',
                    'RUSTFLAGS', 'RUSTDOCFLAGS', 'RUSTC_BOOTSTRAP', 'RUSTUP_TOOLCHAIN'):
            env.pop(key, None)
        env.update(CARGO_HOME=str(ROOT / 'cargo-home'), CARGO_NET_OFFLINE='true',
                   CARGO_BUILD_JOBS='2', CARGO_TARGET_DIR=str(target),
                   RUSTUP_TOOLCHAIN='1.96.0', CARGO_REGISTRIES_CRATES_IO_PROTOCOL='sparse',
                   CARGO_TERM_COLOR='never', RUSTC=binaries['rustc']['path'],
                   RUSTFMT=binaries['rustfmt']['path'], PATH=str(cargo_dir) + ':/usr/bin:/bin')
        base.reject_cargo_configuration(checkout, ROOT / 'cargo-home')
        base.run(evidence, 'project-preflight', ['bash', 'scripts/project-preflight.sh'], checkout, env, 30)
        state['phase'] = 'native_compile'
        base.save(evidence / 'progress.json', state)
        print(json.dumps({'phase': state['phase'], 'tests_executed': 0}), flush=True)
        cargo = [binaries['cargo']['path']]
        build = base.run(evidence, 'cargo-test-compile', cargo + [
            'test', '--locked', '--offline', '--test', 'source_root', '--no-run',
            '--message-format=json'], integration, env, 600)
        artifacts = []
        for line in build.splitlines():
            row = json.loads(line)
            if (row.get('reason') == 'compiler-artifact' and row.get('executable')
                    and row['target']['name'] == 'source_root' and row['profile']['test']):
                artifacts.append(Path(row['executable']))
        if len(artifacts) != 1:
            raise ValueError('expected exactly one real integration test executable')
        executable = artifacts[0].resolve()
        if not executable.is_relative_to(target.resolve()):
            raise ValueError('unexpected executable outside private target')
        identity = dict(path=str(executable), **base.digest(executable))
        base.save(evidence / 'test-executable.json', identity)
        listed = base.run(evidence, 'test-list', [str(executable), '--list'], integration, env, 30)
        actual_names = {line[:-6] for line in listed.splitlines() if line.endswith(': test')}
        if base.digest(INPUTS / 'planned-tests.json')['sha256'] != 'f2c6ea5b1038de66dedd0d58962f961cf1f24a4a92e80652fd232937c50b1ffa':
            raise ValueError('reviewed test plan identity')
        planned = json.loads((INPUTS / 'planned-tests.json').read_text())
        expected_names = {
            ('progress::' if row['path'].endswith('/progress/mod.rs') else '') + row['name']
            for row in planned['tests']
        }
        if len(expected_names) != 22 or actual_names != expected_names:
            raise ValueError('actual test denominator differs from reviewed plan')
        base.save(evidence / 'test-inventory.json', {
            'status': 'PASS', 'expected': sorted(expected_names), 'actual': sorted(actual_names)})
        state['phase'] = 'native_contract_tests'
        base.save(evidence / 'progress.json', state)
        print(json.dumps({'phase': state['phase'], 'planned': len(expected_names)}), flush=True)
        test_error = None
        try:
            base.run(evidence, 'contract-tests', [str(executable), '--test-threads=1'], integration, env, 150)
        except Exception as exc:
            test_error = exc
        output = (evidence / 'contract-tests.stdout').read_text(errors='replace')
        outcomes = [dict(name=name, outcome=outcome) for name, outcome in re.findall(
            r'^test (.*?) \.\.\. (ok|FAILED|ignored)(?:\s|$)', output, flags=re.MULTILINE)]
        base.save(evidence / 'test-outcomes.json', outcomes)
        state['tests_executed'] = sum(row['outcome'] != 'ignored' for row in outcomes)
        state['passed'] = sum(row['outcome'] == 'ok' for row in outcomes)
        state['failed'] = sum(row['outcome'] == 'FAILED' for row in outcomes)
        state['ignored'] = sum(row['outcome'] == 'ignored' for row in outcomes)
        if test_error is not None:
            raise test_error
        if len(outcomes) != 22 or {r['name'] for r in outcomes} != expected_names:
            raise ValueError('complete runtime outcomes missing or duplicated')
        if state['passed'] != 22 or state['failed'] or state['ignored']:
            raise ValueError('existing contract suite did not all pass')
        if base.digest(executable) != {k: identity[k] for k in ('bytes', 'sha256')}:
            raise ValueError('test executable changed during execution')
        state['phase'] = 'strict_clippy'
        base.save(evidence / 'progress.json', state)
        print(json.dumps({'phase': state['phase'], 'tests_passed': state['passed']}), flush=True)
        base.run(evidence, 'strict-clippy', cargo + [
            'clippy', '--locked', '--offline', '--all-targets', '--', '-D', 'warnings'], integration, env, 300)
        state['phase'] = 'format_check'
        base.run(evidence, 'candidate-format-check', [binaries['rustfmt']['path'],
                 '--edition', '2024', '--check', 'src/lib.rs', 'tests/source_root.rs'], integration, env, 60)
        state.update(status='PASS_NATIVE_CONTRACT_ONLY', phase='complete')
    except Exception as exc:
        state.update(status='FAILED', error=repr(exc), failure_phase=state['phase'])
        (evidence / 'exception.txt').write_text(traceback.format_exc())
    finally:
        try:
            terminal = base.input_inventory(ROOT, manifest)
            base.save(evidence / 'terminal-source-readback.json', terminal)
            state['frozen_sources_unchanged'] = expected is not None and terminal == expected
        except Exception as exc:
            state['frozen_sources_unchanged'] = False
            state['source_readback_error'] = repr(exc)
        if not state['frozen_sources_unchanged']:
            state['status'] = 'FAILED_SOURCE_IDENTITY'
        try:
            state['locked_file_unchanged'] = base.digest(integration / 'Cargo.lock')['sha256'] == LOCK_SHA
        except Exception as exc:
            state['locked_file_unchanged'] = False
            state['lock_readback_error'] = repr(exc)
        if not state['locked_file_unchanged']:
            state['status'] = 'FAILED_LOCK_IDENTITY'
        tool_readback = {}
        for name, row in binaries.items():
            try:
                tool_readback[name] = {'unchanged': base.digest(Path(row['path'])) == {
                    k: row[k] for k in ('bytes', 'sha256')}}
            except Exception as exc:
                tool_readback[name] = {'unchanged': False, 'error': repr(exc)}
        base.save(evidence / 'terminal-toolchain-readback.json', tool_readback)
        if not binaries or not all(row['unchanged'] for row in tool_readback.values()):
            state['status'] = 'FAILED_TOOLCHAIN_IDENTITY'
        base.save(evidence / 'result.json', state)
        archive = ROOT / 'native-result-03.tar.gz'
        with tarfile.open(archive, 'w:gz') as out:
            out.add(evidence, arcname=evidence.name)
        print(json.dumps({'result': state, 'archive': str(archive),
                          'archive_identity': base.digest(archive)}), flush=True)
    return 0 if state['status'] == 'PASS_NATIVE_CONTRACT_ONLY' else 2


if __name__ == '__main__':
    sys.exit(main())
