"""Actual legacy BPE serialization controls; synthetic weights, no model gain claim."""
import hashlib
import os
import unittest
from unittest.mock import patch

import llm_base_material_5271_v4 as base
import llm_runtime_pilot as runtime
import test_llm_base_material_5271_v4_torch as fixtures


@unittest.skipUnless(os.environ.get('TRNM_TRANSFORMERS5271_TENSOR_TESTS') == '1',
                     'explicit current tensor opt-in absent; legacy BPE semantics NOT_RUN')
class Runtime5271LegacyMergeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.ActualBaseMaterial5271Tests.setUpClass.__func__(cls)

    setUp = fixtures.ActualBaseMaterial5271Tests.setUp
    loaded = fixtures.ActualBaseMaterial5271Tests.loaded
    forward = fixtures.ActualBaseMaterial5271Tests.forward

    def test_legacy_string_merges_preserve_actual_tokens_decoder_and_forward(self):
        reference, reference_tokenizer, _ = self.loaded()
        source = self.material.document('tokenizer.json')
        self.assertTrue(source['model']['merges'])
        source['model']['merges'] = [' '.join(pair) for pair in source['model']['merges']]
        raw = base.canonical(source)
        self.assertNotEqual(raw, self.material.raw('tokenizer.json'))
        (self.root / 'tokenizer.json').write_bytes(raw)
        pins = dict(self.pins)
        pins['tokenizer.json'] = (len(raw), hashlib.sha256(raw).hexdigest())
        manifest = base.decode(base.canonical(self.manifest))
        manifest['files']['tokenizer.json'].update(size=len(raw), sha256=pins['tokenizer.json'][1])
        (self.root / 'material-manifest.json').write_bytes(base.canonical(manifest))
        material = base.capture(self.root, pins, runtime.MODEL, runtime.REVISION,
                                pins['model.safetensors'][1])
        self.assertNotEqual(runtime.identity(manifest), runtime.identity(self.manifest))
        model, tokenizer, _ = self.loaded(material)
        for text in ('alpha beta gamma alpha', '123', 'alpha 123 beta',
                     '<|im_start|>123<|im_end|>'):
            with self.subTest(text=text):
                ids = reference_tokenizer.encode(text, add_special_tokens=False)
                self.assertEqual(tokenizer.encode(text, add_special_tokens=False), ids)
                self.assertEqual(tokenizer.decode(ids), reference_tokenizer.decode(ids))
                self.assertTrue(self.torch.equal(self.forward(model, tokenizer, text),
                                                self.forward(reference, reference_tokenizer, text)))
        self.assertEqual(base.decode(tokenizer.backend_tokenizer.to_str()),
                         base.decode(reference_tokenizer.backend_tokenizer.to_str()))
        self.assertEqual(base.loaded_config(model, tokenizer, manifest), self.config)

    def test_ambiguous_legacy_merge_rows_refuse_before_constructor(self):
        for row in ('a  l', ' a', 'a ', '', ['a'], ['a', 'l', 'p']):
            source = self.material.document('tokenizer.json')
            source['model']['merges'] = [row]
            files = dict(self.material.files)
            files['tokenizer.json'] = base.canonical(source)
            material = base.BaseMaterial(self.material.manifest_raw, tuple(sorted(files.items())))
            with self.subTest(row=row), patch.object(base.original, 'tokenizer_from_material',
                    side_effect=AssertionError('constructor reached')):
                with self.assertRaisesRegex(ValueError, 'RUNTIME5271_TOKENIZER_SOURCE_MERGES'):
                    base.tokenizer_from_material(material)

    def test_constructed_merge_rank_change_remains_refused(self):
        from tokenizers import Tokenizer
        normal = base.original.tokenizer_from_material

        def changed_rank(material):
            tokenizer = normal(material)
            changed = base.decode(tokenizer.backend_tokenizer.to_str())
            merges = changed['model']['merges']
            merges[0], merges[1] = merges[1], merges[0]
            tokenizer._tokenizer = Tokenizer.from_str(base.canonical(changed).decode())
            return tokenizer

        with patch.object(base.original, 'tokenizer_from_material', side_effect=changed_rank):
            with self.assertRaisesRegex(ValueError, 'RUNTIME5271_TOKENIZER_SOURCE_SEMANTICS'):
                base.tokenizer_from_material(self.material)


if __name__ == '__main__':
    unittest.main()
