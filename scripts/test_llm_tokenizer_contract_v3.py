"""New opt-in v3 controls. The original 41/42 observation is not relabelled; original v2 tests stay unchanged.

Uses the unchanged original tiny_material constructor for the complete seven
member material. It does not run the original test suite, train, or infer a model.
"""

import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

import llm_base_material as base
import llm_runtime_pilot as runtime
import llm_tokenizer_contract_v3 as v3
import test_llm_base_material_torch as original_fixture


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


@unittest.skipUnless(os.environ.get('TRNM_TOKENIZER_CONTRACT_V3_TESTS') == '1',
                     'explicit v3 tokenizer control opt-in absent; NOT_RUN')
class TokenizerContractV3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import torch
        torch.set_num_threads(1)
        cls.fixture_root = tempfile.TemporaryDirectory()
        root = Path(cls.fixture_root.name)
        cls.original_pins, cls.original_manifest, _ = original_fixture.tiny_material(root)
        cls.original_blobs = {name: (root / name).read_bytes() for name in cls.original_pins}
        from tokenizers import AddedToken, Tokenizer
        options = base.decode(cls.original_blobs['tokenizer_config.json'])
        backend = Tokenizer.from_str(cls.original_blobs['tokenizer.json'].decode())
        backend.add_tokens([AddedToken(**v) for _, v in sorted(
            options['added_tokens_decoder'].items(), key=lambda kv: int(kv[0]))])
        cls.original_blobs['tokenizer.json'] = backend.to_str().encode()
        cls.observations = {
            'schema': 'trnm-tokenizer-contract-v3-controls-observations-v1',
            'versions': v3._versions(),
            'original_fixture_source_sha256': sha(Path(original_fixture.__file__).read_bytes()),
            'fixture_files': {name: {'bytes': len(raw), 'sha256': sha(raw)}
                              for name, raw in cls.original_blobs.items()},
            'legacy_42_reexecuted': False,
            'legacy_41_pass_1_failure_reclassified': False,
            'model_forward_or_training_executed': False,
            'production_qualified': False,
            'prior_v2_fourteen_reexecuted': False,
            'full_smollm_loaded': False,
        }

    @classmethod
    def tearDownClass(cls):
        try:
            output = os.environ.get('TRNM_TOKENIZER_V3_OBSERVATIONS')
            if output:
                with Path(output).open('xb') as stream:
                    stream.write(base.canonical(cls.observations) + b'\n')
        finally:
            cls.fixture_root.cleanup()

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.blobs = dict(self.original_blobs)
        self.publish()

    def publish(self):
        self.pins = {name: (len(raw), sha(raw)) for name, raw in self.blobs.items()}
        self.manifest = {'model': runtime.MODEL, 'revision': runtime.REVISION,
            'files': {name: {'size': size, 'sha256': digest, 'revision': runtime.REVISION}
                      for name, (size, digest) in self.pins.items()}}
        for name, raw in self.blobs.items():
            (self.root / name).write_bytes(raw)
        (self.root / 'material-manifest.json').write_bytes(base.canonical(self.manifest))
        self.args = {'profile': v3.PROFILE, 'public_files': self.pins,
            'model': runtime.MODEL, 'revision': runtime.REVISION,
            'weight_sha': self.pins['model.safetensors'][1]}
        self.material = base.capture(self.root, self.pins, runtime.MODEL,
                                     runtime.REVISION, self.args['weight_sha'])

    def load(self):
        return v3.from_material(self.material, **self.args)

    def update_document(self, name, change):
        document = base.decode(self.blobs[name])
        change(document)
        self.blobs[name] = base.canonical(document)
        self.publish()

    def independent_reference(self):
        """Tokenizers-only construction, with expected outcomes checked below."""
        from tokenizers import AddedToken, Tokenizer, processors
        options = base.decode(self.blobs['tokenizer_config.json'])
        reference = Tokenizer.from_str(self.blobs['tokenizer.json'].decode())
        reference.add_tokens([AddedToken(**token) for _, token in
            sorted(options['added_tokens_decoder'].items(), key=lambda item: int(item[0]))])
        if reference.post_processor is None:
            reference.post_processor = processors.TemplateProcessing(
                single='$A', pair='$A $B:1', special_tokens=[])
        return reference

    def map_objects(self, fields):
        options = base.decode(self.blobs['tokenizer_config.json'])
        declared = {v['content']: v for v in options['added_tokens_decoder'].values()}
        special = base.decode(self.blobs['special_tokens_map.json'])
        for key in ('bos_token', 'eos_token', 'pad_token', 'unk_token'):
            special[key] = {f: declared[options[key]][f] for f in fields}
        self.blobs['special_tokens_map.json'] = base.canonical(special)
        self.publish()

    def test_partial_map_preserves_full_state_and_actual_encodings(self):
        reference = self.load()
        self.map_objects(('content', 'single_word', 'lstrip', 'rstrip', 'normalized'))
        captured = self.load()
        directory = v3.from_directory(self.root, **self.args)
        self.assertEqual(captured.state(), reference.state())
        self.assertEqual(captured.state(), directory.state())
        self.assertEqual(captured.contract_raw, directory.contract_raw)
        self.assertNotEqual(captured.contract_hash(), reference.contract_hash())
        rows = []
        for text in ('', 'alpha beta gamma alpha', 'alpha\tbeta\ngamma',
                     'unknown-word', '<|im_start|> alpha <|im_end|>'):
            for add in (False, True):
                ids = reference.encode(text, add_special_tokens=add)
                self.assertEqual(captured.encode(text, add_special_tokens=add), ids)
                self.assertEqual(directory.encode(text, add_special_tokens=add), ids)
                self.assertEqual(captured.decode(ids), reference.decode(ids))
                rows.append(dict(text=text, add_special_tokens=add, ids=ids))
        self.assertEqual(captured.encode('alpha beta gamma alpha'), [3, 4, 5, 3])
        self.assertEqual(captured.render_chat([dict(role='user', content='alpha beta')]), 'alpha beta')
        self.observations['partial_map'] = dict(state=captured.state(),
            contract=captured.contract(), contract_hash=captured.contract_hash(), encodings=rows)

    def test_content_only_and_complete_map_have_same_semantics(self):
        self.map_objects(('content',))
        partial = self.load()
        self.map_objects(('content', 'single_word', 'lstrip', 'rstrip', 'normalized', 'special'))
        complete = self.load()
        self.assertEqual(partial.state(), complete.state())
        self.assertNotEqual(partial.contract_hash(), complete.contract_hash())
        self.assertTrue(all(t['special'] for t in complete.state()['backend']['added_tokens']))

    def test_map_fields_types_and_conflicts_are_rejected(self):
        cases = [{}, {'lstrip': False}, {'content': 1},
            {'content': '<|im_start|>', 'unknown': False},
            {'content': '<|im_start|>', 'id': 1},
            {'content': '<|im_start|>', 'special': 1},
            {'content': '<|im_start|>', 'lstrip': 0},
            {'content': '<|im_start|>', 'normalized': 'false'},
            {'content': '<|im_start|>', 'special': False},
            {'content': '<|im_start|>', 'lstrip': True}, {'content': '<|im_end|>'}]
        for value in cases:
            with self.subTest(value=value):
                self.blobs = dict(self.original_blobs)
                special = base.decode(self.blobs['special_tokens_map.json'])
                special['bos_token'] = value
                self.blobs['special_tokens_map.json'] = base.canonical(special)
                self.publish()
                with self.assertRaisesRegex(ValueError, 'TOKENIZER_V3_SPECIAL_MAP'):
                    self.load()
        self.observations['map_refusal_variants'] = cases

    def test_partial_map_requires_unique_complete_backend_metadata_and_id(self):
        self.map_objects(('content',))
        before = dict(self.blobs)
        for kind in ('missing', 'duplicate', 'id', 'attribute', 'bool_type'):
            with self.subTest(kind=kind):
                self.blobs = dict(before)
                backend = base.decode(self.blobs['tokenizer.json'])
                selected = next(t for t in backend['added_tokens'] if t['id'] == 1)
                if kind == 'missing':
                    backend['added_tokens'].remove(selected)
                elif kind == 'duplicate':
                    backend['added_tokens'].append(dict(selected))
                elif kind == 'id':
                    selected['id'] = 99
                elif kind == 'attribute':
                    selected['lstrip'] = True
                else:
                    selected['special'] = 1
                self.blobs['tokenizer.json'] = base.canonical(backend)
                self.publish()
                with self.assertRaisesRegex(ValueError, 'TOKENIZER_V3_SPECIAL_MAP_BACKEND'):
                    self.load()

    def test_v2_remains_strict_and_v3_domain_is_distinct(self):
        import llm_tokenizer_contract_v2 as v2
        self.map_objects(('content',))
        with self.assertRaisesRegex(ValueError, 'TOKENIZER_V2_SPECIAL_MAP'):
            v2.from_material(self.material, **dict(self.args, profile=v2.PROFILE))
        with self.assertRaisesRegex(ValueError, 'TOKENIZER_V3_PROFILE'):
            v3.from_material(self.material, **dict(self.args, profile=v2.PROFILE))
        self.assertNotEqual(v2.STATE_DOMAIN, v3.STATE_DOMAIN)
        self.assertNotEqual(v2.CONTRACT_DOMAIN, v3.CONTRACT_DOMAIN)
        loaded = self.load()
        self.assertEqual(loaded.contract()['profile'], v3.PROFILE)
        self.assertFalse(loaded.contract()['execution_or_final_use_authority'])
        self.assertEqual(sha(Path(v2.__file__).read_bytes()),
            '810abcd1f8a94bf41e59f1946a7a2c996c6f94d4d9cf4ebfc4040d150e8b964d')

    def test_shared_capture_and_whole_directory_roster(self):
        self.map_objects(('content',))
        captured = self.material
        (self.root / 'special_tokens_map.json').write_bytes(b'changed after capture')
        (self.root / 'model.safetensors').unlink()
        self.assertEqual(v3.from_material(captured, **self.args).encode('alpha beta'), [3, 4])
        with self.assertRaises(ValueError):
            v3.from_directory(self.root, **self.args)

    def test_actual_backend_drift_is_rejected_before_use(self):
        from tokenizers import normalizers
        self.map_objects(('content',))
        loaded = self.load()
        loaded._tokenizer.backend_tokenizer.normalizer = normalizers.Lowercase()
        with self.assertRaisesRegex(ValueError, 'TOKENIZER_V3_STATE_CHANGED'):
            loaded.encode('alpha')

    def test_declared_metadata_context_and_ambient_options_still_reject(self):
        self.map_objects(('content',))
        before = dict(self.blobs)
        for kind in ('declared_missing_attribute', 'wrong_revision', 'ambient_path'):
            with self.subTest(kind=kind):
                self.blobs = dict(before)
                options = base.decode(self.blobs['tokenizer_config.json'])
                if kind == 'declared_missing_attribute':
                    del options['added_tokens_decoder']['1']['special']
                elif kind == 'ambient_path':
                    options['tokenizer_file'] = 'another-tokenizer.json'
                self.blobs['tokenizer_config.json'] = base.canonical(options)
                self.publish()
                args = dict(self.args, revision='different') if kind == 'wrong_revision' else self.args
                with self.assertRaises(ValueError):
                    v3.from_material(self.material, **args)


if __name__ == '__main__':
    unittest.main(verbosity=2)
