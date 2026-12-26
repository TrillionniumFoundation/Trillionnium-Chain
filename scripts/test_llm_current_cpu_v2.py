"""New current-v2 ordinary controls, never relabelled historical test results.

Five real tiny-model controls plus two explicit configuration boundary controls.
There are no pretrained weights, advisory reproductions or provider stubs.
"""
import copy
import hashlib
import os
from pathlib import Path
import tempfile
import unittest

import llm_base_material as base
import llm_current_cpu_v2 as current


def write_fixture(directory, tensors=None):
    import torch
    from safetensors.torch import save
    from tokenizers import Tokenizer, models, pre_tokenizers
    from transformers import LlamaConfig, LlamaForCausalLM
    config = copy.deepcopy(current.CONFIG)
    encoded = base.canonical(LlamaConfig.from_dict(config).to_dict())
    current.architecture(base.decode(encoded))
    if tensors is None:
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(17)
            model = LlamaForCausalLM(LlamaConfig.from_dict(config))
        tensors = {name: value.detach().to(torch.bfloat16).contiguous()
                   for name, value in model.named_parameters()}
    vocabulary = {'<|endoftext|>': 0, '<|im_start|>': 1, '<|im_end|>': 2,
                  'alpha': 3, 'beta': 4, 'gamma': 5}
    vocabulary.update({f'fixture-{index}': index for index in range(6, 32)})
    backend = Tokenizer(models.WordLevel(vocabulary, unk_token='<|endoftext|>'))
    backend.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    tokenizer_config = dict(tokenizer_class='PreTrainedTokenizerFast',
        bos_token='<|im_start|>', eos_token='<|im_end|>', pad_token='<|im_end|>',
        unk_token='<|endoftext|>', model_max_length=128,
        clean_up_tokenization_spaces=False, padding_side='left', truncation_side='right')
    files = {'config.json': encoded, 'model.safetensors': save(tensors),
        'generation_config.json': base.canonical(dict(bos_token_id=1, eos_token_id=2, pad_token_id=2)),
        'tokenizer.json': backend.to_str().encode(),
        'tokenizer_config.json': base.canonical(tokenizer_config)}
    pins = {name: (len(raw), hashlib.sha256(raw).hexdigest()) for name, raw in files.items()}
    manifest = dict(model=current.MODEL, revision=current.REVISION,
        files={name: dict(size=size, sha256=sha, revision=current.REVISION)
               for name, (size, sha) in pins.items()})
    for name, raw in files.items():
        (directory / name).write_bytes(raw)
    (directory / 'material-manifest.json').write_bytes(base.canonical(manifest))
    return pins, manifest


@unittest.skipUnless(os.environ.get('TRNM_CURRENT_CPU_V2_TESTS') == '1',
                     'explicit current-v2 CPU opt-in absent; new model controls NOT_RUN')
