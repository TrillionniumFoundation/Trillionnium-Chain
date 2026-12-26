"""New 5.27 identity preserving snapshot obligations and original tokenizer semantics.

Only the explicit tensor-test environment imports optional Torch/Transformers.
The tiny family has real BF16 weights, tied FP32 parameters and actual forward
computations. It does not qualify the full model, independence or FinalUse.
The V2/V4 automatic-path mismatch remains a recorded failure. This suite uses an
explicit file backend reference and separately detects the automatic conversion.
"""
import builtins
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import llm_base_material_527_v3 as base
import llm_runtime_pilot as runtime


def tiny_material(directory, *, vocabulary=32):
    """Deterministic genuine tensor fixture; no pretrained weights are used."""
    import torch
    from safetensors.torch import save
    from tokenizers import Tokenizer, decoders, models, pre_tokenizers
    from transformers import LlamaConfig, LlamaForCausalLM

    # Explicit original protocol configuration, not a v5 to_dict serialization.
    # The new loader separately maps actual v5 rope_parameters and head_dim.
    config = dict(model_type='llama', architectures=['LlamaForCausalLM'],
        num_hidden_layers=1, hidden_size=8, intermediate_size=16,
        num_attention_heads=2, num_key_value_heads=1, vocab_size=vocabulary,
        max_position_embeddings=128, tie_word_embeddings=True, attention_bias=False,
        mlp_bias=False, rope_theta=100000, rope_scaling=None, rope_interleaved=False,
        rms_norm_eps=1e-5, hidden_act='silu', attention_dropout=0.0, pretraining_tp=1,
        initializer_range=0.02, use_cache=True, torch_dtype='bfloat16',
        bos_token_id=1, eos_token_id=2, pad_token_id=2)
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(17)
        model = LlamaForCausalLM(LlamaConfig.from_dict(config))
    tensors = {name: value.detach().to(torch.bfloat16).contiguous()
               for name, value in model.named_parameters()}
    vocabulary_map = {'<|endoftext|>': 0, '<|im_start|>': 1, '<|im_end|>': 2,
                      'alpha': 3, 'beta': 4, 'gamma': 5}
    # Same BPE/Digits/ByteLevel scalar configuration as the pinned real model,
    # with a tiny synthetic vocabulary. It is intentionally not a full byte
    # alphabet: the original four-word tests retain their exact IDs and shape.
    pieces = ['a', 'l', 'p', 'h', 'b', 'e', 't', 'g', 'm',
              'al', 'alp', 'alph', 'be', 'bet', 'ga', 'gam', 'gamm',
              '1', '2', '3', '12', '123']
    vocabulary_map.update({piece: i for i, piece in enumerate(pieces, 6)})
    if vocabulary < len(vocabulary_map):
        raise ValueError('tiny BPE fixture needs at least 28 vocabulary entries')
    vocabulary_map.update({f'fixture-{i}': i for i in range(len(vocabulary_map), vocabulary)})
    merges = [('a', 'l'), ('al', 'p'), ('alp', 'h'), ('alph', 'a'),
              ('b', 'e'), ('be', 't'), ('bet', 'a'),
              ('g', 'a'), ('ga', 'm'), ('gam', 'm'), ('gamm', 'a'),
              ('1', '2'), ('12', '3')]
    # Omit prefix/suffix: the Rust builder defaults to None, while the Python
    # kwargs binding requires a string when either key is explicitly supplied.
    backend = Tokenizer(models.BPE(vocabulary_map, merges, dropout=None, unk_token=None,
        fuse_unk=False, byte_fallback=False, ignore_merges=False))
    backend.pre_tokenizer = pre_tokenizers.Sequence([
        pre_tokenizers.Digits(individual_digits=True), pre_tokenizers.ByteLevel(add_prefix_space=False)])
    backend.decoder = decoders.ByteLevel()
    added = {str(i): dict(content=token, lstrip=False, normalized=False, rstrip=False,
                         single_word=False, special=True)
             for token, i in vocabulary_map.items() if i < 3}
    tokenizer_config = dict(tokenizer_class='GPT2Tokenizer', added_tokens_decoder=added,
        bos_token='<|im_start|>', eos_token='<|im_end|>', pad_token='<|im_end|>',
        unk_token='<|endoftext|>', additional_special_tokens=['<|im_start|>', '<|im_end|>'],
        chat_template='{{ messages[0]["content"] }}', model_max_length=128,
        add_prefix_space=False, clean_up_tokenization_spaces=False)
    special = {key: tokenizer_config[key] for key in
               ('bos_token', 'eos_token', 'pad_token', 'unk_token', 'additional_special_tokens')}
    blobs = {'model.safetensors': save(tensors), 'config.json': base.canonical(config),
        'generation_config.json': base.canonical(dict(bos_token_id=1, eos_token_id=2, pad_token_id=2)),
        'tokenizer_config.json': base.canonical(tokenizer_config),
        'tokenizer.json': backend.to_str().encode(),
        'special_tokens_map.json': base.canonical(special),
        'README.md': b'explicit tiny untrained Llama fixture, not pretrained model evidence'}
    pins = {name: (len(raw), hashlib.sha256(raw).hexdigest()) for name, raw in blobs.items()}
    manifest = dict(model=runtime.MODEL, revision=runtime.REVISION,
        files={name: dict(size=size, sha256=sha, revision=runtime.REVISION)
               for name, (size, sha) in pins.items()})
    for name, raw in blobs.items():
        (directory / name).write_bytes(raw)
    (directory / 'material-manifest.json').write_bytes(base.canonical(manifest))
    # JSON changes integer object keys (e.g. id2label) to strings. The expected
    # input is the actual encoded configuration, not its pre-encoding builder.
    return pins, manifest, base.decode(blobs['config.json'])


