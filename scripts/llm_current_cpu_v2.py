"""Explicit Transformers 5.10.2 tiny CPU compatibility profile.

This is a separate, bounded, untrained Llama control. It is not the historical
strict-v1 runtime, a full model release, or an execution/quality attestation.
Only the fixed configuration below and the checked 46-package environment are
supported. Existing historical loaders, guards and results remain unchanged.
"""
from dataclasses import dataclass
import hashlib
import importlib.metadata
from pathlib import Path
import platform
import sys

import llm_base_material as base


ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / 'config/pon/model-runtime-current-cpu-v2.json'
PROFILE_SHA256 = '77636148934eca90d2ac777314afc582aded37b4a28c09ded94eb62c1ce3f245'
BASE_HELPER_SHA256 = '10d4c21419dd297dcdee6bd128c7cc1fdc1d343e1a62017da61bc1787fde113b'
MODEL = 'trnm/tiny-llama-current-cpu-v2'
REVISION = 'untrained-fixture-v2'
MAX_ADAPTER_BYTES = 64 * 1024

# This full JSON schema is deliberately limited to the observed tiny fixture.
# Unknown keys, another family, scaling policy or untested dimensions refuse.
CONFIG = {
    '_name_or_path': '', 'architectures': None, 'attention_bias': False,
    'attention_dropout': 0.0, 'bos_token_id': 1, 'chunk_size_feed_forward': 0,
    'dtype': 'bfloat16', 'eos_token_id': 2, 'head_dim': 4, 'hidden_act': 'silu',
    'hidden_size': 8, 'id2label': {'0': 'LABEL_0', '1': 'LABEL_1'},
    'initializer_range': 0.02, 'intermediate_size': 16,
    'is_encoder_decoder': False, 'label2id': {'LABEL_0': 0, 'LABEL_1': 1},
    'max_position_embeddings': 128, 'mlp_bias': False, 'model_type': 'llama',
    'num_attention_heads': 2, 'num_hidden_layers': 1, 'num_key_value_heads': 1,
    'output_attentions': False, 'output_hidden_states': False,
    'pad_token_id': 2, 'pretraining_tp': 1, 'problem_type': None,
    'return_dict': True, 'rms_norm_eps': 1e-5,
    'rope_parameters': {'rope_theta': 100000, 'rope_type': 'default'},
    'tie_word_embeddings': True, 'transformers_version': '5.10.2',
    'use_cache': True, 'vocab_size': 32,
}


def require(condition, code):
    if not condition:
        raise ValueError(code)


def environment():
    """Check local profile/version identity; not installed-code attestation."""
    raw = PROFILE.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PROFILE_SHA256, 'CURRENT_V2_PROFILE')
    profile = base.decode(raw)
    lock = ROOT / profile['requirements']['path']
    require(hashlib.sha256(lock.read_bytes()).hexdigest() ==
            profile['requirements']['sha256'], 'CURRENT_V2_LOCK')
    require(hashlib.sha256(Path(base.__file__).read_bytes()).hexdigest() ==
            BASE_HELPER_SHA256, 'CURRENT_V2_BASE_HELPER')
    require(sys.implementation.name == 'cpython' and sys.version_info[:2] == (3, 12)
            and platform.system() == 'Linux' and platform.machine() == 'x86_64',
            'CURRENT_V2_PLATFORM')
    observed = {}
    for distribution in importlib.metadata.distributions():
        name = distribution.metadata['Name'].lower().replace('_', '-')
        require(name not in observed, 'CURRENT_V2_DUPLICATE_DISTRIBUTION')
        observed[name] = distribution.version
    require(observed == profile['packages'], 'CURRENT_V2_PACKAGE_CLOSURE')
    import torch
    require(torch.__version__ == '2.9.1+cpu' and torch.version.cuda is None,
            'CURRENT_V2_CPU_TORCH')
    return dict(schema=profile['schema'], profile_sha256=PROFILE_SHA256,
                requirements_sha256=profile['requirements']['sha256'],
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                base_helper_sha256=BASE_HELPER_SHA256, packages=observed,
                production_qualification=False, proof_of_execution=False)


