"""Exact authored component, native helper, qualification and original boundaries."""
from __future__ import annotations
from pathlib import Path
from hia.platform.execution_state import rust_oracle as base

ROOT = Path(__file__).resolve().parents[3]
OWNED = 'hia/platform/model_evaluation_freeze/'
REQUIRED = frozenset({'README.md', 'freeze.hepta', 'cases.py', 'rust_reference.rs',
    'source.py', 'original.py', 'qualify.py', 'test_integrity.py',
    'authoring/controller.py', 'authoring/generate.py'})
DEPENDENCIES = ('hia/src/crypto/sha256_stream.hepta',
    'hia/platform/model_state_owner/authoring/structured_ssa.py',
    'hia/platform/execution_state/build.py', 'hia/platform/execution_state/physical.py',
    'hia/platform/execution_state/rust_oracle.py', 'hia/tests/native_support.py',
    'hia/tests/test_model_evaluation_freeze.py',
    'hia/tools/toolchain.py', 'hia/toolchain.lock.json', 'hia/components.json',
    'hia/qualification/compiler-binding.json', 'rust-toolchain.toml')


def owned_paths(root=ROOT):
    directory = base.canonical_path(root, OWNED.rstrip('/'), directory=True)
    names = []
    for path in sorted(directory.rglob('*')):
        base.need(not path.is_symlink(), 'Symbolic freeze source')
        if path.is_dir():
            base.need(path.name != '__pycache__', 'Bytecode directory is not source')
            continue
        name = path.relative_to(directory).as_posix()
        base.canonical_path(root, OWNED + name); names.append(name)
    base.need(set(names) == REQUIRED, 'Freeze owned source set differs: ' + repr(set(names)^REQUIRED))
    return [OWNED + name for name in names]


def capture():
    from .authoring.generate import generate
    generated, authoring = generate()
    base.need((ROOT/OWNED/'freeze.hepta').read_bytes() == generated,
              'Authored native source or selected original SHA helpers differ')
    inputs = {name: base.file_identity(base.canonical_path(ROOT, name))
              for name in (*owned_paths(), *DEPENDENCIES)}
    return dict(sorted(inputs.items())), authoring


def fence(expected):
    actual, _ = capture()
    base.need(actual == expected, 'Exact freeze source closure changed')


def pinned_compiler():
    import os
    pin = base.load_json((ROOT/'hia/qualification/compiler-binding.json').read_bytes())
    digest = os.environ.get('HIA_NATIVE_COMPILER_SHA256')
    base.need(digest == pin['compiler_sha256'], 'Native compiler differs from source-bound qualification')
    path = Path(os.environ['HIA_NATIVE_COMPILER']).absolute()
    base.need(path.resolve(strict=True) == path and not path.is_symlink(), 'Symbolic native compiler')
    base.need(base.file_identity(path)['sha256'] == digest, 'Pinned native compiler bytes differ')
    return path, base.file_identity(path)