def snapshot_path_tokenizer(directory):
    """Independent file read, with upstream path/config/special-token loading.

    Supplying the explicitly read backend is required in 5.27: the automatic
    converter otherwise recreates GPT2 and loses the fixed Digits semantics.
    This is not a claim of equivalence to the unadapted automatic path.
    """
    from tokenizers import Tokenizer
    from transformers import GPT2Tokenizer
    backend = Tokenizer.from_file(str(directory / 'tokenizer.json'))
    tokenizer = GPT2Tokenizer.from_pretrained(str(directory), local_files_only=True,
        trust_remote_code=False, tokenizer_object=backend)
    # The explicit compatibility contract preserves the original file processor,
    # including null, rather than GPT2's automatically added empty template.
    tokenizer.backend_tokenizer.post_processor = backend.post_processor
    tokenizer.padding_side = 'left'
    return tokenizer


@unittest.skipUnless(os.environ.get('TRNM_TRANSFORMERS527_TENSOR_TESTS') == '1',
                     'explicit new 5.27 tensor opt-in absent; actual snapshot NOT_RUN')
class ActualBaseMaterial527Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.runtime_guard()
        import torch
        from transformers import AutoModelForCausalLM, LlamaForCausalLM
        cls.torch, cls.auto_model, cls.model_class = torch, AutoModelForCausalLM, LlamaForCausalLM
        torch.set_num_threads(1)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.pins, self.manifest, self.config = tiny_material(self.root)
        self.material = base.capture(self.root, self.pins, runtime.MODEL, runtime.REVISION,
                                     self.pins['model.safetensors'][1])
        self.shapes = runtime.contract_module().architecture_shapes(runtime.architecture(self.config))

    def loaded(self, material=None):
        material = material or self.material
        tokenizer = base.tokenizer_from_material(material)
        model, inventory = base.model_from_material(material, self.shapes, self.torch)
        base.bind_loaded(material, model, tokenizer)
        return model, tokenizer, inventory

    def forward(self, model, tokenizer, text='alpha beta gamma alpha'):
        ids = self.torch.tensor([tokenizer.encode(text, add_special_tokens=False)], dtype=self.torch.int64)
        with self.torch.inference_mode():
            return model(input_ids=ids, attention_mask=self.torch.ones_like(ids), use_cache=False).logits

    def test_real_bytes_loading_matches_original_path_loader_and_forward(self):
        reference = self.auto_model.from_pretrained(str(self.root), local_files_only=True,
            trust_remote_code=False, dtype=self.torch.float32, attn_implementation='eager', use_kernels=False)
        original_tokenizer = snapshot_path_tokenizer(self.root)
        loaded, tokenizer, inventory = self.loaded()
        self.assertEqual(set(inventory), set(self.shapes))
        self.assertTrue(all(item['dtype'] == 'BF16' for item in inventory.values()))
        # from_pretrained records its source filename in init_kwargs; the byte
        # constructor has no path. Compare every actual token semantic field;
        # each loaded object still binds its own complete initialization state.
        actual_state = base.decode(base._tokenizer_state(tokenizer))
        reference_state = base.decode(base._tokenizer_state(original_tokenizer))
        actual_state.pop('initialization_options'); reference_state.pop('initialization_options')
        self.assertEqual(actual_state, reference_state)
        self.assertEqual(loaded.generation_config.to_dict(), reference.generation_config.to_dict())
        self.assertEqual(loaded.lm_head.weight.data_ptr(), loaded.model.embed_tokens.weight.data_ptr())
        for name, shape in self.shapes.items():
            with self.subTest(name=name):
                actual = loaded.get_parameter(name)
                self.assertEqual(actual.dtype, self.torch.float32)
                self.assertEqual(list(actual.shape), shape)
                self.assertTrue(self.torch.equal(actual, reference.get_parameter(name)))
        self.assertTrue(self.torch.equal(self.forward(loaded, tokenizer),
                                         self.forward(reference, original_tokenizer)))
        self.assertEqual(base.loaded_config(loaded, tokenizer, self.manifest), self.config)

    def test_replaced_all_disk_members_cannot_change_captured_model_or_tokenizer(self):
        reference, reference_tokenizer, _ = self.loaded()
        original = self.forward(reference, reference_tokenizer)
        for name in self.pins:
            (self.root / name).write_bytes(b'executable-or-wrong-material-after-capture')
        # All model path discovery is disallowed; a pure in-memory model load
        # must pass None to the standard constructor and supply its config/state.
        normal = self.model_class.from_pretrained
        def in_memory(path, *args, **kwargs):
            self.assertIsNone(path)
            self.assertIn('state_dict', kwargs)
            self.assertIn('generation_config', kwargs)
            return normal(path, *args, **kwargs)
        original_open = builtins.open
        def no_source_open(file, *args, **kwargs):
            if isinstance(file, (str, os.PathLike)) and Path(file).is_relative_to(self.root):
                raise AssertionError('model source path reopened')
            return original_open(file, *args, **kwargs)
        original_path_open = Path.open
        def no_source_path_open(path, *args, **kwargs):
            if path.is_relative_to(self.root):
                raise AssertionError('model source path reopened')
            # New version guards may read the installed distribution metadata;
            # none of these reads is allowed to reopen captured model members.
            return original_path_open(path, *args, **kwargs)
        with patch.object(self.model_class, 'from_pretrained', side_effect=in_memory), \
                patch.object(builtins, 'open', side_effect=no_source_open), \
                patch.object(Path, 'open', new=no_source_path_open):
            loaded, tokenizer, _ = self.loaded()
        self.assertEqual(tokenizer.encode('alpha beta', add_special_tokens=False), [3, 4])
        self.assertTrue(self.torch.equal(self.forward(loaded, tokenizer), original))
        self.assertEqual(base.loaded_config(loaded, tokenizer, self.manifest), self.config)

    def test_undeclared_adapter_template_index_and_pickle_files_are_never_discovered(self):
        original, original_tokenizer, _ = self.loaded()
        before = self.forward(original, original_tokenizer)
        for name, raw in {
            'adapter_config.json': b'{"base_model_name_or_path":"undeclared-external-path"}',
            'chat_template.jinja': b'poisoned template',
            'model.safetensors.index.json': b'{"weight_map":{"model.norm.weight":"external.bin"}}',
            'pytorch_model.bin': b'not a permitted weight format',
        }.items():
            (self.root / name).write_bytes(raw)
        material = base.capture(self.root, self.pins, runtime.MODEL, runtime.REVISION,
                                self.pins['model.safetensors'][1])
        loaded, tokenizer, _ = self.loaded(material)
        self.assertTrue(self.torch.equal(before, self.forward(loaded, tokenizer)))
        self.assertEqual(base._tokenizer_state(original_tokenizer), base._tokenizer_state(tokenizer))

    def test_unchanged_vocab_size_and_template_do_not_hide_loaded_tokenizer_change(self):
        from tokenizers import Tokenizer
        model, tokenizer, _ = self.loaded()
        changed = json.loads(tokenizer.backend_tokenizer.to_str())
        changed['model']['vocab']['alpha'], changed['model']['vocab']['beta'] = 4, 3
        template, length = tokenizer.chat_template, len(tokenizer)
        tokenizer._tokenizer = Tokenizer.from_str(json.dumps(changed))
        self.assertEqual(len(tokenizer), length)
        self.assertEqual(tokenizer.chat_template, template)
        self.assertEqual(tokenizer.encode('alpha beta', add_special_tokens=False), [4, 3])
        with self.assertRaisesRegex(ValueError, 'BASE_TOKENIZER_CHANGED'):
            base.loaded_config(model, tokenizer, self.manifest)

    def test_actual_rope_and_rms_config_changes_are_refused(self):
        for name, altered in [('rope_theta', 16), ('rms_norm_eps', 0.125)]:
            model, tokenizer, _ = self.loaded()
            if name == 'rope_theta':
                model.config.rope_parameters['rope_theta'] = altered
            else:
                setattr(model.config, name, altered)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'BASE_CONFIG_CHANGED'):
                base.loaded_config(model, tokenizer, self.manifest)

    def test_wrong_bf16_inventory_and_nonfinite_refuse_before_model_constructor(self):
        from safetensors.torch import load, save
        source = load(self.material.raw('model.safetensors'))
        # Select a deterministic matrix: safetensors' iteration order is not a shape guarantee.
        name = next(name for name in sorted(source) if source[name].ndim > 1)
        mutations = []
        floating = dict(source); floating[name] = source[name].float(); mutations.append(('float32', floating))
        missing = dict(source); del missing[name]; mutations.append(('missing', missing))
        extra = dict(source); extra['undeclared.weight'] = source[name].clone(); mutations.append(('extra', extra))
        shape = dict(source); shape[name] = source[name].reshape(-1)
        self.assertNotEqual(shape[name].shape, source[name].shape)
        mutations.append(('shape', shape))
        nonfinite = {key: value.clone() for key, value in source.items()}
        nonfinite[name].view(-1)[0] = float('nan'); mutations.append(('nonfinite', nonfinite))
        for label, tensors in mutations:
            changed = dict(self.material.files); changed['model.safetensors'] = save(tensors)
            material = base.BaseMaterial(self.material.manifest_raw, tuple(sorted(changed.items())))
            with self.subTest(label=label), \
                    patch.object(self.model_class, 'from_pretrained', side_effect=AssertionError('partial model load')), \
                    self.assertRaises(ValueError):
                base.model_from_material(material, self.shapes, self.torch)

    def test_make_contract_uses_loaded_configuration_even_after_source_directory_removal(self):
        model, tokenizer, _ = self.loaded()
        for path in self.root.iterdir():
            path.unlink()
        plan = dict(runtime_profile=base.PROFILE, qualification=False)
        with patch.object(runtime, 'contract_from_inventory', return_value=('tiny-contract-probe',)) as freeze:
            result = base.make_contract(model, tokenizer, self.shapes,
                                           self.root, self.manifest, plan)
        self.assertEqual(result, ('tiny-contract-probe',))
        self.assertEqual(freeze.call_args.args[2], self.config)
        self.assertEqual(set(freeze.call_args.args[0]), set(self.shapes))


