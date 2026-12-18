"""Emit one genuine V45 object for the existing borrowed-connection boundary.

The archive provides only the checkpoint coordinator. Checkpoint preserves original replay, context/root hashing, then read-COMMIT ordering. Fold selection belongs
to the separately admitted V37 caller profile; this object neither aliases a
fold export nor embeds another SQLite library. Emission is not execution.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
COMPONENT = 'hia/platform/generation_streaming_checkpoint_v45/checkpoint.hepta'
PUBLIC = 'trnm_g45_checkpoint_step'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def ordinary(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.resolve(strict=True) != path:
        raise ValueError('Noncanonical regular native input: ' + str(path))
    return path.read_bytes()


def emit(root, output, backend, compiler=None, compiler_sha256=None):
    root = Path(root).resolve(strict=True)
    output = Path(output).resolve(strict=True)
    if not output.is_dir() or any(output.iterdir()):
        raise ValueError('A fresh empty V45 native output is required')
    sys.path.insert(0, str(root))
    from hia.tools import toolchain
    from hia.platform.generation_streaming_prepare_v32 import build_static as static
    if Path(toolchain.__file__).resolve(strict=True) != root / 'hia/tools/toolchain.py':
        raise ValueError('V45 compiler authority belongs to another source root')
    if Path(static.__file__).resolve(strict=True) != root / 'hia/platform/generation_streaming_prepare_v32/build_static.py':
        raise ValueError('V45 symbol/archive helper belongs to another source root')
    public_symbols, run = static.public_symbols, static.run
    toolchain.pinned_toolchain()
    source = root / COMPONENT
    if ordinary(source) != ordinary(HERE / 'checkpoint.hepta'):
        raise ValueError('The compiled V45 program differs from this producer source')
    authority = json.loads(ordinary(HERE / 'native-abi.json'))
    if authority['entry'] != 'f0' or authority['public'] != PUBLIC or authority['functions'] != 66:
        raise ValueError('V45 fixed compiler entry contract differs')
    if sha(ordinary(source)) != authority['source_sha256']:
        raise ValueError('V45 source differs from the admitted ABI contract')
    schema_source = root / "trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs"
    schema_input = ordinary(schema_source)
    from hia.platform.generation_streaming_checkpoint_v45.authoring import generate
    for name, derived in generate.derive().items():
        if ordinary(HERE / name) != derived.encode():
            raise ValueError('V45 HIA differs from its structured derivation: ' + name)
    fragment = json.loads(ordinary(HERE / 'component-fragment.json'))
    registered = json.loads(ordinary(root / 'hia/components.json'))['includes']
    if any(registered.get(name) != rows for name, rows in fragment.items()):
        raise ValueError('V45 registered component composition differs')
    frozen = json.loads(ordinary(HERE / 'frozen-inputs.json'))
    captured = {HERE / name: ordinary(HERE / name) for name in
                ('authoring/generate.py', 'authoring/checkpoint.dsl.py')}
    captured[schema_source] = schema_input
    for relative, expected in frozen['source_sha256'].items():
        path = root / relative
        raw = ordinary(path)
        if sha(raw) != expected:
            raise ValueError('A retained dependency changed: ' + relative)
        captured[path] = raw
    composed, inputs = toolchain.compose_source(source)
    if sha(composed) != authority['composed_sha256']:
        raise ValueError('V45 complete composition differs from its admitted program')
    captured.update(dict(inputs))
    helper = root / 'hia/platform/generation_streaming_prepare_v32/build_static.py'
    captured[helper] = ordinary(helper)
    private = {name: ordinary(HERE / name) for name in
               ('build_static.py', 'checkpoint.hepta', 'native-abi.json',
                'frozen-inputs.json', 'component-fragment.json')}
    kwargs = {}
    if backend == 'selfhost':
        if compiler is None or compiler_sha256 is None:
            raise ValueError('Selfhost needs an explicit actual compiler and SHA256')
        kwargs = {'compiler': str(Path(compiler).resolve(strict=True)),
                  'compiler_sha256': compiler_sha256}
    elif backend != 'direct' or compiler is not None or compiler_sha256 is not None:
        raise ValueError('Select a supported backend without an implicit compiler fallback')
    raw_path, object_path = output / 'checkpoint-raw.o', output / 'checkpoint.o'
    receipt, emitted = toolchain.build_native(source, raw_path, kind='object',
        byte_exports=('f0',), backend=backend, **kwargs)
    migration = receipt.get('chain_migration', {})
    if (migration.get('core_sha256') != authority['core_sha256']
            or migration.get('composed_source_sha256') != authority['composed_sha256']
            or len(emitted['functions']) != authority['functions']):
        raise ValueError('Actual V45 emitted program differs from the exact Core authority')
    exports = public_symbols(raw_path)
    if 'f0' not in exports or len(exports) != len(set(exports)):
        raise ValueError('Actual V45 object omitted or duplicated its byte entry')
    normalization = ['objcopy', '--redefine-sym=f0=' + PUBLIC]
    normalization += ['--localize-symbol=' + name for name in exports if name != 'f0']
    normalization += [str(raw_path), str(object_path)]
    run(normalization)
    if public_symbols(object_path) != [PUBLIC]:
        raise ValueError('Normalized checkpoint object has another public entry')
    archive = output / 'libtrnm_generation_checkpoint_v45.a'
    archive_argv = ['ar', 'rcsD', str(archive), str(object_path)]
    run(archive_argv)
    for path, raw in captured.items():
        if ordinary(path) != raw:
            raise ValueError('A native input changed during emission: ' + str(path))
    for name, raw in private.items():
        if ordinary(HERE / name) != raw:
            raise ValueError('The checkpoint producer changed during emission: ' + name)
    result = {
        'schema': 'trnm.hia.generation-streaming-checkpoint-static.v45',
        'status': 'NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED',
        'backend': backend, 'public': PUBLIC, 'compiler_receipt': receipt,
        'raw_sha256': sha(ordinary(raw_path)), 'object_sha256': sha(ordinary(object_path)),
        'archive_sha256': sha(ordinary(archive)),
        'normalization_argv': normalization, 'archive_argv': archive_argv,
        'source_sha256': {path.relative_to(root).as_posix(): sha(raw)
                          for path, raw in captured.items()},
        'producer_sha256': {name: sha(raw) for name, raw in private.items()},
        'fold_selection': 'separately admitted caller FOLD_STEP; no fold entry in this archive',
        'sqlite_objects_in_archive': 0, 'native_consumer_integrated': False,
        'original_rust_compared': False, 'public_node_qualified': False,
        'producer_closure_qualified': False, 'production_activation': False,
    }
    (output / 'v45-native-build.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--backend', choices=('direct', 'selfhost'), required=True)
    parser.add_argument('--compiler', type=Path)
    parser.add_argument('--compiler-sha256')
    args = parser.parse_args()
    result = emit(args.repository_root, args.output, args.backend, args.compiler, args.compiler_sha256)
    print(json.dumps({key: result[key] for key in
                      ('schema', 'status', 'backend', 'public', 'object_sha256', 'archive_sha256',
                       'native_consumer_integrated', 'producer_closure_qualified')}, sort_keys=True))


if __name__ == '__main__':
    main()
