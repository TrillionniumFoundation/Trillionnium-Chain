"""Opt-in ordinary fixed-public-model controls for the separate v3 caller."""
import hashlib
import json
import os
from pathlib import Path
import unittest

import llm_base_material as base
import llm_runtime_pilot as legacy
import llm_smollm_current_cpu_v3 as current


@unittest.skipUnless(os.environ.get('TRNM_ACTUAL_SMOLLM_CURRENT_V3_TESTS') == '1',
                     'fixed public SmolLM current-v3 controls NOT_RUN')
class ActualSmolLMCurrentV3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import torch
        cls.torch = torch
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        cls.directory = Path(os.environ['TRNM_SMOLLM_CURRENT_V3_MATERIALS'])
        cls.model, cls.tokenizer, cls.shapes, cls.inventory, cls.manifest = current.load(cls.directory)
        cls.contract, cls.contract_raw, cls.cid = current.make_contract(
            cls.model, cls.tokenizer, cls.shapes, cls.manifest)

    def record(self, name, **values):
        print(json.dumps(dict(schema='trnm-smollm-current-v3-positive-control', case=name,
            profile_sha256=current.PROFILE_SHA256, source_weight_sha256=legacy.WEIGHT_SHA,
            historical_profile_reassigned=False, production_qualification=False, **values),
            sort_keys=True), flush=True)

    def test_01_serialized_backend_and_existing_prompt_caller(self):
        from tokenizers import Tokenizer
        raw = (self.directory / 'tokenizer.json').read_bytes()
        self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()),
                         legacy.PUBLIC_FILES['tokenizer.json'])
        original = base.decode(raw)
        # Independently account for the exact serializer representation change;
        # preserve every merge and its rank, and compare all remaining fields.
        pairs = [row.split(' ') for row in original['model']['merges']]
        self.assertEqual(len(pairs), 48900)
        self.assertTrue(all(len(pair) == 2 and all(pair) for pair in pairs))
        self.assertEqual([' '.join(pair) for pair in pairs], original['model']['merges'])
        expected = dict(original, model=dict(original['model'], merges=pairs))
        actual = base.decode(self.tokenizer.backend_tokenizer.to_str())
        self.assertEqual(actual, expected)
        state = base.decode(self.tokenizer.state())
        self.assertFalse(state['encode_special_tokens'])
        self.assertFalse(state['split_special_tokens'])
        self.assertFalse(state['add_bos_token'])
        self.assertFalse(state['add_eos_token'])
        self.assertEqual(len(self.tokenizer), 49152)
        self.assertEqual((self.tokenizer.bos_token_id, self.tokenizer.eos_token_id,
                          self.tokenizer.pad_token_id), (1, 2, 2))
        row = next(row for row in legacy.tasks() if row['partition'] == 'training')
        # The exact fixed template has this single-user expansion. This is not
        # an assertion about arbitrary message roles or all template APIs.
        text = ('<|im_start|>system\nYou are a helpful AI assistant named SmolLM, '
                'trained by Hugging Face<|im_end|>\n<|im_start|>user\n' + row['prompt'] +
                '<|im_end|>\n<|im_start|>assistant\n')
        self.assertEqual(self.tokenizer.apply_chat_template(
            [{'role': 'user', 'content': row['prompt']}],
            tokenize=False, add_generation_prompt=True), text)
        independent_backend = Tokenizer.from_str(raw.decode())
        expected_ids = independent_backend.encode(text, add_special_tokens=False).ids
        self.assertEqual(legacy.prompt_tokens(self.tokenizer, row, 128), expected_ids)
        ordinary = '12345 caf\u00e9\n  space'
        ids = independent_backend.encode(ordinary, add_special_tokens=False).ids
        self.assertEqual(self.tokenizer.encode(ordinary, add_special_tokens=False), ids)
        self.assertEqual(self.tokenizer.decode(ids, skip_special_tokens=True,
                         clean_up_tokenization_spaces=False),
                         independent_backend.decode(ids, skip_special_tokens=True))
        self.assertEqual(base.decode(self.tokenizer.backend_tokenizer.to_str()), expected)
        self.record('fixed_backend_and_existing_prompt', backend_canonical_sha256=
            hashlib.sha256(base.canonical(actual)).hexdigest(), full_backend_equal=True,
            state_sha256=hashlib.sha256(self.tokenizer.state()).hexdigest(),
            merge_representation='48900-ordered-reversible-string-to-pair-only',
            added_token_count=len(actual['added_tokens']), input_tokens=len(expected_ids),
            original_prompt_function='llm_runtime_pilot.prompt_tokens')

    def test_02_unsupported_interfaces_and_config_refuse(self):
        self.assertFalse(callable(self.tokenizer))
        self.assertFalse(hasattr(self.tokenizer, 'batch_decode'))
        for kwargs in ({'padding': True}, {'truncation': True}, {'return_tensors': 'pt'}):
            with self.subTest(kwargs=kwargs), self.assertRaises(TypeError):
                self.tokenizer.encode('hello', **kwargs)
        with self.assertRaisesRegex(ValueError, 'SMOLLM_V3_ENCODE_INTERFACE'):
            self.tokenizer.encode('hello', add_special_tokens=True)
        with self.assertRaisesRegex(ValueError, 'SMOLLM_V3_DECODE_INTERFACE'):
            self.tokenizer.decode([1, 2], skip_special_tokens=False)
        with self.assertRaisesRegex(ValueError, 'SMOLLM_V3_TEMPLATE_INTERFACE'):
            self.tokenizer.apply_chat_template([{'role': 'user', 'content': 'hello'}], tokenize=True)
        config = base.decode((self.directory / 'config.json').read_bytes())
        with self.assertRaisesRegex(ValueError, 'SMOLLM_V3_ORIGINAL_CONFIG'):
            current.mapped_config(dict(config, unsupported_option=True))
        # The old architecture guard remains strict for a 5.x representation.
        with self.assertRaisesRegex(ValueError, 'RUNTIME_CONFIG_PROFILE'):
            legacy.architecture(base.decode(current.mapped_config(config)))
        self.record('explicit_interface_refusals', old_config_guard_unchanged=True)

    def test_03_public_weight_contract_and_existing_decoder(self):
        torch = self.torch
        self.assertEqual(len(self.inventory), 272)
        self.assertEqual(sum(p.numel() for p in self.model.parameters()), 134515008)
        family = base.decode(legacy.FAMILY_PATH.read_bytes())
        self.assertEqual(self.contract['backbone']['index_root'],
                         family['material_pins']['fp32_backbone_index_root'])
        self.assertEqual(self.contract['numeric']['runtime_status'], 'required-not-executed')
        row = next(row for row in legacy.tasks() if row['partition'] == 'training')
        observed = current.decode_existing_caller(self.model, self.tokenizer, self.shapes,
                                                  self.manifest, row)
        tokens = legacy.prompt_tokens(self.tokenizer, row, 128)
        ids = torch.tensor([tokens], dtype=torch.int64)
        generated, root = [], hashlib.sha256()
        self.model.eval()
        with torch.inference_mode():
            for _ in range(2):
                mask = torch.ones_like(ids, dtype=torch.bool)
                positions = torch.arange(ids.shape[1]).reshape(1, -1)
                logits = self.model(input_ids=ids, attention_mask=mask,
                                    position_ids=positions, use_cache=False).logits[:, -1, :]
                self.assertEqual(logits.dtype, torch.float32)
                self.assertTrue(torch.isfinite(logits).all().item())
                root.update(logits.contiguous().numpy().tobytes())
                token = int(logits.argmax(dim=-1).item())
                generated.append(token)
                ids = torch.cat((ids, torch.tensor([[token]], dtype=torch.int64)), dim=-1)
        expected_text = self.tokenizer.decode(generated, skip_special_tokens=True,
                                              clean_up_tokenization_spaces=False)
        self.assertEqual(observed['response']['generated_token_ids'], [generated])
        self.assertEqual(observed['response']['decoded_outputs'], [expected_text])
        self.assertEqual(observed['logits_sha256'], root.hexdigest())
        self.assertEqual(observed['output_sha256'], hashlib.sha256(expected_text.encode()).hexdigest())
        self.record('public_weight_existing_decoder', parameter_count=134515008,
            tensor_count=272, contract=self.cid, backbone_index_root=self.contract['backbone']['index_root'],
            original_decoder_function='llm_runtime_pilot.decode -> decode_tokens',
            input_tokens=len(tokens), generated_tokens=2, generated_ids=generated,
            logits_sha256=root.hexdigest(), output_sha256=observed['output_sha256'],
            same_5_library_path_consistency=True, cross_old_new_library_comparison=False)

    def test_04_existing_lora_step_and_ordinary_adapter_roundtrip(self):
        from safetensors.torch import load, save
        torch = self.torch
        before = {name: legacy.tensor_descriptor(value)
                  for name, value in legacy.backbone_tensors(self.model, self.shapes).items()}
        current.readback(self.model, self.tokenizer, self.manifest)
        plan = current.observation_plan(self.manifest)
        wrapped = legacy.insert_lora(self.model, plan, 'candidate', torch)
        factors = legacy.adapter_tensors(wrapped, self.contract['targets'])
        trainable_parameters = sum(value.numel() for value in wrapped.parameters()
                                   if value.requires_grad)
        self.assertEqual(trainable_parameters, 230400)
        old_factors = {name: legacy.tensor_descriptor(value) for name, value in factors.items()}
        report = legacy.train(wrapped, self.tokenizer, plan, 'candidate', torch, torch.device('cpu'))
        self.assertEqual(report['steps'], 1)
        self.assertEqual(len(report['loss']), 1)
        self.assertGreater(report['supervised_tokens'], 0)
        after = {name: legacy.tensor_descriptor(value)
                 for name, value in legacy.backbone_tensors(wrapped, self.shapes).items()}
        self.assertEqual(after, before)
        self.assertTrue(any(legacy.tensor_descriptor(value) != old_factors[name]
                            for name, value in factors.items()))
        raw = save({name: value.detach().contiguous() for name, value in factors.items()})
        loaded = load(raw)
        self.assertEqual(set(loaded), set(factors))
        self.assertTrue(all(torch.equal(loaded[name], value) for name, value in factors.items()))
        shapes = {name: list(value.shape) for name, value in loaded.items()}
        legacy.copy_tensor_material(factors, {name: legacy.tensor_bytes(value)
            for name, value in loaded.items()}, shapes, torch, torch.device('cpu'))
        self.assertTrue(all(torch.equal(loaded[name], value) for name, value in factors.items()))
        self.assertEqual({name: legacy.tensor_descriptor(value) for name, value in
            legacy.backbone_tensors(wrapped, self.shapes).items()}, before)
        self.tokenizer.state()
        self.record('existing_lora_and_adapter_roundtrip', original_functions=
            ['llm_runtime_pilot.insert_lora', 'llm_runtime_pilot.train',
             'llm_runtime_pilot.copy_tensor_material'], training_steps=1,
            trainable_parameters=trainable_parameters, factor_tensors=len(factors), backbone_unchanged=True,
            adapter_bytes=len(raw), adapter_sha256=hashlib.sha256(raw).hexdigest(), training=report,
            model_quality_measured=False)


if __name__ == '__main__':
    unittest.main()