def architecture(config):
    require(type(config) is dict and base.canonical(config) == base.canonical(CONFIG),
            'CURRENT_V2_CONFIG_SCHEMA')
    return dict(schema='trnm-tiny-llama-default-rope-current-v2', layers=1,
                hidden=8, intermediate=16, attention_heads=2, kv_heads=1,
                vocabulary=32, context=128, rope_type='default',
                rope_theta=100000, rms_epsilon=[1, 100000], tied_embeddings=True)


def tensor_shapes(config):
    architecture(config)
    shapes = {'model.embed_tokens.weight': [32, 8], 'model.norm.weight': [8]}
    prefix = 'model.layers.0.'
    shapes.update({prefix + name + '.weight': shape for name, shape in {
        'input_layernorm': [8], 'post_attention_layernorm': [8],
        'self_attn.q_proj': [8, 8], 'self_attn.k_proj': [4, 8],
        'self_attn.v_proj': [4, 8], 'self_attn.o_proj': [8, 8],
        'mlp.gate_proj': [16, 8], 'mlp.up_proj': [16, 8],
        'mlp.down_proj': [8, 16],
    }.items()})
    return shapes


def tokenizer_from_material(material):
    """Select the explicit generic fast backend; no auto class or file lookup."""
    from tokenizers import Tokenizer
    from transformers import PreTrainedTokenizerFast
    options = material.document('tokenizer_config.json')
    expected = dict(tokenizer_class='PreTrainedTokenizerFast',
                    bos_token='<|im_start|>', eos_token='<|im_end|>',
                    pad_token='<|im_end|>', unk_token='<|endoftext|>',
                    model_max_length=128, clean_up_tokenization_spaces=False,
                    padding_side='left', truncation_side='right')
    require(type(options) is dict and base.canonical(options) == base.canonical(expected),
            'CURRENT_V2_TOKENIZER_SCHEMA')
    options.pop('tokenizer_class')
    backend = Tokenizer.from_str(material.raw('tokenizer.json').decode('utf-8'))
    tokenizer = PreTrainedTokenizerFast(tokenizer_object=backend, **options)
    require(len(tokenizer) == 32 and tokenizer.encode('alpha beta gamma',
            add_special_tokens=False) == [3, 4, 5], 'CURRENT_V2_TOKENIZER_PROFILE')
    return tokenizer


def tokenizer_state(tokenizer):
    return base.canonical(dict(backend=base.decode(tokenizer.backend_tokenizer.to_str()),
        special_tokens=tokenizer.special_tokens_map, padding_side=tokenizer.padding_side,
        truncation_side=tokenizer.truncation_side, model_max_length=tokenizer.model_max_length,
        clean_up_tokenization_spaces=tokenizer.clean_up_tokenization_spaces))


@dataclass(frozen=True, slots=True)
class CurrentBinding:
    """Local readback only; it does not authenticate a remote execution."""
    profile_raw: bytes
    manifest_raw: bytes
    config_raw: bytes
    model_config_raw: bytes
    tokenizer_sha256: str


def load(directory, pins):
    profile = environment()
    import torch
    require(type(pins) is dict and set(pins) == {'config.json', 'generation_config.json',
            'model.safetensors', 'tokenizer.json', 'tokenizer_config.json'} and
            all(type(pin) is tuple and len(pin) == 2 and type(pin[0]) is int
                and 0 < pin[0] <= 1024 * 1024 for pin in pins.values()) and
            sum(pin[0] for pin in pins.values()) <= 1024 * 1024,
            'CURRENT_V2_MATERIAL_ROSTER')
    material = base.capture(directory, pins, MODEL, REVISION, pins['model.safetensors'][1])
    config = material.document('config.json')
    shapes = tensor_shapes(config)
    require(base.canonical(material.document('generation_config.json')) ==
            base.canonical(dict(bos_token_id=1, eos_token_id=2, pad_token_id=2)),
            'CURRENT_V2_GENERATION_SCHEMA')
    tokenizer = tokenizer_from_material(material)
    model, inventory = base.model_from_material(material, shapes, torch)
    require(set(dict(model.named_parameters())) == set(shapes) and
            all(parameter.dtype == torch.float32 and parameter.device.type == 'cpu'
                for parameter in model.parameters()), 'CURRENT_V2_LOADED_INVENTORY')
    require(model.model.embed_tokens.weight.data_ptr() == model.lm_head.weight.data_ptr(),
            'CURRENT_V2_TIED_EMBEDDINGS')
    model.eval()
    binding = CurrentBinding(base.canonical(profile), material.manifest_raw,
        material.raw('config.json'), base.canonical(model.config.to_dict()),
        hashlib.sha256(tokenizer_state(tokenizer)).hexdigest())
    model._trnm_current_cpu_v2 = binding
    tokenizer._trnm_current_cpu_v2 = binding
    return model, tokenizer, inventory, material.manifest()