@unittest.skipUnless(os.environ.get('TRNM_TRANSFORMERS527_TENSOR_TESTS') == '1',
                     'explicit new 5.27 boundary controls NOT_RUN')
class Runtime527BoundaryTests(unittest.TestCase):
    # Reuse fixture helpers without inheriting or double-counting the seven tests.
    @classmethod
    def setUpClass(cls):
        ActualBaseMaterial527Tests.setUpClass.__func__(cls)
    setUp = ActualBaseMaterial527Tests.setUp
    loaded = ActualBaseMaterial527Tests.loaded
    forward = ActualBaseMaterial527Tests.forward

    def test_extra_token_properties_are_bound_when_public_strings_and_backend_do_not_change(self):
        from tokenizers import AddedToken
        model, tokenizer, _ = self.loaded()
        text = list(tokenizer.extra_special_tokens)
        ids = list(tokenizer.extra_special_tokens_ids)
        backend = tokenizer.backend_tokenizer.to_str()
        tokenizer._extra_special_tokens = [AddedToken(value, normalized=True, special=True)
                                            for value in text]
        self.assertEqual(tokenizer.extra_special_tokens, text)
        self.assertEqual(tokenizer.extra_special_tokens_ids, ids)
        self.assertEqual(tokenizer.backend_tokenizer.to_str(), backend)
        with self.assertRaisesRegex(ValueError, 'BASE_TOKENIZER_CHANGED'):
            base.loaded_config(model, tokenizer, self.manifest)

    def test_actual_rms_behavior_and_rope_buffers_cannot_change_under_unchanged_config(self):
        import copy
        for mutation in ('rms-behavior', 'rope-buffer', 'module-config', 'forward-hook'):
            model, tokenizer, _ = self.loaded()
            config = base.canonical(model.config.to_dict())
            if mutation == 'rms-behavior':
                model.model.norm.variance_epsilon = 0.125
            elif mutation == 'rope-buffer':
                with self.torch.no_grad():
                    model.model.rotary_emb.inv_freq.mul_(0.5)
            elif mutation == 'module-config':
                model.model.layers[0].self_attn.config = copy.deepcopy(model.config)
            else:
                model.model.norm.register_forward_hook(lambda module, inputs, output: output)
            self.assertEqual(base.canonical(model.config.to_dict()), config)
            with self.subTest(mutation=mutation), self.assertRaisesRegex(ValueError,
                    'BASE_OBJECT_CHANGED|MODULE_CONFIG|MODULE_HOOKS'):
                base.loaded_config(model, tokenizer, self.manifest)

    def test_loaded_parameter_bytes_cannot_change_under_unchanged_config_and_types(self):
        model, tokenizer, _ = self.loaded()
        with self.torch.no_grad():
            model.model.layers[0].self_attn.q_proj.weight[0, 0].add_(1)
        with self.assertRaisesRegex(ValueError, 'BASE_OBJECT_CHANGED'):
            base.loaded_config(model, tokenizer, self.manifest)

    def test_same_class_and_weight_module_replacement_is_a_different_bound_object(self):
        model, tokenizer, _ = self.loaded()
        old = model.model.layers[0].self_attn.q_proj
        replacement = self.torch.nn.Linear(8, 8, bias=False)
        replacement.load_state_dict(old.state_dict()); replacement.eval()
        model.model.layers[0].self_attn.q_proj = replacement
        with self.assertRaisesRegex(ValueError, 'BASE_OBJECT_CHANGED'):
            base.loaded_config(model, tokenizer, self.manifest)

    def test_kernel_network_and_foreign_module_boundaries_are_actual(self):
        with patch('transformers.modeling_utils.kernelize', side_effect=AssertionError('kernel path called')), \
             patch('socket.socket.connect', side_effect=AssertionError('network called')):
            model, tokenizer, _ = self.loaded()
        with patch.dict(os.environ, {'USE_HUB_KERNELS': '1'}), \
             patch.object(self.model_class, 'from_pretrained', side_effect=AssertionError('constructor reached')):
            with self.assertRaisesRegex(ValueError, 'KERNEL_OFFLINE_POLICY'):
                base.model_from_material(self.material, self.shapes, self.torch)
        model._use_kernels = True
        with self.assertRaisesRegex(ValueError, 'OBJECT_PROFILE'):
            base.loaded_config(model, tokenizer, self.manifest)
        model, tokenizer, _ = self.loaded()
        model.model.layers[0].mlp.act_fn = self.torch.nn.Identity()
        with self.assertRaisesRegex(ValueError, 'MODULE_IMPLEMENTATION'):
            base.loaded_config(model, tokenizer, self.manifest)

    def test_config_code_kernel_and_fusion_selectors_refuse_before_model_constructor(self):
        for key in ('auto_map', 'quantization_config', 'kernel_config', 'fusion_config',
                    'attn_implementation', 'rope_parameters', 'device_map'):
            config = dict(self.config); config[key] = {}
            files = dict(self.material.files); files['config.json'] = base.canonical(config)
            material = base.BaseMaterial(self.material.manifest_raw, tuple(sorted(files.items())))
            with self.subTest(key=key), \
                 patch.object(self.model_class, 'from_pretrained', side_effect=AssertionError('constructor reached')), \
                 self.assertRaisesRegex(ValueError, 'CONFIG_INPUT'):
                base.model_from_material(material, self.shapes, self.torch)

    def test_new_binding_is_not_accepted_by_the_original_runtime_namespace(self):
        import llm_base_material as original
        model, tokenizer, _ = self.loaded()
        self.assertEqual(base.loaded_config(model, tokenizer, self.manifest), self.config)
        with self.assertRaisesRegex(ValueError, 'BASE_LOAD_BINDING'):
            original.loaded_config(model, tokenizer, self.manifest)
        self.assertFalse(hasattr(model, '_trnm_base_material'))

    def test_strict_actual_rope_mapping_does_not_normalize_unsupported_fields_away(self):
        model, _, _ = self.loaded()
        actual = model.config.to_dict()
        self.assertEqual(base.loaded_architecture(actual), runtime.architecture(self.config))
        for rope in ({'rope_type': 'linear', 'rope_theta': 100000, 'factor': 2},
                     {'rope_type': 'default', 'rope_theta': 100000, 'partial_rotary_factor': 0.5}):
            changed = dict(actual, rope_parameters=rope)
            with self.assertRaisesRegex(ValueError, 'ROPE_PROFILE'):
                base.loaded_architecture(changed)
        changed = dict(actual, head_dim=8)
        with self.assertRaisesRegex(ValueError, 'HEAD_DIM'):
            base.loaded_architecture(changed)

    def test_new_loader_supports_real_lora_update_without_relabeling_it_pristine(self):
        from peft import LoraConfig, get_peft_model
        torch = self.torch
        model, tokenizer, _ = self.loaded()
        trained = get_peft_model(model, LoraConfig(r=4, lora_alpha=8, lora_dropout=0.0,
            target_modules=['q_proj', 'v_proj'], bias='none', use_rslora=False, use_dora=False))
        selected = {name: value for name, value in trained.named_parameters() if value.requires_grad}
        frozen = {name: value.detach().clone() for name, value in trained.named_parameters()
                  if not value.requires_grad}
        before = {name: value.detach().clone() for name, value in selected.items()}
        self.assertEqual(sum(value.numel() for value in selected.values()), 112)
        self.assertTrue(all('lora_' in name for name in selected))
        ids = torch.tensor([[3, 4, 5, 3, 2]], dtype=torch.int64)
        trained.train()
        optimizer = torch.optim.AdamW(list(selected.values()), lr=0.002, weight_decay=0)
        optimizer.zero_grad(set_to_none=True)
        loss = trained(input_ids=ids, attention_mask=torch.ones_like(ids), labels=ids, use_cache=False).loss
        self.assertTrue(bool(torch.isfinite(loss))); loss.backward()
        self.assertTrue(all(value.grad is not None and bool(torch.isfinite(value.grad).all())
                            for value in selected.values()))
        optimizer.step()
        self.assertTrue(any(not torch.equal(before[name], value) for name, value in selected.items()))
        for name, value in trained.named_parameters():
            if name in frozen: self.assertTrue(torch.equal(value, frozen[name]), name)
        with self.assertRaises(ValueError):
            base.loaded_config(model, tokenizer, self.manifest)

    def test_hidden_rotary_fallback_runs_without_kernel_resolution_or_network(self):
        from contextlib import ExitStack
        import importlib
        from transformers.models.llama import modeling_llama as llama
        routes = {
            'transformers.modeling_utils': ['kernelize'],
            'transformers.integrations.hub_kernels': ['kernelize'],
            'kernels': ['kernelize', 'get_kernel'],
            'kernels._internals.layer.kernelize': ['kernelize'],
            'kernels._internals.layer.layer': ['get_kernel', 'get_local_kernel', 'get_kernel_with_resolver'],
        }
        with ExitStack() as stack:
            stack.enter_context(patch('socket.socket.connect', side_effect=AssertionError('network called')))
            for module_name, names in routes.items():
                for name in names:
                    stack.enter_context(patch.object(importlib.import_module(module_name), name,
                        side_effect=AssertionError('kernel resolution called: '+module_name+'.'+name)))
            model, tokenizer, _ = self.loaded()
            attention = model.model.layers[0].self_attn
            self.assertEqual(set(attention.__dict__['_kernel_funcs']), {'rotary_pos_emb'})
            hidden = attention.__dict__['_kernel_funcs']['rotary_pos_emb']
            self.assertIs(type(hidden), type(llama.apply_rotary_pos_emb))
            self.assertIs(hidden.forward.__self__, hidden)
            self.assertIs(hidden.forward.__func__, type(hidden).forward)
            self.assertNotIn('_kernel_repo', hidden.__dict__)
            output = self.forward(model, tokenizer)
            self.assertEqual(list(output.shape), [1,4,32])
            self.assertTrue(bool(self.torch.isfinite(output).all()))
            self.assertEqual(base.loaded_config(model, tokenizer, self.manifest), self.config)

    def test_hidden_rotary_wrapper_mutations_are_refused(self):
        from types import MethodType
        for mutation in ('same-class-replacement', 'extra-key', 'repo', 'forward',
                         'parameter', 'buffer', 'child', 'hook', 'nested', 'call-shadow'):
            model, tokenizer, _ = self.loaded()
            hidden = model.model.layers[0].self_attn.__dict__['_kernel_funcs']
            wrapper = hidden['rotary_pos_emb']
            if mutation == 'same-class-replacement':
                hidden['rotary_pos_emb'] = type(wrapper)()
            elif mutation == 'extra-key':
                hidden['undeclared'] = wrapper
            elif mutation == 'repo':
                wrapper.__dict__['_kernel_repo'] = object()
            elif mutation == 'forward':
                wrapper.forward = MethodType(lambda self, *args, **kwargs: None, wrapper)
            elif mutation == 'parameter':
                wrapper.register_parameter('undeclared', self.torch.nn.Parameter(self.torch.ones(1)))
            elif mutation == 'buffer':
                wrapper.register_buffer('undeclared', self.torch.ones(1))
            elif mutation == 'child':
                wrapper.add_module('undeclared', self.torch.nn.Identity())
            elif mutation == 'hook':
                wrapper.register_forward_hook(lambda module, args, output: output)
            elif mutation == 'nested':
                wrapper.__dict__['_kernel_funcs'] = {}
            else:
                wrapper.__dict__['_call_impl'] = wrapper._call_impl
            with self.subTest(mutation=mutation), self.assertRaisesRegex(ValueError,
                    'BASE_OBJECT_CHANGED|KERNEL_|MODULE_FORWARD_SELF|MODULE_HOOKS|MODULE_CALL_SHADOW'):
                base.loaded_config(model, tokenizer, self.manifest)

    def test_global_rotary_wrapper_changes_are_refused(self):
        from transformers.models.llama import modeling_llama as llama
        model, tokenizer, _ = self.loaded()
        original = llama.apply_rotary_pos_emb
        with patch.object(llama, 'apply_rotary_pos_emb', type(original)()):
            with self.assertRaisesRegex(ValueError, 'BASE_OBJECT_CHANGED'):
                base.loaded_config(model, tokenizer, self.manifest)
        with patch.dict(original.__dict__, {'_kernel_repo': object()}):
            with self.assertRaisesRegex(ValueError, 'KERNEL_WRAPPER_STATE'):
                base.loaded_config(model, tokenizer, self.manifest)
        self.assertEqual(base.loaded_config(model, tokenizer, self.manifest), self.config)

    def test_same_forward_function_on_a_foreign_self_and_call_shadows_are_refused(self):
        for mutation in ('linear-forward-self', 'hidden-forward-self', 'linear-call-shadow'):
            model, tokenizer, _ = self.loaded()
            if mutation == 'hidden-forward-self':
                target = model.model.layers[0].self_attn.__dict__['_kernel_funcs']['rotary_pos_emb']
                other = type(target)()
            else:
                target = model.model.layers[0].self_attn.q_proj
                other = self.torch.nn.Linear(8,8,bias=False)
            before = target.forward.__func__
            if mutation == 'linear-call-shadow':
                target.__dict__['_call_impl'] = other._call_impl
            else:
                target.forward = other.forward
            self.assertIs(target.forward.__func__, before)
            with self.subTest(mutation=mutation), self.assertRaisesRegex(ValueError,
                    'MODULE_FORWARD_SELF|MODULE_CALL_SHADOW'):
                base.loaded_config(model, tokenizer, self.manifest)


