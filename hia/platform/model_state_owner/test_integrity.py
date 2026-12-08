"""Negative source/provenance admission controls; no semantic model substitute."""
from __future__ import annotations
import copy,json,os,shutil,tempfile,tomllib,unittest
from pathlib import Path
from unittest import mock
from . import build
from .rust_oracle import base,parse_rows,check_test_profile,TEST


class Integrity(unittest.TestCase):
    def test_owned_source_set_is_exact(self):
        names=build.owned_paths();self.assertEqual(set(names),{build.OWNED+name for name in build.REQUIRED})
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);owned=root/build.OWNED;shutil.copytree(build.REPOSITORY/build.OWNED,owned)
            self.assertEqual(set(build.owned_paths(root)),set(names))
            extra=owned/'unexpected.py';extra.write_text('x=1\n')
            with self.assertRaises(ValueError):build.owned_paths(root)
            extra.unlink();(owned/'controller.hepta').unlink()
            with self.assertRaises(ValueError):build.owned_paths(root)
    def test_symlink_and_bytecode_directory_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);owned=root/build.OWNED;shutil.copytree(build.REPOSITORY/build.OWNED,owned)
            path=owned/'README.md';path.unlink();path.symlink_to(build.REPOSITORY/build.OWNED/'README.md')
            with self.assertRaises(ValueError):build.owned_paths(root)
            path.unlink();shutil.copyfile(build.REPOSITORY/build.OWNED/'README.md',path)
            (owned/'__pycache__').mkdir()
            with self.assertRaises(ValueError):build.owned_paths(root)
    def test_actual_complete_compositions(self):
        sources,inputs,raw=build.compose()
        self.assertEqual(set(sources),{'owner','root','controller','loader','binding','old_emitter','emitter'})
        self.assertEqual(set(raw),set(sources));self.assertIn('rust-toolchain.toml',inputs)
        self.assertGreater(len(build.declarations(sources['controller'])),20)
    def test_changed_global_or_local_helpers_refused(self):
        actual=build.regular;name=build.OWNED+'includes.json';original=json.loads(actual(build.REPOSITORY,name).read_text())
        controller='platform/model_state_owner/controller.hepta'
        variants=[]
        row=copy.deepcopy(original);row['includes'][controller][0]['functions'].append('not_an_original_function');variants.append(row)
        row=copy.deepcopy(original);row['includes'][controller][0]['functions'].append(row['includes'][controller][0]['functions'][0]);variants.append(row)
        row=copy.deepcopy(original);row['includes'][controller][0]['functions'].remove('eh_free');variants.append(row)
        row=copy.deepcopy(original);row['includes'][controller][0]['source']='platform/model_state_owner/controller.hepta';variants.append(row)
        with tempfile.TemporaryDirectory() as directory:
            replacement=Path(directory)/'includes.json'
            for row in variants:
                replacement.write_text(json.dumps(row))
                def redirected(repository,relative):return replacement if relative==name else actual(repository,relative)
                with mock.patch.object(build,'regular',side_effect=redirected):
                    with self.assertRaises(ValueError):build.compose()
    def test_real_original_include_graph_and_files(self):
        graph=base.original_include_dependencies(build.REPOSITORY);manifest=base.original_manifest(build.REPOSITORY)
        self.assertTrue(graph['data_includes']);self.assertTrue(set(graph['data_includes'])<=set(manifest))
        for leaf in ('consensus-arithmetic-v1.json','consensus-domain-v2.json'):
            self.assertIn('formal/pon-nakamoto-v1/vectors/'+leaf,manifest)
    def test_unbound_compiler_and_profile_overrides_refused(self):
        for key,value in (('RUSTC','/unbound/compiler'),('RUSTDOC','/unbound/doc'),('RUSTFLAGS','-C opt-level=0'),('CARGO_TARGET_DIR','/unbound/cache'),('CARGO_PROFILE_TEST_DEBUG','0')):
            with mock.patch.dict(os.environ,{key:value}):
                with self.assertRaises(ValueError):base.clean_build_environment()
    def test_original_output_requires_actual_test_record(self):
        valid=('running 1 test\nMSP_ORIGINAL:{"name":"one"}\ntest result: ok. 1 passed; 0 failed; 0 ignored;\n').encode()
        self.assertEqual(parse_rows(valid,'MSP_ORIGINAL:',TEST),[{'name':'one'}])
        for raw in (valid.replace(b'running 1 test',b'running 0 tests'),valid.replace(b'1 passed',b'0 passed'),valid.replace(b'MSP_ORIGINAL:',b'OTHER:'),valid.replace(b'MSP_ORIGINAL:',b'untrusted-prefix MSP_ORIGINAL:')):
            with self.assertRaises(ValueError):parse_rows(raw,'MSP_ORIGINAL:',TEST)
    def test_actual_profile_gate_keeps_debug_and_optimization(self):
        manifest=tomllib.loads((build.REPOSITORY/'trillionnium/Cargo.toml').read_text())
        profile={'opt_level':'1','debuginfo':2,'debug_assertions':True,'overflow_checks':True,'test':True}
        check_test_profile({'profile':profile},manifest)
        for key,value in (('opt_level','0'),('debuginfo',0),('debug_assertions',False),('overflow_checks',False),('test',False)):
            with self.assertRaises(ValueError):check_test_profile({'profile':dict(profile,**{key:value})},manifest)
        changed=copy.deepcopy(manifest);changed['profile']['test']['package']['trnm-mvcc-fee']['overflow-checks']=False
        with self.assertRaises(ValueError):check_test_profile({'profile':profile},changed)
if __name__=='__main__':unittest.main()
