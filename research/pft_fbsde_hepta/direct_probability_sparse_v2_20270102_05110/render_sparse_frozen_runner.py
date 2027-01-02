"""Validate frozen bytes and AST, then create the once runner without executing it."""
import argparse
import ast
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import zipfile
import zlib


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def render(package, output):
    root_raw = (package / 'ROOT_ONCE_SOURCE_FREEZE.json').read_bytes()
    root_freeze = json.loads(root_raw)
    rows = root_freeze['files']
    required = {'pft_direct_probability_sparse_v2_source_05110.zip', 'sparse_once_observer.py',
                'sparse_once_bytes.py', 'verify_sparse_bytes_pool.py', 'FIRST_EXECUTION_PLAN.json',
                'run_sparse_probability_once.template.py'}
    if len(rows) != 6 or {row['path'] for row in rows} != required:
        raise ValueError('exact six frozen inputs required')
    inputs = {}
    for row in rows:
        raw = (package / row['path']).read_bytes()
        if len(raw) != row['bytes'] or sha(raw) != row['sha256']:
            raise ValueError('frozen input changed: ' + row['path'])
        if row['path'].endswith('.py'):
            ast.parse(raw, filename=row['path'])
        inputs[row['path']] = raw
    plan = json.loads(inputs['FIRST_EXECUTION_PLAN.json'])
    capsule = inputs['pft_direct_probability_sparse_v2_source_05110.zip']
    if sha(capsule) != plan['source_capsule_sha256']:
        raise ValueError('capsule/plan mismatch')
    with zipfile.ZipFile(io.BytesIO(capsule)) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names) or len(names) != plan['limits']['source_member_count']:
            raise ValueError('source capsule coverage')
        source = {name: archive.read(name) for name in names}
    source_freeze = source['SOURCE_FREEZE.json']
    if sha(source_freeze) != plan['original_source_freeze_sha256']:
        raise ValueError('scientific source freeze changed')
    original_rows = json.loads(source_freeze)['files']
    if {row['path'] for row in original_rows} | {'SOURCE_FREEZE.json'} != set(source):
        raise ValueError('scientific source coverage changed')
    for row in original_rows:
        raw = source[row['path']]
        if len(raw) != row['bytes'] or sha(raw) != row['sha256']:
            raise ValueError('scientific source bytes changed')
        if row['path'].endswith('.py'):
            ast.parse(raw, filename=row['path'])
    template = inputs['run_sparse_probability_once.template.py']
    values = {'CAPSULE': capsule, 'OBSERVER': inputs['sparse_once_observer.py'],
              'POOL': inputs['sparse_once_bytes.py'], 'JOIN_READER': inputs['verify_sparse_bytes_pool.py'],
              'PLAN': inputs['FIRST_EXECUTION_PLAN.json'], 'TEMPLATE': template, 'ROOT_FREEZE': root_raw}
    rendered = template.decode('utf-8')
    replacements = {'__ORIGINAL_FREEZE_SHA256__': sha(source_freeze)}
    for key, raw in values.items():
        replacements['__' + key + '_B64__'] = base64.b64encode(zlib.compress(raw, level=9)).decode('ascii')
        replacements['__' + key + '_SHA256__'] = sha(raw)
    for token, replacement in replacements.items():
        if rendered.count(token) != 1:
            raise ValueError('exactly one template placeholder required: ' + token)
        rendered = rendered.replace(token, replacement)
    ast.parse(rendered, filename=output.name)
    raw = rendered.encode('utf-8')
    if len(raw) > 262144:
        raise ValueError('actual hepta-compute source cap 262144 bytes exceeded')
    with output.open('xb') as handle:
        if handle.write(raw) != len(raw):
            raise OSError('short rendered source write')
        handle.flush()
        os.fsync(handle.fileno())
    if output.read_bytes() != raw:
        raise OSError('rendered source complete readback differs')
    receipt = {'schema': 'hepta.sparse-once.rendered-static-source.v1',
               'path': output.name, 'bytes': len(raw), 'sha256': sha(raw),
               'template_sha256': sha(template), 'root_source_freeze_sha256': sha(root_raw),
               'embedded_encoding': 'base64-zlib-single-stream-v1',
               'provider_source_byte_cap': 262144, 'actual_provider_source_cap_verified': True,
               'ast_only': True, 'scientific_imports': 0, 'scientific_calls': 0,
               'observer_executions': 0, 'target_runner_executions': 0,
               'create_only_write_and_full_readback': True}
    receipt_raw = (json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode('ascii')
    with output.with_name(output.name + '.rendering.json').open('xb') as handle:
        if handle.write(receipt_raw) != len(receipt_raw):
            raise OSError('short rendering receipt write')
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    render(args.package, args.output)
