"""Observe actual journal native calls while preserving frozen source files.

Only the three named journal consumers receive this adapter. Original compiler,
linker and native-call paths remain unchanged. Original qualifier and factory
functions remain on disk; factory references restore on every exit.
"""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import importlib
import json
from pathlib import Path
import sys
import types
from weakref import WeakKeyDictionary

from hia.tools import qualify as original
from hia.tools import worker_journal_native_observation as evidence

ROOT = Path(__file__).resolve().parents[2]
SELF = "hia/tools/worker_journal_observer_current_v1.py"
SCHEMA = "trnm.hia.worker-journal-current-observer.v1"
LOADED = Path(__file__).read_bytes()
EVIDENCE_LOADED = Path(evidence.__file__).read_bytes()
SOURCE_NAMES = (SELF, evidence.HELPER)
MODULE_FACTORIES = {
    "hia.tests.test_worker_journal_string_decode_runs": "hia.tests.test_worker_journal_string_decode_runs",
    "hia.tests.test_worker_journal_string_runs": "hia.tests.test_worker_journal_string_runs",
    "hia.tests.test_worker_journal_utf8_runs": "hia.tests.test_worker_journal_string_decode_runs",
}
FROZEN = {'hia/tools/qualify.py': {'bytes': 64040, 'sha256': '765dcac4b8a9d19de9e81efc6e1f757cb615606194795dac155fa47c4645d920'}, 'hia/tests/native_support.py': {'bytes': 11826, 'sha256': 'dd811b4b314d5e7420fba1e1e33a789345c4de92e28ba3c38f8e92418be3345b'}, 'hia/tests/test_worker_journal_string_decode_runs.py': {'bytes': 20548, 'sha256': '54596104db2357083a62077f12b03da923df2edffbbfb6fcf91de00b60ccbbee'}, 'hia/tests/test_worker_journal_string_runs.py': {'bytes': 17760, 'sha256': 'aec567ea27c30bb190cba2ee3a66bfdcd6e5c770f05777840384e9f3bab3753b'}, 'hia/tests/test_worker_journal_utf8_runs.py': {'bytes': 9540, 'sha256': '355f063c962509e6e41a140b4ac9933f8fad16ec64aca28eda6f8955b71f359f'}}
EMITTERS = original.EMITTERS
digest = original.digest
native_build_record = original.native_build_record
direct_native_build_record = original.direct_native_build_record


def need(value, message):
    if not value:
        raise ValueError(message)


def compiled_function(raw, path, name, parent=None):
    code = compile(raw, str(path), "exec", dont_inherit=True, optimize=0)
    if parent is not None:
        values = [item for item in code.co_consts if isinstance(item, types.CodeType) and item.co_name == parent]
        need(len(values) == 1, "Unique frozen class body required")
        code = values[0]
    values = [item for item in code.co_consts if isinstance(item, types.CodeType) and item.co_name == name]
    need(len(values) == 1, "Unique frozen function body required")
    return values[0]


def binding(source_inputs, module_name=None):
    """Bind real current files and unchanged original observer/factory code."""
    need(not sys.flags.optimize and type(source_inputs) is dict,
         "Unoptimized complete current source map required")
    need(module_name is None or module_name in MODULE_FACTORIES,
         "Unregistered journal observer module")
    need(Path(__file__).resolve(strict=True) == ROOT / SELF
         and Path(evidence.__file__).resolve(strict=True) == ROOT / evidence.HELPER
         and Path(original.__file__).resolve(strict=True) == ROOT / "hia/tools/qualify.py"
         and sys.modules.get("hia.tools.qualify") is original
         and sys.modules.get("hia.tools.worker_journal_native_observation") is evidence,
         "Foreign journal observer or original qualifier import")
    watched = {}
    sources = {}
    for name in sorted(set(FROZEN) | set(SOURCE_NAMES)):
        raw = evidence.read(ROOT / name, watched)
        need(source_inputs.get(name) == evidence.sha(raw),
             "Current journal reader differs from complete source map: " + name)
        if name in FROZEN:
            need(evidence.pin(raw) == FROZEN[name], "Frozen original journal source changed: " + name)
        if name == SELF:
            need(raw == LOADED, "Executing journal observer changed")
        if name == evidence.HELPER:
            need(raw == EVIDENCE_LOADED, "Executing journal evidence reader changed")
        sources[name] = evidence.pin(raw)
    original_raw = evidence.read(ROOT / "hia/tools/qualify.py", watched)
    for name in ("digest", "native_build_record", "direct_native_build_record", "observe_suite",
                 "linked_build_record", "validate_linked_build"):
        value = getattr(original, name)
        need(type(value) is types.FunctionType
             and value.__code__ == compiled_function(original_raw, ROOT / "hia/tools/qualify.py", name),
             "Frozen original observer function changed: " + name)
    need(digest is original.digest and native_build_record is original.native_build_record
         and direct_native_build_record is original.direct_native_build_record,
         "Original observer aliases changed")
    for name in tuple(watched):
        evidence.read(Path(name), watched)
    return sources, watched


