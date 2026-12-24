"""Explicit fixed Torch 2.13.0 CPU generated-import profile.

No change to the original 2.9.1 source IDs, permit roster or authentication.
The exact existing pinned loader and generated-byte admission are reused.
"""
import hashlib
import importlib.abc
import importlib.machinery
from pathlib import Path
import sys
import types

import llm_python_runtime_contract as original

file_digest = original.file_digest
load_snapshot = original.load_snapshot
configure = original.configure
verify_files = original.verify_files
verify_loaded = original.verify_loaded

GENERATED_SOURCES = (
    ("torch/distributed/nn/jit/instantiator.py",
     "2211043df4702134d2da8422a6656bff0d52a3db0080e4ac3e08b47dff97ac28"),
    ("torch/distributed/nn/jit/templates/remote_module_template.py",
     "0ff1856bbd031b5298d46c06c0502abc20bd804f42c1949ed4127e8c773660cc"),
    ("torch/distributed/nn/api/remote_module.py",
     "1e05e17c0037da52da072c353cb7f2fa31792cf384e479ce0c39ef803e951458"),
)


class _InMemoryGeneratedAdmission:
    """Admit one exact in-memory generated module from the pinned v2.13 caller."""
    name = original.TORCH_GENERATED_NAME
    producer_name = original.TORCH_INSTANTIATOR
    caller_name = "torch.distributed.nn.api.remote_module"

    def __init__(self, raw, instantiator_path, caller_path):
        self.raw = raw
        self.instantiator_path = instantiator_path
        self.caller_path = caller_path
        self.producer = self.loader_class = self.module = self.loader = self.wrapper = None
        self.methods = {}

    def producer_executed(self, producer):
        original.require(self.producer is None and type(producer) is types.ModuleType
                         and sys.modules.get(self.producer_name) is producer
                         and vars(producer).get('__file__') == self.instantiator_path
                         and self.name not in sys.modules, "TORCH213_GENERATED_PRODUCER")
        owner = vars(producer).get('_StringLoader')
        original.require(type(owner) is type(importlib.abc.SourceLoader)
                         and owner.__bases__ == (importlib.abc.SourceLoader,)
                         and owner.__module__ == self.producer_name
                         and owner.__name__ == '_StringLoader', "TORCH213_GENERATED_LOADER")
        for name in ('__init__', 'get_source', 'get_filename', 'get_data', 'exec_module'):
            fn = vars(owner).get(name)
            original.require(type(fn) is types.FunctionType
                             and fn.__code__.co_filename == self.instantiator_path
                             and fn.__globals__ is vars(producer), "TORCH213_GENERATED_LOADER_METHOD")
            self.methods[name] = fn
        self.producer, self.loader_class = producer, owner

        def checked_exec(loader, module):
            # The vendor implementation bypasses sys.meta_path; enforce this
            # exact producer/caller boundary before compiling any string source.
            frame = sys._getframe(1)
            instantiate = frame.f_back
            caller = instantiate.f_back if instantiate else None
            owner_vars = vars(self.producer)
            generator = owner_vars.get('_do_instantiate_remote_module_template')
            selector = owner_vars.get('instantiate_non_scriptable_remote_module_template')
            caller_module = sys.modules.get(self.caller_name)
            original.require(type(generator) is types.FunctionType
                             and type(selector) is types.FunctionType
                             and frame.f_code is generator.__code__ and frame.f_globals is owner_vars
                             and instantiate is not None and instantiate.f_code is selector.__code__
                             and instantiate.f_globals is owner_vars and caller is not None
                             and type(caller_module) is types.ModuleType
                             and caller.f_globals is vars(caller_module)
                             and caller.f_code.co_filename == self.caller_path
                             and caller.f_code.co_name == '<module>',
                             "TORCH213_GENERATED_CALLER")
            self._verify_module(loader, module)
            original.require(self.module is None, "TORCH213_GENERATED_ALREADY_ADMITTED")
            # Original v2.13 loader compiles this exact verified source with
            # this exact marker and dont_inherit=True, then executes it once.
            exec(compile(self.raw, f"<{self.name}>.py", "exec", dont_inherit=True), vars(module))
            self.module, self.loader = module, loader

        self.wrapper = checked_exec
        owner.exec_module = checked_exec

    def _verify_module(self, loader, module):
        original.require(self.producer is not None
                         and sys.modules.get(self.producer_name) is self.producer
                         and vars(self.producer).get('_StringLoader') is self.loader_class
                         and vars(self.producer).get('__file__') == self.instantiator_path
                         and file_digest(self.instantiator_path)[0] == GENERATED_SOURCES[0][1]
                         and file_digest(self.caller_path)[0] == GENERATED_SOURCES[2][1]
                         and type(loader) is self.loader_class
                         and self.loader_class.exec_module is self.wrapper,
                         "TORCH213_GENERATED_PRODUCER")
        original.require(all(vars(self.loader_class).get(name) is method
                             for name, method in self.methods.items() if name != 'exec_module'),
                         "TORCH213_GENERATED_LOADER_METHOD")
        original.require(type(module) is types.ModuleType and sys.modules.get(self.name) is module,
                         "TORCH213_GENERATED_MODULE")
        fields = vars(module)
        spec = fields.get('__spec__')
        original.require(fields.get('__name__') == self.name and fields.get('__loader__') is loader
                         and fields.get('__file__') is None and type(spec) is importlib.machinery.ModuleSpec
                         and spec.name == self.name and spec.loader is loader
                         and spec.origin == 'torch-git' and not spec.has_location,
                         "TORCH213_GENERATED_MODULE")
        original.require(set(vars(loader)) == {'data'} and type(vars(loader)['data']) is str
                         and vars(loader)['data'].encode('utf-8') == self.raw,
                         "TORCH213_GENERATED_DATA_DRIFT")

    def admit(self, fullname, origin):
        # This profile does not admit any filesystem-generated module.
        raise ValueError("TORCH213_GENERATED_FILESYSTEM_FORBIDDEN")

    def verify_loaded(self):
        if self.producer is None:
            original.require(self.name not in sys.modules, "TORCH213_GENERATED_PREEXISTING")
            return None
        original.require(self.module is not None and self.loader is not None,
                         "TORCH213_GENERATED_NOT_OBSERVED")
        self._verify_module(self.loader, self.module)
        caller = sys.modules.get(self.caller_name)
        original.require(type(caller) is types.ModuleType
                         and vars(caller).get('__file__') == self.caller_path
                         and vars(caller).get('_NON_SCRIPTABLE_REMOTE_MODULE_MODULE') is self.module,
                         "TORCH213_GENERATED_CALLER")
        # This object has no filesystem origin. Existing verify_loaded still
        # validates every real file/mapping; here the unique in-memory object
        # has just been revalidated independently against its pinned producer.
        return None


