"""Complete original public freeze versus both actual stock native emitters."""
from __future__ import annotations
import argparse
import base64
import json
from pathlib import Path
import struct
import subprocess
import sys
import time
import traceback
from .source import ROOT, OWNED, base, capture, fence, pinned_compiler
from .cases import cases, canonical, framing_controls, frame
from .original import evaluate

OUTPUT = b'Q' * 4135
WORK = b'S' * 12319


def native_batch(library, identity, requests, output):
    """Only physical-call serialization; retain the complete worker byte streams."""
    output.mkdir(mode=0o700)
    payload = {'library': str(library), 'sha256': identity['sha256'], 'cpu_seconds': 60,
        'cases': [{'function': 'f0', 'returns': ['u32'], 'byte_abi': True,
            'arguments': [{'type': kind, 'bytes': base64.b64encode(value).decode()}
                for kind, value in zip(('readbuf', 'mutbuf', 'mutbuf'), args, strict=True)]}
            for args in requests]}
    raw = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()
    (output/'stdin.raw').write_bytes(raw)
    started = time.monotonic_ns(); completed = None; failure = None
    stdout = stderr = b''
    try:
        completed = subprocess.run([sys.executable, '-I', '-S', '-B',
            str(ROOT/'hia/tests/native_support.py'), '--worker'], input=raw,
            capture_output=True, timeout=60, check=False)
        stdout, stderr = completed.stdout, completed.stderr
        base.need(completed.returncode == 0 and not stderr, 'Native worker did not return cleanly')
    except BaseException as error:
        failure = {'error': repr(error), 'traceback': traceback.format_exc()}
        if isinstance(error, subprocess.TimeoutExpired):
            stdout, stderr = error.stdout or b'', error.stderr or b''
    finally:
        (output/'stdout.raw').write_bytes(stdout); (output/'stderr.raw').write_bytes(stderr)
        receipt = {'schema': 'trnm.model-evaluation-freeze-native-process.v1',
            'status': 'PASS' if failure is None else 'FAIL', 'failure': failure,
            'elapsed_ns': time.monotonic_ns()-started, 'wall_limit_seconds': 60,
            'exit_code': None if completed is None else completed.returncode,
            'artifact': identity, 'calls': len(requests),
            'streams': {name: base.file_identity(output/name) for name in ('stdin.raw','stdout.raw','stderr.raw')}}
        base.write_json(output/'receipt.json', receipt)
    base.need(failure is None, 'Native process failed; raw evidence retained')
    observed = base.load_json(stdout)
    base.need(observed['artifact_sha256'] == identity['sha256']
        and observed['host_compiler_modules_loaded'] == []
        and len(observed['cases']) == len(requests), 'Unbound/incomplete native process result')
    result = []
    for args, record in zip(requests, observed['cases'], strict=True):
        base.need(record['function'] == 'f0' and record['abi_status'] == 0, 'Native ABI did not return')
        values = [base64.b64decode(a['bytes'], validate=True) for a in record['arguments']]
        base.need(len(values) == 3 and [len(v) for v in values] == [len(v) for v in args]
            and values[0] == args[0], 'Native read-only input or span extent changed')
        result.append((record['value'], values))
    base.need(base.file_identity(library) == identity, 'Native machine artifact changed')
    return result