def context_record(source_inputs, module_name):
    sources, _ = binding(source_inputs, module_name)
    need(module_name in MODULE_FACTORIES, "Explicit journal consumer required")
    return {"schema": SCHEMA, "module": module_name,
            "factory": MODULE_FACTORIES[module_name], "source_readers": sources,
            "original_qualifier_file_changed": False, "original_factory_file_changed": False,
            "synthetic_toolchain_receipt_created": False}


@contextmanager
def factory_binding(source_inputs, module_name):
    sources, watched = binding(source_inputs, module_name)
    factory_name = MODULE_FACTORIES[module_name]
    factory = importlib.import_module(factory_name)
    name = factory_name.replace(".", "/") + ".py"
    path = ROOT / name
    raw = evidence.read(path, watched)
    original_runner = getattr(factory, "runner", None)
    need(Path(factory.__file__).resolve(strict=True) == path and factory.ROOT == ROOT
         and sys.modules.get(factory_name) is factory
         and type(original_runner) is types.FunctionType
         and original_runner.__globals__ is factory.__dict__
         and original_runner.__code__ == compiled_function(raw, path, "runner")
         and original_runner.__defaults__ is None and original_runner.__kwdefaults__ is None,
         "Foreign or altered original journal factory")
    from hia.tests.native_support import NativeModule
    def observed_runner(library, document):
        module = original_runner(library, document)
        need(type(module) is NativeModule and not hasattr(module, "receipt")
             and not hasattr(module, "journal_build"), "Original factory produced an unexpected module")
        return evidence.bind_run(module, document, path)
    factory.runner = observed_runner
    failure = None
    try:
        yield
    except BaseException as error:
        failure = error
        raise
    finally:
        current = factory.runner
        factory.runner = original_runner
        try:
            need(current is observed_runner and factory.runner is original_runner,
                 "Journal factory binding changed during execution")
            for input_name in tuple(watched):
                evidence.read(Path(input_name), watched)
            need(binding(source_inputs, module_name)[0] == sources,
                 "Complete original/new journal source interval changed")
        except BaseException as error:
            if failure is None:
                raise
            failure.add_note("Journal factory restoration/source verification: " + repr(error))


def validate_linked_build(build, source_inputs, *, module_name=None):
    if type(build) is dict and build.get("schema") == evidence.SCHEMA:
        binding(source_inputs, module_name)
        if module_name is not None:
            need(build.get("owner") == MODULE_FACTORIES[module_name].replace(".", "/") + ".py",
                 "Journal build belongs to another selected consumer")
        return evidence.validate(build, source_inputs)
    return original.validate_linked_build(build, source_inputs)


def linked_build_record(module, source_inputs):
    if hasattr(module, "journal_build"):
        return evidence.capture(module, source_inputs)
    return original.linked_build_record(module, source_inputs)


def observe_suite(before, action, *, module_name):
    """Observe actual builds and calls, including test-import work."""
    from hia.tests.native_support import NativeModule
    from hia.tools import toolchain
    need(module_name in MODULE_FACTORIES, "Unregistered journal observer module")
    binding(before, module_name)
    builds, calls = [], Counter()
    linked_builds, linked_modules = {}, WeakKeyDictionary()
    original_init, original_many = NativeModule.__init__, NativeModule.call_many
    original_build = toolchain.build_native
    module_build = ContextVar("hia_component_native_module_build", default=False)
    regular_modules = WeakKeyDictionary()

    def record_init(self, *values, **options):
        token = module_build.set(True)
        try:
            original_init(self, *values, **options)
        finally:
            module_build.reset(token)
        try:
            recorded = native_build_record(self, before)
            builds.append(recorded)
            regular_modules[self] = (recorded["artifact_sha256"], recorded["chain_migration"]["backend"])
        except BaseException:
            self.close()
            raise

    def record_build(source, output, **options):
        receipt, document = original_build(source, output, **options)
        if not module_build.get():
            builds.append(direct_native_build_record(source, toolchain.HIA_ROOT, output,
                                                     receipt, before))
        return receipt, document

    def record_many(self, cases, **options):
        receipt = getattr(self, "receipt", None)
        migration = receipt.get("chain_migration") if type(receipt) is dict else None
        if type(migration) is dict and migration.get("backend") in EMITTERS and self in regular_modules:
            backend = migration["backend"]
            if regular_modules[self] != (self.artifact_sha256, backend):
                raise ValueError("Native runner identity changed after its recorded build")
        else:
            if self not in linked_modules:
                linked = linked_build_record(self, before)
                identity = digest(json.dumps(linked, sort_keys=True, separators=(",", ":")).encode())
                linked_builds[identity] = linked
                linked_modules[self] = linked
            linked = linked_modules[self]
            if self.artifact_sha256 != linked["artifact_sha256"]:
                raise ValueError("Linked runner identity changed after its recorded build")
            backend = linked["backend"]
        results = original_many(self, cases, **options)
        for result in results:
            calls[(backend, result.status)] += 1
        return results

    NativeModule.__init__, NativeModule.call_many = record_init, record_many
    toolchain.build_native = record_build
    try:
        toolchain.pinned_toolchain()
        with factory_binding(before, module_name):
            result = action()
    finally:
        NativeModule.__init__, NativeModule.call_many = original_init, original_many
        toolchain.build_native = original_build
    return result, builds, calls, linked_builds