@unittest.skipUnless(os.environ.get('TRNM_TRANSFORMERS527_TENSOR_TESTS') == '1',
                     'explicit new 5.27 tensor opt-in absent; tokenizer semantics NOT_RUN')
class Runtime527TokenizerSemanticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ActualBaseMaterial527Tests.setUpClass.__func__(cls)
    setUp = ActualBaseMaterial527Tests.setUp
    loaded = ActualBaseMaterial527Tests.loaded

    def test_snapshot_paths_preserve_digits_ids_decoder_and_complete_state(self):
        model, tokenizer, _ = self.loaded()
        reference = snapshot_path_tokenizer(self.root)
        expected = {'1': [23], '12': [23, 24], '123': [23, 24, 25],
                    '321': [25, 24, 23], 'alpha 123 beta': [3, 23, 24, 25, 4],
                    '<|im_start|>123<|im_end|>': [1, 23, 24, 25, 2]}
        for text, ids in expected.items():
            with self.subTest(text=text):
                self.assertEqual(tokenizer.encode(text, add_special_tokens=False), ids)
                self.assertEqual(reference.encode(text, add_special_tokens=False), ids)
        for text in ('1', '12', '123', '321'):
            self.assertEqual(tokenizer.decode(expected[text]), text)
            self.assertEqual(reference.decode(expected[text]), text)
        actual_state = base.decode(base._tokenizer_state(tokenizer))
        reference_state = base.decode(base._tokenizer_state(reference))
        actual_state.pop('initialization_options'); reference_state.pop('initialization_options')
        self.assertEqual(actual_state, reference_state)
        backend = json.loads(tokenizer.backend_tokenizer.to_str())
        self.assertEqual(backend['pre_tokenizer'], dict(type='Sequence', pretokenizers=[
            dict(type='Digits', individual_digits=True),
            dict(type='ByteLevel', add_prefix_space=False, trim_offsets=True, use_regex=True)]))
        self.assertEqual(backend['decoder'], dict(type='ByteLevel', add_prefix_space=True,
                                                trim_offsets=True, use_regex=True))
        self.assertIsNone(backend['model']['continuing_subword_prefix'])
        self.assertIsNone(backend['model']['end_of_word_suffix'])
        self.assertIsNone(backend['post_processor'])
        self.assertEqual(backend['version'], '1.0')
        self.assertIsNone(backend['padding'])
        self.assertIsNone(backend['truncation'])
        self.assertEqual(base.loaded_config(model, tokenizer, self.manifest), self.config)
        self.assertTrue(hasattr(model, '_trnm_base_material_527_v3'))
        self.assertFalse(hasattr(model, '_trnm_base_material_527_v2'))

    def test_unadapted_auto_path_rebuilds_and_changes_original_digit_semantics(self):
        from transformers import AutoTokenizer
        _, tokenizer, _ = self.loaded()
        unadapted = AutoTokenizer.from_pretrained(str(self.root), local_files_only=True,
            trust_remote_code=False, use_fast=True)
        unadapted.padding_side = 'left'
        original_backend = json.loads(tokenizer.backend_tokenizer.to_str())
        automatic_backend = json.loads(unadapted.backend_tokenizer.to_str())
        self.assertNotEqual(original_backend, automatic_backend)
        self.assertEqual(automatic_backend['pre_tokenizer'],
            dict(type='ByteLevel', add_prefix_space=False, trim_offsets=True, use_regex=True))
        self.assertEqual(automatic_backend['model']['continuing_subword_prefix'], '')
        self.assertEqual(automatic_backend['model']['end_of_word_suffix'], '')
        self.assertEqual(tokenizer.encode('123', add_special_tokens=False), [23, 24, 25])
        self.assertEqual(unadapted.encode('123', add_special_tokens=False), [27])
        self.assertNotEqual(base._tokenizer_state(tokenizer), base._tokenizer_state(unadapted))

    def test_original_wordlevel_gpt2_mixture_is_refused_before_loading(self):
        from tokenizers import Tokenizer, models, pre_tokenizers
        # Recreate the exact legacy tokenizer portion that caused the V2/V4
        # mismatch. The old failed source and its evidence remain immutable.
        vocabulary_map = {'<|endoftext|>': 0, '<|im_start|>': 1, '<|im_end|>': 2,
                          'alpha': 3, 'beta': 4, 'gamma': 5}
        vocabulary_map.update({f'fixture-{i}': i for i in range(6, 32)})
        backend = Tokenizer(models.WordLevel(vocabulary_map, unk_token='<|endoftext|>'))
        backend.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
        files = dict(self.material.files); files['tokenizer.json'] = backend.to_str().encode()
        material = base.BaseMaterial(self.material.manifest_raw, tuple(sorted(files.items())))
        with patch.object(base.original, 'tokenizer_from_material', side_effect=AssertionError('tokenizer constructor reached')), \
             patch.object(self.model_class, 'from_pretrained', side_effect=AssertionError('model constructor reached')), \
             patch('socket.socket.connect', side_effect=AssertionError('network reached')):
            with self.assertRaisesRegex(ValueError, 'TOKENIZER_SOURCE_PROFILE'):
                self.loaded(material)

    def test_backend_selector_changes_refuse_before_loading_and_resolution(self):
        import copy
        source = self.material.document('tokenizer.json')
        for mutation in ('drop-digits', 'digit-groups', 'decoder', 'normalizer',
                         'dropout', 'byte-fallback', 'prefix', 'post-processor'):
            backend = copy.deepcopy(source)
            if mutation == 'drop-digits': backend['pre_tokenizer'] = backend['pre_tokenizer']['pretokenizers'][1]
            elif mutation == 'digit-groups': backend['pre_tokenizer']['pretokenizers'][0]['individual_digits'] = False
            elif mutation == 'decoder': backend['decoder'] = None
            elif mutation == 'normalizer': backend['normalizer'] = {'type': 'Lowercase'}
            elif mutation == 'dropout': backend['model']['dropout'] = 0.1
            elif mutation == 'byte-fallback': backend['model']['byte_fallback'] = True
            elif mutation == 'prefix': backend['model']['continuing_subword_prefix'] = ''
            else: backend['post_processor'] = {'type': 'ByteLevel', 'trim_offsets': True}
            files = dict(self.material.files); files['tokenizer.json'] = base.canonical(backend)
            material = base.BaseMaterial(self.material.manifest_raw, tuple(sorted(files.items())))
            with self.subTest(mutation=mutation), \
                 patch.object(base.original, 'tokenizer_from_material', side_effect=AssertionError('tokenizer constructor reached')), \
                 patch.object(self.model_class, 'from_pretrained', side_effect=AssertionError('model constructor reached')), \
                 patch('socket.socket.connect', side_effect=AssertionError('network reached')):
                with self.assertRaisesRegex(ValueError, 'TOKENIZER_SOURCE_PROFILE'):
                    self.loaded(material)
        # Exercise a real constructed tokenizer, not only a source-JSON selector.
        # The loader must reject this changed processor before it restores the
        # known constructor's empty template to the original null processor.
        from tokenizers import processors
        normal = base.original.tokenizer_from_material
        def changed_processor(material):
            tokenizer = normal(material)
            tokenizer.backend_tokenizer.post_processor = processors.TemplateProcessing(
                single='$A <|im_end|>', special_tokens=[('<|im_end|>', 2)])
            return tokenizer
        with self.subTest(mutation='constructed-post-processor'), \
             patch.object(base.original, 'tokenizer_from_material', side_effect=changed_processor), \
             patch.object(self.model_class, 'from_pretrained', side_effect=AssertionError('model constructor reached')), \
             patch('socket.socket.connect', side_effect=AssertionError('network reached')):
            with self.assertRaisesRegex(ValueError, 'TOKENIZER_CONSTRUCTOR_POSTPROCESSOR'):
                self.loaded()


if __name__ == '__main__':
    unittest.main()
