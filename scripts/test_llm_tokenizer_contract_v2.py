"""New opt-in v2 controls. The original 41/42 observation is not relabelled.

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
import llm_tokenizer_contract_v2 as v2
import test_llm_base_material_torch as original_fixture


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


@unittest.skipUnless(os.environ.get('TRNM_TOKENIZER_CONTRACT_V2_TESTS') == '1',
                     'explicit v2 tokenizer control opt-in absent; NOT_RUN')
class TokenizerContractV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import torch
        torch.set_num_threads(1)
        cls.fixture_root = tempfile.TemporaryDirectory()
        root = Path(cls.fixture_root.name)
        cls.original_pins, cls.original_manifest, _ = original_fixture.tiny_material(root)
        cls.original_blobs = {name: (root / name).read_bytes() for name in cls.original_pins}
        cls.observations = {
            'schema': 'trnm-tokenizer-contract-v2-controls-observations-v1',
            'versions': v2._versions(),
            'original_fixture_source_sha256': sha(Path(original_fixture.__file__).read_bytes()),
            'fixture_files': {name: {'bytes': len(raw), 'sha256': sha(raw)}
                              for name, raw in cls.original_blobs.items()},
            'legacy_42_reexecuted': False,
            'legacy_41_pass_1_failure_reclassified': False,
            'model_forward_or_training_executed': False,
            'production_qualified': False,
        }

    @classmethod
    def tearDownClass(cls):
        try:
            output = os.environ.get('TRNM_TOKENIZER_V2_OBSERVATIONS')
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
        self.args = {'profile': v2.PROFILE, 'public_files': self.pins,
            'model': runtime.MODEL, 'revision': runtime.REVISION,
            'weight_sha': self.pins['model.safetensors'][1]}
        self.material = base.capture(self.root, self.pins, runtime.MODEL,
                                     runtime.REVISION, self.args['weight_sha'])

    def load(self):
        return v2.from_material(self.material, **self.args)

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

    def test_two_v2_entries_match_complete_state_and_actual_encodings(self):
        from transformers import AutoTokenizer
        original_dispatch = AutoTokenizer.from_pretrained.__func__
        captured = self.load()
        directory = v2.from_directory(self.root, **self.args)
        reference = self.independent_reference()
        self.assertEqual(captured.state(), directory.state())
        self.assertEqual(captured.contract_raw, directory.contract_raw)
        self.assertEqual(captured.state()['backend'], base.decode(reference.to_str()))
        samples = ['', 'alpha beta gamma alpha', 'alpha\tbeta\ngamma',
                   'unknown-word', '<|im_start|> alpha <|im_end|>']
        rows = []
        for text in samples:
            for special in (False, True):
                expected = reference.encode(text, add_special_tokens=special).ids
                self.assertEqual(captured.encode(text, add_special_tokens=special), expected)
                self.assertEqual(directory.encode(text, add_special_tokens=special), expected)
                self.assertEqual(captured.decode(expected), reference.decode(expected, skip_special_tokens=False))
                rows.append({'text': text, 'add_special_tokens': special, 'ids': expected})
        self.assertEqual(captured.encode('alpha beta gamma alpha'), [3, 4, 5, 3])
        messages = [{'role': 'user', 'content': 'alpha beta'}]
        self.assertEqual(captured.render_chat(messages), 'alpha beta')
        self.assertEqual(directory.render_chat(messages), 'alpha beta')
        self.assertIs(AutoTokenizer.from_pretrained.__func__, original_dispatch)
        self.observations['wordlevel'] = {'state': captured.state(),
            'contract': captured.contract(), 'contract_hash': captured.contract_hash(),
            'encodings': rows, 'chat': captured.render_chat(messages)}

    def test_authored_bpe_normalizer_decoder_and_postprocessor_are_retained(self):
        from tokenizers import Tokenizer, decoders, models, normalizers, pre_tokenizers, processors
        vocab = {'<|endoftext|>': 0, '<|im_start|>': 1, '<|im_end|>': 2,
                 'a': 3, 'l': 4, 'p': 5, 'h': 6, 'b': 7, 'e': 8, 't': 9}
        vocab.update({f'fixture-{i}': i for i in range(10, 32)})
        backend = Tokenizer(models.BPE(vocab, [], unk_token='<|endoftext|>'))
        backend.normalizer = normalizers.Lowercase()
        backend.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
        backend.decoder = decoders.Fuse()
        backend.post_processor = processors.TemplateProcessing(
            single='<|im_start|> $A <|im_end|>',
            pair='<|im_start|> $A <|im_end|> $B:1 <|im_end|>:1',
            special_tokens=[('<|im_start|>', 1), ('<|im_end|>', 2)])
        self.blobs['tokenizer.json'] = backend.to_str().encode()
        self.publish()
        loaded = self.load()
        path_loaded = v2.from_directory(self.root, **self.args)
        reference = self.independent_reference()
        self.assertEqual(loaded.state(), path_loaded.state())
        self.assertEqual(loaded.state()['backend'], base.decode(reference.to_str()))
        self.assertEqual(loaded.encode('ALPHA beta'), [3, 4, 5, 6, 3, 7, 8, 9, 3])
        self.assertEqual(loaded.encode('ALPHA beta', add_special_tokens=True),
                         [1, 3, 4, 5, 6, 3, 7, 8, 9, 3, 2])
        self.assertEqual(loaded.decode(loaded.encode('ALPHA beta')), 'alphabeta')
        self.observations['authored_bpe'] = {'state': loaded.state(),
            'plain_ids': loaded.encode('ALPHA beta'),
            'processed_ids': loaded.encode('ALPHA beta', add_special_tokens=True)}

    def test_class_alias_selects_wrapper_without_rebuilding_backend(self):
        before = self.load()
        self.update_document('tokenizer_config.json', lambda d: d.update(tokenizer_class='GPT2TokenizerFast'))
        after = self.load()
        self.assertEqual(before.state(), after.state())
        self.assertEqual(after.encode('alpha beta gamma alpha'), [3, 4, 5, 3])
        self.assertNotEqual(before.contract_hash(), after.contract_hash())

    def test_closed_capture_is_independent_of_later_path_changes(self):
        saved = self.material
        (self.root / 'tokenizer.json').write_bytes(b'changed after capture')
        (self.root / 'model.safetensors').unlink()
        loaded = v2.from_material(saved, **self.args)
        self.assertEqual(loaded.encode('alpha beta'), [3, 4])
        with self.assertRaises(ValueError):
            v2.from_directory(self.root, **self.args)

    def test_directory_checks_the_complete_material_roster(self):
        (self.root / 'README.md').unlink()
        with self.assertRaises(ValueError):
            v2.from_directory(self.root, **self.args)

    def test_forged_captured_roster_or_bytes_are_rejected(self):
        files = dict(self.material.files)
        variants = [base.BaseMaterial(self.material.manifest_raw, self.material.files[:-1]),
            base.BaseMaterial(self.material.manifest_raw,
                self.material.files + (self.material.files[0],)),
            base.BaseMaterial(self.material.manifest_raw,
                tuple(sorted(dict(files, **{'model.safetensors': b'changed'}).items())))]
        for material in variants:
            with self.subTest(material_sha=sha(repr(material).encode())):
                with self.assertRaisesRegex(ValueError, 'TOKENIZER_V2_MATERIAL'):
                    v2.from_material(material, **self.args)

    def test_profile_and_context_are_explicit(self):
        for changed in ({'profile': 'legacy-implicit'}, {'revision': 'other-revision'},
                        {'model': 'other-model'}, {'weight_sha': '0' * 64}):
            with self.subTest(changed=changed):
                with self.assertRaises(ValueError):
                    v2.from_material(self.material, **dict(self.args, **changed))

    def test_unsupported_options_do_not_select_ambient_paths_or_conversion(self):
        original = self.blobs['tokenizer_config.json']
        for key, value in [('tokenizer_file', 'other-tokenizer.json'),
                           ('auto_map', {}), ('from_slow', False),
                           ('add_bos_token', False), ('unexpected_option', False)]:
            with self.subTest(key=key):
                self.blobs['tokenizer_config.json'] = original
                self.update_document('tokenizer_config.json', lambda d: d.update({key: value}))
                with self.assertRaisesRegex(ValueError, 'TOKENIZER_V2_UNSUPPORTED_OPTION'):
                    self.load()

    def test_unadmitted_wrapper_class_is_rejected(self):
        self.update_document('tokenizer_config.json', lambda d: d.update(tokenizer_class='LlamaTokenizer'))
        with self.assertRaisesRegex(ValueError, 'TOKENIZER_V2_WRAPPER_CLASS'):
            self.load()

    def test_declared_token_id_and_existing_metadata_conflicts_are_rejected(self):
        options = base.decode(self.blobs['tokenizer_config.json'])
        options['added_tokens_decoder']['99'] = options['added_tokens_decoder'].pop('1')
        self.blobs['tokenizer_config.json'] = base.canonical(options)
        self.publish()
        with self.assertRaisesRegex(ValueError, 'TOKENIZER_V2_ADDED_TOKEN_ID'):
            self.load()
        self.blobs = dict(self.original_blobs)
        backend = base.decode(self.blobs['tokenizer.json'])
        token = dict(base.decode(self.blobs['tokenizer_config.json'])['added_tokens_decoder']['1'])
        token.update(id=1, lstrip=True)
        backend['added_tokens'] = [token]
        self.blobs['tokenizer.json'] = base.canonical(backend)
        self.publish()
        with self.assertRaisesRegex(ValueError, 'TOKENIZER_V2_ADDED_TOKEN_CONFLICT'):
            self.load()

    def test_special_map_and_malformed_extra_token_list_are_rejected(self):
        self.update_document('special_tokens_map.json', lambda d: d.update(pad_token='<|im_start|>'))
        with self.assertRaisesRegex(ValueError, 'TOKENIZER_V2_SPECIAL_MAP'):
            self.load()
        self.blobs = dict(self.original_blobs)
        self.update_document('tokenizer_config.json',
                             lambda d: d.update(additional_special_tokens=[{}]))
        with self.assertRaisesRegex(ValueError, 'TOKENIZER_V2_SPECIAL_TOKENS'):
            self.load()

    def test_persistent_backend_padding_and_duplicate_json_are_rejected(self):
        from tokenizers import Tokenizer
        backend = Tokenizer.from_str(self.blobs['tokenizer.json'].decode())
        backend.enable_padding(length=16, pad_id=2, pad_token='<|im_end|>')
        self.blobs['tokenizer.json'] = backend.to_str().encode()
        self.publish()
        with self.assertRaisesRegex(ValueError, 'TOKENIZER_V2_BACKEND_PROFILE'):
            self.load()
        self.blobs = dict(self.original_blobs)
        raw = self.blobs['tokenizer_config.json']
        self.blobs['tokenizer_config.json'] = raw[:-1] + b',"model_max_length":128}'
        self.publish()
        with self.assertRaisesRegex(ValueError, 'RUNTIME_DUPLICATE_JSON'):
            self.load()

    def test_backend_and_wrapper_drift_rejected_before_checked_use(self):
        from tokenizers import AddedToken, decoders, normalizers, pre_tokenizers, processors
        edits = {
            'normalizer': lambda t: setattr(t.backend_tokenizer, 'normalizer', normalizers.Lowercase()),
            'pre_tokenizer': lambda t: setattr(t.backend_tokenizer, 'pre_tokenizer', pre_tokenizers.Whitespace()),
            'decoder': lambda t: setattr(t.backend_tokenizer, 'decoder', decoders.Fuse()),
            'post_processor': lambda t: setattr(t.backend_tokenizer, 'post_processor',
                processors.TemplateProcessing(single='<|im_start|> $A', special_tokens=[('<|im_start|>', 1)])),
            'added_token': lambda t: t.backend_tokenizer.add_tokens([AddedToken('new-local-token')]),
            'template': lambda t: setattr(t, 'chat_template', '{{ "other" }}'),
            'padding_side': lambda t: setattr(t, 'padding_side', 'right'),
            'truncation_side': lambda t: setattr(t, 'truncation_side', 'left'),
            'cleanup': lambda t: setattr(t, 'clean_up_tokenization_spaces', True),
            'extra_tokens': lambda t: setattr(t, 'extra_special_tokens', []),
            'split_special': lambda t: setattr(t, 'split_special_tokens', True),
            'length': lambda t: setattr(t, 'model_max_length', 64),
        }
        for name, edit in edits.items():
            with self.subTest(component=name):
                loaded = self.load()
                edit(loaded._tokenizer)
                with self.assertRaisesRegex(ValueError, 'TOKENIZER_V2_STATE_CHANGED'):
                    loaded.encode('alpha beta')
        self.observations['state_drift_rejection_components'] = list(edits)

    def test_receipt_binds_all_files_state_and_a_fresh_namespace(self):
        loaded = self.load()
        contract = loaded.contract()
        self.assertEqual(contract['schema'], 'trnm-tokenizer-material-and-semantics-contract-v2')
        self.assertEqual(set(contract['files']), set(self.pins))
        self.assertEqual(contract['manifest_sha256'], sha(self.material.manifest_raw))
        self.assertEqual(contract['loaded_state_sha256'], loaded.check())
        self.assertNotEqual(loaded.contract_hash(), sha(loaded.contract_raw))
        self.assertFalse(contract['execution_or_final_use_authority'])
        self.assertFalse(contract['legacy_contract_compatibility_claimed'])
        self.assertEqual(sha(Path(original_fixture.__file__).read_bytes()),
                         '7740f63d1346a21f915a53152f3b873bb3a6f6a3e2375d994c3b9290bef08d5d')


if __name__ == '__main__':
    unittest.main(verbosity=2)