def qualify(output, target_dir=None):
    output = output.absolute()
    base.need(output.resolve() == output and ROOT not in output.parents, 'Real external output required')
    output.mkdir(mode=0o700)
    started = time.monotonic_ns(); inputs = None; original = None; compiler = None
    rows = cases(); encoded = canonical(rows); builds = {}; comparisons = []
    primary = None; errors = []
    try:
        inputs, authored = capture(); compiler, compiler_identity = pinned_compiler()
        base.need(len(rows) == 210 and len({r['name'] for r in rows}) == 210, 'Freeze corpus roster differs')
        (output/'corpus.jsonl').write_bytes(encoded)
        base.write_json(output/'source-before.json', {'inputs': inputs, 'authoring': authored})
        observed, original = evaluate(output/'original', encoded, inputs, target_dir)
        base.need([r['name'] for r in observed] == [r['name'] for r in rows], 'Original case roster differs')
        for sent, got in zip(rows, observed, strict=True):
            base.need(got['status'] == sent['expected_status'], 'Corpus status differs from actual original: '+sent['name'])
            base.need((not got['status']) or got['result_json_hex'] == '', 'Original refusal published a Value')
        from hia.tools.toolchain import build_native
        controls = framing_controls()
        for backend in ('direct', 'selfhost'):
            directory = output/backend; directory.mkdir(mode=0o700)
            library = directory/'freeze.so'
            options = {'compiler': str(compiler), 'compiler_sha256': compiler_identity['sha256']} if backend == 'selfhost' else {}
            build, _ = build_native(ROOT/OWNED/'freeze.hepta', library, byte_exports=('f0',), backend=backend, **options)
            identity = base.file_identity(library); builds[backend] = {'build': build, 'artifact': identity}
            base.write_json(directory/'build.json', builds[backend])
            for start in range(0, len(rows), 20):
                selected = rows[start:start+20]
                requests = [[bytes.fromhex(row['frame_hex']), OUTPUT, WORK] for row in selected]
                native = native_batch(library, identity, requests, directory/('batch-%03d'%start))
                for row, expected, (status, args) in zip(selected, observed[start:start+20], native, strict=True):
                    base.need(status == expected['status'], 'Native/original status differs: '+row['name'])
                    base.need(args[2][12288:] == WORK[12288:], 'Scratch canary changed')
                    value = b''
                    if status:
                        base.need(args[1] == OUTPUT and args[2] == WORK, 'Refusal modified output or scratch')
                    else:
                        size = struct.unpack_from('<Q', args[1])[0]
                        base.need(size <= 4096, 'Published Value escaped output extent')
                        value = args[1][8:8+size]
                        base.need(value.hex() == expected['result_json_hex'], 'Complete native/original Value differs: '+row['name'])
                        base.need(args[1][8+size:] == OUTPUT[8+size:], 'Unused output capacity changed')
                    comparisons.append({'backend': backend, 'name': row['name'], 'status': 'PASS',
                        'return_code': status, 'value': base.identity(value)})
            requests = [[raw, OUTPUT, WORK] for _, raw in controls]
            requests += [[frame(), OUTPUT[:4103], WORK], [frame(), OUTPUT, WORK[:12287]],
                         [frame(), b'', b''], [b'', b'', b'']]
            expected_codes = [100]*len(controls) + [102, 102, 102, 100]
            native = native_batch(library, identity, requests, directory/'local-controls')
            for index, (before, expected, (status, after)) in enumerate(zip(requests, expected_codes, native, strict=True)):
                base.need(status == expected and after == before, 'Local refusal/capacity control failed: '+str(index))
            comparisons.append({'backend': backend, 'name': 'framing-and-capacity-controls',
                'status': 'PASS', 'cases': len(requests)})
            base.need(base.file_identity(library) == identity, 'Native library changed after execution')
            print(json.dumps({'backend': backend, 'actual_original_comparisons': len(rows),
                              'local_controls': len(requests), 'status': 'PASS'}), flush=True)
    except BaseException as error:
        primary = {'error': repr(error), 'traceback': traceback.format_exc()}
    finally:
        if inputs is not None:
            try: fence(inputs)
            except BaseException as error: errors.append({'source': 'exact-source-closure', 'error': repr(error)})
        if compiler is not None:
            try: base.need(base.file_identity(compiler) == compiler_identity, 'Actual pinned compiler changed')
            except BaseException as error: errors.append({'source': 'native-compiler', 'error': repr(error)})
        status = 'PASS' if primary is None and not errors and len(comparisons) == 422 else 'FAIL'
        report = {'schema': 'trnm.model-evaluation-freeze-qualification.v1', 'status': status,
            'primary_error': primary, 'source_after': {'status': 'PASS' if inputs is not None and not errors else 'FAIL', 'errors': errors},
            'source_inputs': inputs, 'elapsed_ns': time.monotonic_ns()-started,
            'original': original, 'native_builds': builds, 'comparisons': comparisons,
            'original_cases': len(rows), 'native_comparisons': sum('return_code' in r for r in comparisons),
            'corpus': base.identity(encoded),
            'scope': {'actual_complete_original_crate': True, 'actual_public_freeze': True,
                'complete_value_bytes_and_two_hashes': True, 'fixed_original_round_blocks': 128,
                'model_profile': 'linear-model-evolution-dev-v5', 'evaluation_profile': 'native-public-evaluation-quorum-dev-v2',
                'typed_ascii_caller_values': True, 'installed_config_authority': False,
                'state_or_view_owner_integrated': False, 'node_tag24_admission': False,
                'runtime_host_proxy': False}}
        base.write_json(output/'report.json', report)
        print(json.dumps({key: report[key] for key in ('status','original_cases','native_comparisons','source_after','primary_error')}, sort_keys=True), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True); parser.add_argument('--target-dir', type=Path)
    args = parser.parse_args()
    return int(qualify(args.output, args.target_dir)['status'] != 'PASS')


if __name__ == '__main__': raise SystemExit(main())
