"""Apply the retained strict namespace controls to the ordinary runtime owner."""
import builtins
import io
from pathlib import Path
import sys
import unittest
from unittest import mock

import test_llm_cell_sealed_worker_v1 as retained


class OrdinaryRuntimeVirtualNamespaceControls(unittest.TestCase):
    def setUp(self):
        self.original = retained.SealedHandoffControls()
        self.original.setUp()
        self.addCleanup(self.original.doCleanups)

    def apply_retained_control(self, name):
        def ordinary_origin(state, module_name, module):
            return state.helper.runtime_module_origin(
                state.snapshot, state.guard, module_name, module)
        with mock.patch.object(retained.worker, 'runtime_module_origin', ordinary_origin):
            getattr(self.original, name)()

    def test_original_exact_pinned_class_and_singleton_controls(self):
        self.apply_retained_control('test_runtime_virtual_namespace_requires_exact_pinned_singleton')

    def test_original_source_loader_and_globals_controls(self):
        self.apply_retained_control('test_runtime_virtual_namespace_refuses_source_or_loader_drift')

    def test_original_other_relative_origin_controls(self):
        self.apply_retained_control('test_runtime_module_origin_refuses_other_relative_paths')

    def test_verify_loaded_resolves_only_the_two_attested_namespace_owners(self):
        state, modules = self.original._virtual_runtime_fixture()
        helper = state.helper
        files = dict(state.snapshot['files'])
        # os.fdopen imports io normally; retain and pin that real stdlib owner.
        io_path = str(Path(io.__file__).resolve(strict=True))
        files[io_path] = helper.file_digest(io_path)[0]
        snapshot = dict(files=files)
        guard = helper.PinnedImports(files)
        original_open = builtins.open
        def controlled_open(path, *args, **kwargs):
            if str(path) == '/proc/self/maps':
                return io.StringIO('')
            return original_open(path, *args, **kwargs)
        with mock.patch.dict(sys.modules, dict(modules, io=io), clear=True), \
                mock.patch.object(sys, 'meta_path', [guard, *sys.meta_path]), \
                mock.patch.object(builtins, 'open', side_effect=controlled_open):
            helper.verify_loaded(snapshot, {}, guard)


if __name__ == '__main__':
    unittest.main()
