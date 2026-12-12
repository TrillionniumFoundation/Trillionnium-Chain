"""Negative exact-source, helper-sharing and original-boundary admission controls."""
from __future__ import annotations
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from . import build
from .authoring.generate import SHARED, generate, merge_kernel, rename_entry
from .rust_oracle import candidate_fragment, FRAGMENT_START, FRAGMENT_END, STORE
from hia.platform.execution_state.build import declarations
from hia.platform.model_state_owner.build import compose as original_compose


class Integrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original,_,_=original_compose()

    def test_owned_inventory_and_no_symbolic_or_bytecode_sources(self):
        names=build.owned_paths()
        self.assertEqual(set(names),{build.OWNED+n for n in build.REQUIRED})
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);owned=root/build.OWNED
            shutil.copytree(build.REPOSITORY/build.OWNED,owned)
            self.assertEqual(build.owned_paths(root),names)
            extra=owned/'extra.py';extra.write_text('x=1\n')
            with self.assertRaises(ValueError):build.owned_paths(root)
            extra.unlink();(owned/'__pycache__').mkdir()
            with self.assertRaises(ValueError):build.owned_paths(root)
            (owned/'__pycache__').rmdir();readme=owned/'README.md';readme.unlink()
            readme.symlink_to(build.REPOSITORY/build.OWNED/'README.md')
            with self.assertRaises(ValueError):build.owned_paths(root)

    def test_exact_eighteen_helpers_and_two_entry_aliases(self):
        merged,receipt=merge_kernel(self.original['loader'],self.original['binding'])
        self.assertEqual(set(receipt['shared_original_functions']),SHARED)
        self.assertEqual(len(SHARED),18)
        self.assertEqual(set(receipt['renamed_entries']),{'mc_load','mc_bind'})
        self.assertEqual(receipt['private_output_span_selector'],{'loader':7790,'binding':7886})
        functions=declarations(merged)
        for image,alias in (('loader','mc_load'),('binding','mc_bind')):
            original=declarations(self.original[image])
            self.assertEqual(functions[alias],rename_entry(original['f0'],alias))
            for name,body in original.items():
                if name!='f0':self.assertEqual(functions[name],body)

    def test_shared_byte_difference_missing_or_extra_helper_refused(self):
        loader=self.original['loader'];binding=self.original['binding']
        helper=declarations(binding)['rac_read_le']
        changed=helper.replace(b'"value":0',b'"value":1',1)
        self.assertNotEqual(changed,helper)
        with self.assertRaises(ValueError):merge_kernel(loader,binding.replace(helper,changed,1))
        with self.assertRaises(ValueError):merge_kernel(loader.replace(declarations(loader)['rac_read_le'],b'',1),binding)
        extra=b'fn extra_same(x:u64) -> (u64) effects() entry(b)\nblock b(x:u64)\n  ret(x)\nend\n'
        with self.assertRaises(ValueError):merge_kernel(loader+extra,binding+extra)

    def test_entry_alias_refuses_external_recursion(self):
        body=declarations(self.original['loader'])['f0']
        with self.assertRaises(ValueError):rename_entry(body.replace(b'fn f0(',b'fn other(',1),'mc_load')
        with self.assertRaises(ValueError):rename_entry(body.replace(b'"function":"imd_preflight"',b'"function":"f0"',1),'mc_load')

    def test_committed_generated_sources_and_controller_bodies(self):
        generated,receipt=generate(self.original,(build.REPOSITORY/'hia/platform/execution_state/linux_emitter.hepta').read_bytes())
        for name,raw in generated.items():self.assertEqual((build.REPOSITORY/build.OWNED/(name+'.hepta')).read_bytes(),raw)
        old=declarations(self.original['controller']);new=declarations(generated['controller'])
        for name,body in old.items():
            self.assertEqual(new['mc_model' if name=='f0' else name],rename_entry(body,'mc_model') if name=='f0' else body)
        self.assertEqual(receipt['unchanged_elf_cap_bytes'],1048576)
        self.assertEqual(receipt['unchanged_compiler_function_cap'],128)

    def test_changed_generated_dispatch_refused_by_capture(self):
        actual=build.regular;name=build.OWNED+'kernel.hepta'
        original=actual(build.REPOSITORY,name).read_bytes()
        mutated=original.replace(b'"value":7790',b'"value":7791',1)
        self.assertNotEqual(mutated,original)
        with tempfile.TemporaryDirectory() as directory:
            replacement=Path(directory)/'kernel.hepta';replacement.write_bytes(mutated)
            def redirected(repository,relative):return replacement if relative==name else actual(repository,relative)
            with mock.patch.object(build,'regular',side_effect=redirected):
                with self.assertRaises(ValueError):build.compose()

    def test_original_handler_slice_is_contiguous_and_stops_before_evidence(self):
        raw=(build.REPOSITORY/STORE).read_bytes();fragment=candidate_fragment(raw)
        start=raw.index(FRAGMENT_START)+len(FRAGMENT_START);end=raw.index(FRAGMENT_END,start)
        self.assertEqual(fragment,raw[start:end])
        self.assertIn(b'collect::<Result<Vec<_>>>()?',fragment)
        self.assertNotIn(b'model_evidence_v3::admit',fragment)
        self.assertNotIn(b's.put(',fragment)
        for changed in (raw+FRAGMENT_START,raw.replace(b's.scan("contribution:")',b's.scan("contributionX:")')):
            with self.assertRaises(ValueError):candidate_fragment(changed)


if __name__=='__main__':unittest.main()