def readback(model, tokenizer, manifest):
    binding = getattr(model, '_trnm_current_cpu_v2', None)
    require(type(binding) is CurrentBinding and
            getattr(tokenizer, '_trnm_current_cpu_v2', None) is binding,
            'CURRENT_V2_BINDING')
    require(base.canonical(environment()) == binding.profile_raw and
            base.decode(binding.manifest_raw) == manifest, 'CURRENT_V2_CONTEXT_CHANGED')
    require(base.canonical(model.config.to_dict()) == binding.model_config_raw and
            model.config._attn_implementation == 'eager', 'CURRENT_V2_CONFIG_CHANGED')
    require(hashlib.sha256(tokenizer_state(tokenizer)).hexdigest() == binding.tokenizer_sha256,
            'CURRENT_V2_TOKENIZER_CHANGED')
    config = base.decode(binding.config_raw)
    architecture(config)
    return config


def insert_adapter(model):
    environment()
    import torch
    from peft import LoraConfig, get_peft_model
    require(type(getattr(model, '_trnm_current_cpu_v2', None)) is CurrentBinding,
            'CURRENT_V2_BINDING')
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(17)
        wrapped = get_peft_model(model, LoraConfig(r=2, lora_alpha=2, lora_dropout=0.0,
            target_modules=['q_proj', 'v_proj'], bias='none', task_type='CAUSAL_LM'))
    require(all(parameter.requires_grad == ('.lora_' in name)
                for name, parameter in wrapped.named_parameters()), 'CURRENT_V2_TRAINABLE_SET')
    return wrapped


def adapter_parameters(model):
    parameters = {name: value for name, value in model.named_parameters() if '.lora_' in name}
    prefix = 'base_model.model.model.layers.0.self_attn.'
    expected = {prefix + name: shape for name, shape in {
        'q_proj.lora_A.default.weight': [2, 8], 'q_proj.lora_B.default.weight': [8, 2],
        'v_proj.lora_A.default.weight': [2, 8], 'v_proj.lora_B.default.weight': [4, 2],
    }.items()}
    require(set(parameters) == set(expected) and all(value.requires_grad and
            list(value.shape) == expected[name] for name, value in parameters.items()),
            'CURRENT_V2_ADAPTER_SET')
    return parameters


def copy_adapter_bytes(model, raw, expected_sha256):
    """Checked local FP32 factor copy; the caller supplies its content pin."""
    environment()
    import torch
    from safetensors.torch import load as load_tensors
    require(type(getattr(model, '_trnm_current_cpu_v2', None)) is CurrentBinding,
            'CURRENT_V2_BINDING')
    require(type(raw) is bytes and 0 < len(raw) <= MAX_ADAPTER_BYTES and
            hashlib.sha256(raw).hexdigest() == expected_sha256, 'CURRENT_V2_ADAPTER_HASH')
    parameters = adapter_parameters(model)
    tensors = load_tensors(raw)
    require(set(tensors) == set(parameters), 'CURRENT_V2_ADAPTER_SET')
    require(all(value.dtype == torch.float32 and value.device.type == 'cpu' and
                list(value.shape) == list(parameters[name].shape) and
                parameters[name].dtype == torch.float32 and
                parameters[name].device.type == 'cpu' and bool(torch.isfinite(value).all())
                for name, value in tensors.items()), 'CURRENT_V2_ADAPTER_PROFILE')
    with torch.no_grad():
        for name, value in tensors.items():
            parameters[name].copy_(value)
    require(all(torch.equal(parameters[name], value) for name, value in tensors.items()),
            'CURRENT_V2_ADAPTER_READBACK')
