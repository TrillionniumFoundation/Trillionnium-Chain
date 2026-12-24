"""Explicit actual installed-wheel generated-origin positive and mutation controls.

Invoke with -I -S -B and an unused private pycache prefix; not auto-discovery.
This executes a pinned public installed Torch import only (no training/model).
"""
from pathlib import Path
import sys
import types

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import llm_python_runtime_contract as original
import llm_python_runtime_torch213_profile as candidate


def expect(label, action):
    try:
        action()
    except ValueError as error:
        if label not in str(error):
            raise
        print(label, 'rejected')
    else:
        raise AssertionError(label + ' not rejected')


def main():
    snapshot, sha = sys.argv[1:]
    value = original.load_snapshot(snapshot, sha)
    original.configure(value)
    original.verify_files(value)
    sources = {str(path): original.file_digest(path)[0] for path in (
        Path(__file__).resolve(), Path(original.__file__).resolve(), Path(candidate.__file__).resolve())}
    guard = candidate.install_import_guard(value, sources)
    import torch
    from torch.distributed.nn.api import remote_module
    assert torch.__version__ == '2.13.0+cpu'
    generated = guard.generated
    assert generated.module is remote_module._NON_SCRIPTABLE_REMOTE_MODULE_MODULE
    original.verify_loaded(value, sources, guard)
    print('exact installed in-memory generated module verified')
    expect('TORCH213_GENERATED_CALLER', lambda: generated.loader.exec_module(generated.module))
    expect('TORCH213_GENERATED_FILESYSTEM_FORBIDDEN', lambda: generated.admit(generated.name, '/not-read'))
    data = generated.loader.data
    try:
        generated.loader.data = data + '\n# drift'
        expect('TORCH213_GENERATED_DATA_DRIFT', generated.verify_loaded)
    finally:
        generated.loader.data = data
    try:
        sys.modules[generated.name] = types.ModuleType(generated.name)
        expect('TORCH213_GENERATED_MODULE', generated.verify_loaded)
    finally:
        sys.modules[generated.name] = generated.module
    try:
        remote_module._NON_SCRIPTABLE_REMOTE_MODULE_MODULE = object()
        expect('TORCH213_GENERATED_CALLER', generated.verify_loaded)
    finally:
        remote_module._NON_SCRIPTABLE_REMOTE_MODULE_MODULE = generated.module
    wrapper = generated.loader_class.exec_module
    try:
        generated.loader_class.exec_module = lambda *args: None
        expect('TORCH213_GENERATED_PRODUCER', generated.verify_loaded)
    finally:
        generated.loader_class.exec_module = wrapper
    original.verify_loaded(value, sources, guard)
    original.verify_files(value)
    print('restored exact module and full immutable runtime')


if __name__ == '__main__':
    main()