class CurrentCpuV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = current.environment()
        import torch
        cls.torch = torch
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.pins, self.manifest = write_fixture(self.directory)

    def loaded(self):
        return current.load(self.directory, self.pins)

    def ids(self, tokenizer):
        return self.torch.tensor([tokenizer.encode('alpha beta gamma alpha',
                                add_special_tokens=False)], dtype=self.torch.int64)

    def forward(self, model, tokenizer):
        ids = self.ids(tokenizer)
        with self.torch.inference_mode():
            return model(input_ids=ids, attention_mask=self.torch.ones_like(ids),
                         use_cache=False).logits

    def test_v2_config_is_explicit_and_old_config_guard_still_refuses(self):
        import llm_runtime_pilot as legacy
        self.assertEqual(current.architecture(copy.deepcopy(current.CONFIG))['schema'],
                         'trnm-tiny-llama-default-rope-current-v2')
        with self.assertRaisesRegex(ValueError, 'RUNTIME_CONFIG_PROFILE'):
            legacy.architecture(copy.deepcopy(current.CONFIG))
        self.assertEqual(len(self.profile['packages']), 46)
        self.assertFalse(self.profile['production_qualification'])
        self.assertFalse(self.profile['proof_of_execution'])

    def test_unknown_config_fields_models_and_rope_policies_refuse(self):
        altered = [dict(current.CONFIG, unknown_field=True),
                   dict(current.CONFIG, model_type='unregistered'),
                   dict(current.CONFIG, rope_parameters={'rope_type': 'linear', 'factor': 2}),
                   dict(current.CONFIG, num_hidden_layers=2)]
        for config in altered:
            with self.subTest(config=config), self.assertRaisesRegex(ValueError, 'CURRENT_V2_CONFIG_SCHEMA'):
                current.architecture(config)

    def test_loaded_bytes_match_official_local_loader_and_forward(self):
        from transformers import AutoModelForCausalLM, AutoTokenizer
        model, tokenizer, inventory, manifest = self.loaded()
        reference = AutoModelForCausalLM.from_pretrained(str(self.directory),
            local_files_only=True, trust_remote_code=False, dtype=self.torch.float32,
            attn_implementation='eager')
        original_tokenizer = AutoTokenizer.from_pretrained(str(self.directory),
            local_files_only=True, trust_remote_code=False)
        self.assertEqual(current.tokenizer_state(tokenizer), current.tokenizer_state(original_tokenizer))
        self.assertEqual(set(inventory), set(current.tensor_shapes(current.CONFIG)))
        self.assertTrue(all(row['dtype'] == 'BF16' for row in inventory.values()))
        self.assertEqual(model.generation_config.to_dict(), reference.generation_config.to_dict())
        for name, shape in current.tensor_shapes(current.CONFIG).items():
            with self.subTest(parameter=name):
                value = model.get_parameter(name)
                self.assertEqual(list(value.shape), shape)
                self.assertEqual(value.dtype, self.torch.float32)
                self.assertTrue(self.torch.equal(value, reference.get_parameter(name)))
        self.assertTrue(self.torch.equal(self.forward(model, tokenizer),
                                         self.forward(reference, original_tokenizer)))
        self.assertEqual(current.readback(model, tokenizer, manifest), current.CONFIG)

    def test_greedy_decode_matches_direct_generation(self):
        model, tokenizer, _, _ = self.loaded()
        ids = self.ids(tokenizer)
        sequence = ids.clone()
        with self.torch.inference_mode():
            for _ in range(3):
                logits = model(input_ids=sequence, attention_mask=self.torch.ones_like(sequence),
                               use_cache=False).logits[:, -1]
                sequence = self.torch.cat((sequence, logits.argmax(dim=-1, keepdim=True)), dim=1)
            direct = model.generate(input_ids=ids, attention_mask=self.torch.ones_like(ids),
                do_sample=False, max_new_tokens=3, use_cache=False, eos_token_id=None,
                pad_token_id=2)
        self.assertTrue(self.torch.equal(sequence, direct))

    def test_dense_safetensors_roundtrip_preserves_tensors_and_forward(self):
        model, tokenizer, _, _ = self.loaded()
        expected = self.forward(model, tokenizer)
        tensors = {name: value.detach().to(self.torch.bfloat16).contiguous()
                   for name, value in model.named_parameters()}
        other = self.directory / 'roundtrip'
        other.mkdir()
        pins, _ = write_fixture(other, tensors)
        restored, restored_tokenizer, _, manifest = current.load(other, pins)
        for name, value in model.named_parameters():
            self.assertTrue(self.torch.equal(value, restored.get_parameter(name)))
        self.assertTrue(self.torch.equal(expected, self.forward(restored, restored_tokenizer)))
        self.assertEqual(current.readback(restored, restored_tokenizer, manifest), current.CONFIG)

    def test_adapter_safetensors_copy_keeps_backbone_and_exact_readback(self):
        from safetensors.torch import save
        model, tokenizer, _, _ = self.loaded()
        wrapped = current.insert_adapter(model)
        original_backbone = {name: value.detach().clone() for name, value in
                             wrapped.named_parameters() if '.lora_' not in name}
        parameters = current.adapter_parameters(wrapped)
        factors = {name: self.torch.full_like(value, 0.03125) for name, value in parameters.items()}
        raw = save(factors)
        current.copy_adapter_bytes(wrapped, raw, hashlib.sha256(raw).hexdigest())
        for name, value in parameters.items():
            self.assertTrue(self.torch.equal(value, factors[name]))
        for name, value in original_backbone.items():
            self.assertTrue(self.torch.equal(value, wrapped.get_parameter(name)))
        self.assertTrue(self.torch.isfinite(self.forward(wrapped, tokenizer)).all().item())

    def test_real_lora_gradient_update_preserves_backbone(self):
        model, tokenizer, _, _ = self.loaded()
        original_output = self.forward(model, tokenizer)
        wrapped = current.insert_adapter(model)
        parameters = current.adapter_parameters(wrapped)
        original_backbone = {name: value.detach().clone() for name, value in
                             wrapped.named_parameters() if '.lora_' not in name}
        self.assertTrue(self.torch.equal(original_output, self.forward(wrapped, tokenizer)))
        self.assertTrue(all(value.count_nonzero().item() == 0 for name, value in
                            parameters.items() if '.lora_B.' in name))
        optimizer = self.torch.optim.SGD(parameters.values(), lr=0.1)
        optimizer.zero_grad(set_to_none=True)
        ids = self.ids(tokenizer)
        output = wrapped(input_ids=ids, attention_mask=self.torch.ones_like(ids),
                         use_cache=False).logits
        loss = self.torch.nn.functional.cross_entropy(output[:, :-1].reshape(-1, 32),
                                                      ids[:, 1:].reshape(-1))
        self.assertTrue(self.torch.isfinite(loss).item())
        loss.backward()
        self.assertTrue(all(value.grad is not None and self.torch.isfinite(value.grad).all().item()
                            for value in parameters.values()))
        self.assertTrue(any(value.grad.count_nonzero().item() > 0 for name, value in
                            parameters.items() if '.lora_B.' in name))
        optimizer.step()
        self.assertTrue(any(value.count_nonzero().item() > 0 for name, value in
                            parameters.items() if '.lora_B.' in name))
        for name, value in original_backbone.items():
            self.assertTrue(self.torch.equal(value, wrapped.get_parameter(name)))
        self.assertFalse(self.torch.equal(original_output, self.forward(wrapped, tokenizer)))


if __name__ == '__main__':
    unittest.main()