def generated_source_profile(value):
    # This candidate always requires this exact Torch wheel profile; unlike the
    # general original loader, missing Torch sources are not an optional path.
    prefix = value.get("prefix")
    original.require(type(prefix) is str, "TORCH213_GENERATED_PROFILE_PIN")
    site = Path(prefix) / "lib" / ("python%d.%d" % sys.version_info[:2]) / "site-packages"
    paths = [(str(site / relative), expected) for relative, expected in GENERATED_SOURCES]
    original.require(all(value["files"].get(path) == expected for path, expected in paths),
                     "TORCH213_GENERATED_PROFILE_PIN")
    sources = []
    for path, expected in paths:
        raw, _ = original._stable_regular_bytes(path, original.MAX_GENERATED_SOURCE)
        original.require(hashlib.sha256(raw).hexdigest() == expected,
                         "TORCH213_GENERATED_SOURCE_DRIFT")
        sources.append(raw)
    raw = original._derive_torch_generated_source(*sources)
    original.require(len(raw) == 2355 and hashlib.sha256(raw).hexdigest() ==
                     "8205b16956fb264841ecd8644784a0d157f87df79b17c16825dc1163433ce5d8",
                     "TORCH213_GENERATED_PROFILE_OUTPUT")
    return _InMemoryGeneratedAdmission(raw, paths[0][0], paths[2][0])


def install_import_guard(value, sources):
    original.require(type(sources) is dict and 0 < len(sources) <= 64, "SOURCE_BOUND")
    allowed = dict(value["files"])
    for path, expected in sources.items():
        original.require(type(path) is str and Path(path).is_absolute() and original.valid_digest(expected),
                         "SOURCE_PIN")
        original.require(file_digest(path)[0] == expected, "SOURCE_BYTE_DRIFT")
        resolved = str(Path(path).resolve(strict=True))
        original.require(resolved not in allowed, "SOURCE_RUNTIME_ALIAS")
        allowed[resolved] = expected
    index = sys.meta_path.index(importlib.machinery.PathFinder)
    guard = original.PinnedImports(allowed, generated_source_profile(value))
    sys.meta_path[index] = guard
    return guard
