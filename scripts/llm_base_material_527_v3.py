"""Explicit Transformers 5.27 CPU loader preserving the fixed tokenizer backend.

Retains the original immutable byte capture; does not patch the old runner,
campaign, ledger, or stored target-contract schema. New bindings are intentionally
unusable by the original loader. This is local object consistency, not admission,
independent custody, safe execution of arbitrary Python, or model qualification.
The 5.27 automatic GPT2 path rebuilds tokenization and drops the source Digits
pre-tokenizer. This new namespace binds the original byte semantics instead.
"""
from dataclasses import dataclass
import hashlib
import importlib.metadata
import math
import os
import platform
import sys

import llm_base_material as original
import llm_runtime_pilot as declarations

PROFILE = 'trnm-transformers527-cpu312-base-material-v3'
LOCK_SHA256 = 'b268444fae314544ac776aca7b0c84aaa8bb3be559aa69fe6c9fb04d586b9e3a'
VERSIONS = {'torch': '2.9.1+cpu', 'transformers': '5.27.0', 'peft': '0.22.0',
    'tokenizers': '0.23.3', 'safetensors': '0.8.0', 'huggingface-hub': '2.6.0',
    'filelock': '4.4.2', 'kernels': '0.19.1'}
CONFIG_KEYS = frozenset(('architectures attention_bias attention_dropout bos_token_id '
    'eos_token_id hidden_act hidden_size initializer_range intermediate_size is_llama_config '
    'max_position_embeddings mlp_bias model_type num_attention_heads num_hidden_layers '
    'num_key_value_heads pad_token_id pretraining_tp rms_norm_eps rope_interleaved '
    'rope_scaling rope_theta tie_word_embeddings torch_dtype transformers_version '
    'transformers.js_config use_cache vocab_size').split())
CONFIG_METADATA = frozenset(('architectures is_llama_config transformers_version '
    'transformers.js_config torch_dtype').split())
TOKENIZER_KEYS = frozenset(('add_prefix_space added_tokens_decoder additional_special_tokens '
    'bos_token chat_template clean_up_tokenization_spaces eos_token model_max_length pad_token '
    'tokenizer_class unk_token vocab_size add_bos_token add_eos_token padding_side truncation_side').split())
GENERATION_KEYS = frozenset(('_from_model_config bos_token_id eos_token_id pad_token_id '
    'transformers_version').split())
require = original.require
canonical = original.canonical
decode = original.decode
BaseMaterial = original.BaseMaterial
capture = original.capture


def runtime_guard():
    require(sys.implementation.name == 'cpython' and sys.version_info[:2] == (3, 12) and
            sys.byteorder == 'little' and platform.machine() in ('x86_64', 'aarch64'),
            'RUNTIME527_PLATFORM')
    require(os.environ.get('USE_HUB_KERNELS') == '0' and
            os.environ.get('HF_HUB_OFFLINE') == '1' and
            os.environ.get('TRANSFORMERS_OFFLINE') == '1', 'RUNTIME527_KERNEL_OFFLINE_POLICY')
    require({name: importlib.metadata.version(name) for name in VERSIONS} == VERSIONS,
            'RUNTIME527_PACKAGE_PROFILE')


def input_config(config):
    """Closed fields of this fixed Llama CPU family; metadata is explicit."""
    require(type(config) is dict and set(config) <= CONFIG_KEYS and
            config.get('model_type') == 'llama' and config.get('torch_dtype') == 'bfloat16' and
            config.get('tie_word_embeddings') is True and config.get('pretraining_tp') == 1 and
            type(config.get('use_cache')) is bool, 'RUNTIME527_CONFIG_INPUT')
    require(config.get('architectures', ['LlamaForCausalLM']) == ['LlamaForCausalLM'] and
            config.get('is_llama_config', True) is True, 'RUNTIME527_CONFIG_INPUT')
    if 'transformers.js_config' in config:
        require(config['transformers.js_config'] ==
            {'kv_cache_dtype': {'q4f16': 'float16', 'fp16': 'float16'}}, 'RUNTIME527_CONFIG_METADATA')
    if 'transformers_version' in config:
        require(type(config['transformers_version']) is str and
                0 < len(config['transformers_version']) <= 64, 'RUNTIME527_CONFIG_METADATA')
    architecture = declarations.architecture(config)
    declarations.contract_module().architecture_shapes(architecture)
    # The JavaScript-only export metadata and source serialization dtype do not
    # select a Torch implementation. They remain in the captured raw binding.
    return {key: value for key, value in config.items() if key not in CONFIG_METADATA}


def loaded_architecture(config):
    require(type(config) is dict, 'RUNTIME527_LOADED_CONFIG')
    rope = config.get('rope_parameters')
    require(type(rope) is dict and set(rope) == {'rope_type', 'rope_theta'} and
            rope['rope_type'] == 'default', 'RUNTIME527_ROPE_PROFILE')
    require(type(config.get('hidden_size')) is int and
            type(config.get('num_attention_heads')) is int and config['num_attention_heads'] > 0 and
            config.get('head_dim') == config['hidden_size'] // config['num_attention_heads'],
            'RUNTIME527_HEAD_DIM')
    require('rope_theta' not in config and 'rope_scaling' not in config,
            'RUNTIME527_DUPLICATE_ROPE')
    legacy = dict(config, rope_theta=rope['rope_theta'], rope_scaling=None)
    return declarations.architecture(legacy)


def _source_tokenizer_backend(material):
    """Closed backend of the fixed SmolLM2 revision, without automatic conversion."""
    backend = material.document('tokenizer.json')
    require(type(backend) is dict and set(backend) == {
        'version', 'truncation', 'padding', 'added_tokens', 'normalizer',
        'pre_tokenizer', 'post_processor', 'decoder', 'model'},
        'RUNTIME527_TOKENIZER_SOURCE_PROFILE')
    model = backend.get('model')
    require(type(model) is dict and type(model.get('vocab')) is dict and
            type(model.get('merges')) is list, 'RUNTIME527_TOKENIZER_SOURCE_PROFILE')
    model_options = {key: value for key, value in model.items() if key not in ('vocab', 'merges')}
    expected_model = dict(type='BPE', dropout=None, unk_token=None,
        continuing_subword_prefix=None, end_of_word_suffix=None,
        fuse_unk=False, byte_fallback=False, ignore_merges=False)
    expected_backend = dict(version='1.0', truncation=None, padding=None, normalizer=None,
        pre_tokenizer=dict(type='Sequence', pretokenizers=[
            dict(type='Digits', individual_digits=True),
            dict(type='ByteLevel', add_prefix_space=False, trim_offsets=True, use_regex=True)]),
        post_processor=None,
        decoder=dict(type='ByteLevel', add_prefix_space=True, trim_offsets=True, use_regex=True))
    actual_backend = {key: value for key, value in backend.items() if key not in ('model', 'added_tokens')}
    require(canonical(model_options) == canonical(expected_model) and
            canonical(actual_backend) == canonical(expected_backend) and
            type(backend['added_tokens']) is list, 'RUNTIME527_TOKENIZER_SOURCE_PROFILE')
    return backend


def tokenizer_from_material(material):
    runtime_guard()
    options = material.document('tokenizer_config.json')
    require(type(options) is dict and set(options) <= TOKENIZER_KEYS,
            'RUNTIME527_TOKENIZER_INPUT')
    require(options.get('add_bos_token', False) is False and
            options.get('add_eos_token', False) is False and
            options.get('add_prefix_space') is False and
            options.get('clean_up_tokenization_spaces') is False,
            'RUNTIME527_TOKENIZER_PROFILE')
    require(type(options.get('chat_template')) is str and
            0 < len(options['chat_template']) <= 16384, 'RUNTIME527_TOKENIZER_TEMPLATE')
    source_backend = _source_tokenizer_backend(material)
    tokenizer = original.tokenizer_from_material(material)
    from transformers import GPT2Tokenizer
    require(type(tokenizer) is GPT2Tokenizer, 'RUNTIME527_TOKENIZER_CLASS')
    actual_backend = decode(tokenizer.backend_tokenizer.to_str())
    require(set(actual_backend) == set(source_backend) and
            all(canonical(actual_backend[key]) == canonical(source_backend[key])
                for key in source_backend if key not in ('added_tokens', 'post_processor')),
            'RUNTIME527_TOKENIZER_SOURCE_SEMANTICS')
    # The fixed 5.27 constructor replaces a null source processor with this
    # exact empty template. Verify that known constructor effect before restoring
    # null; an altered processor must not be silently repaired into acceptance.
    empty_template = dict(type='TemplateProcessing',
        single=[dict(Sequence=dict(id='A', type_id=0))],
        pair=[dict(Sequence=dict(id='A', type_id=0)), dict(Sequence=dict(id='B', type_id=1))],
        special_tokens={})
    require(source_backend['post_processor'] is None and
            canonical(actual_backend['post_processor']) == canonical(empty_template),
            'RUNTIME527_TOKENIZER_CONSTRUCTOR_POSTPROCESSOR')
    tokenizer.backend_tokenizer.post_processor = None
    actual_backend = decode(tokenizer.backend_tokenizer.to_str())
    require(set(actual_backend) == set(source_backend) and
            all(canonical(actual_backend[key]) == canonical(source_backend[key])
                for key in source_backend if key != 'added_tokens'),
            'RUNTIME527_TOKENIZER_SOURCE_SEMANTICS')
    _tokenizer_state(tokenizer)
    return tokenizer


def _token_value(value):
    from tokenizers import AddedToken
    if type(value) is AddedToken:
        return dict(kind='AddedToken', content=value.content, lstrip=value.lstrip,
            rstrip=value.rstrip, single_word=value.single_word, normalized=value.normalized,
            special=value.special)
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is float:
        require(math.isfinite(value), 'RUNTIME527_TOKENIZER_STATE'); return value
    if type(value) in (list, tuple):
        return [_token_value(item) for item in value]
    if type(value) is dict:
        require(all(type(key) in (str, int) for key in value), 'RUNTIME527_TOKENIZER_STATE')
        # Preserve key types and reject neither side by string-key collision.
        return dict(mapping=sorted(
            [[type(key).__name__, str(key), _token_value(item)] for key, item in value.items()],
            key=lambda row: (row[0], row[1])))
    raise ValueError('RUNTIME527_TOKENIZER_STATE')


def _tokenizer_state(tokenizer):
    from transformers import GPT2Tokenizer
    require(type(tokenizer) is GPT2Tokenizer, 'RUNTIME527_TOKENIZER_CLASS')
    # Preserve Python AddedToken properties too: special_tokens_map in v5 only
    # includes named tokens, and the public extra-token view reduces them to str.
    return canonical(dict(profile=PROFILE,
        original_fields=decode(original._tokenizer_state(tokenizer)),
        named_token_objects=_token_value(tokenizer._special_tokens_map),
        extra_token_objects=_token_value(tokenizer._extra_special_tokens),
        extra_special_tokens=list(tokenizer.extra_special_tokens),
        extra_special_tokens_ids=list(tokenizer.extra_special_tokens_ids),
        all_special_tokens=list(tokenizer.all_special_tokens),
        all_special_ids=list(tokenizer.all_special_ids),
        added_tokens_decoder=_token_value(tokenizer.added_tokens_decoder),
        named_token_attributes=list(tokenizer.SPECIAL_TOKENS_ATTRIBUTES),
        model_input_names=list(tokenizer.model_input_names),
        pad_token_type_id=tokenizer.pad_token_type_id,
        add_eos_token=tokenizer.add_eos_token, split_special_tokens=tokenizer.split_special_tokens,
        backend_encode_special_tokens=tokenizer.backend_tokenizer.encode_special_tokens,
        initialization_options=_token_value(tokenizer.init_kwargs)))


def _module_types(torch):
    from transformers.models.llama import modeling_llama as llama
    from transformers.activations import ACT2FN
    return {llama.LlamaForCausalLM, llama.LlamaModel, llama.LlamaDecoderLayer,
        llama.LlamaAttention, llama.LlamaMLP, llama.LlamaRMSNorm, llama.LlamaRotaryEmbedding,
        torch.nn.Embedding, torch.nn.Linear, torch.nn.ModuleList, type(ACT2FN['silu'])}


def _default_module_call(module):
    # torch.nn.Module.__call__ reaches these through the instance. The same
    # forward function rebound to another instance is also a different route.
    require(not any(name in module.__dict__ for name in
        ('_call_impl', '_wrapped_call_impl', '_slow_forward', '__call__')),
        'RUNTIME527_MODULE_CALL_SHADOW')
    forward = module.forward
    require(getattr(forward, '__self__', None) is module and
        getattr(forward, '__func__', None) is type(module).forward,
        'RUNTIME527_MODULE_FORWARD_SELF')
    require(not any(getattr(module, key, None) for key in
        ('_forward_hooks', '_forward_pre_hooks', '_backward_hooks', '_backward_pre_hooks')) and
        getattr(module, '_compiled_call_impl', None) is None, 'RUNTIME527_MODULE_HOOKS')
    return dict(forward_identity=id(forward.__func__), forward_self_identity=id(forward.__self__),
        call_identity=id(type(module).__call__), call_impl_identity=id(type(module)._call_impl),
        slow_forward_identity=id(type(module)._slow_forward))


def _rotary_wrapper(wrapper, expected_type, torch):
    require(type(wrapper) is expected_type and
        type(wrapper).__module__ == 'transformers.models.llama.modeling_llama' and
        type(wrapper).__qualname__ == '_create_func_module.<locals>.Func' and
        wrapper.kernel_layer_name == 'rotary_pos_emb', 'RUNTIME527_KERNEL_WRAPPER_CLASS')
    require('_kernel_repo' not in wrapper.__dict__ and '_kernel_funcs' not in wrapper.__dict__ and
        not wrapper._modules and not wrapper._parameters and not wrapper._buffers and
        type(wrapper).__call__ is torch.nn.Module.__call__, 'RUNTIME527_KERNEL_WRAPPER_STATE')
    calls = _default_module_call(wrapper)
    return dict(identity=id(wrapper), class_identity=id(type(wrapper)),
        implementation=type(wrapper).__module__+'.'+type(wrapper).__qualname__,
        training=wrapper.training, kernel_layer_name=wrapper.kernel_layer_name, calls=calls)


def _hidden_rotary_functions(module, global_wrapper, torch):
    from transformers.models.llama import modeling_llama as llama
    if type(module) is not llama.LlamaAttention:
        require('_kernel_funcs' not in module.__dict__, 'RUNTIME527_KERNEL_HIDDEN_ROSTER')
        return None
    # kernels 0.19.1's decorator falls back to kernel_layer_name because the
    # Func instance has no __name__. The fixed Llama declaration is rotary_pos_emb.
    hidden = module.__dict__.get('_kernel_funcs')
    require(type(hidden) is dict and set(hidden) == {'rotary_pos_emb'},
        'RUNTIME527_KERNEL_HIDDEN_ROSTER')
    wrapper = hidden['rotary_pos_emb']
    require(wrapper is not global_wrapper, 'RUNTIME527_KERNEL_PRIVATE_WRAPPER')
    return dict(mapping_identity=id(hidden), key='rotary_pos_emb',
        wrapper=_rotary_wrapper(wrapper, type(global_wrapper), torch))


def _runtime_objects(model, torch):
    """Exact local module identities/behavior and all parameter/buffer bytes."""
    from transformers import LlamaForCausalLM
    require(type(model) is LlamaForCausalLM and model.use_kernels is False and
            model.config._attn_implementation == 'eager', 'RUNTIME527_OBJECT_PROFILE')
    from transformers.models.llama import modeling_llama as llama
    global_wrapper = llama.apply_rotary_pos_emb
    global_rotary = _rotary_wrapper(global_wrapper, type(global_wrapper), torch)
    allowed = _module_types(torch)
    scalar_names = ('variance_epsilon', 'head_dim', 'scaling', 'num_key_value_groups',
        'attention_dropout', 'is_causal', 'hidden_size', 'intermediate_size', 'layer_idx',
        'padding_idx', 'vocab_size', 'rope_type', 'attention_scaling',
        'max_seq_len_cached', 'original_max_seq_len')
    modules = []
    for name, module in model.named_modules():
        require(type(module) in allowed and getattr(module, 'use_kernels', False) is False,
                'RUNTIME527_MODULE_IMPLEMENTATION')
        require(not hasattr(module, 'config') or module.config is model.config,
                'RUNTIME527_MODULE_CONFIG')
        require('_kernel_repo' not in module.__dict__, 'RUNTIME527_MODULE_KERNEL_REPO')
        calls = _default_module_call(module)
        hidden = _hidden_rotary_functions(module, global_wrapper, torch)
        values = {}
        for key in scalar_names:
            if hasattr(module, key):
                value = getattr(module, key)
                require(value is None or type(value) in (str, bool, int, float), 'RUNTIME527_MODULE_STATE')
                require(type(value) is not float or math.isfinite(value), 'RUNTIME527_MODULE_STATE')
                values[key] = value
        modules.append(dict(name=name, implementation=type(module).__module__+'.'+type(module).__qualname__,
            identity=id(module), calls=calls, hidden_kernel_functions=hidden,
            training=module.training, scalars=values))
    tensors = []
    for kind, values in [('parameter', model.named_parameters()), ('buffer', model.named_buffers())]:
        for name, tensor in values:
            require(tensor.device.type == 'cpu' and tensor.is_contiguous(), 'RUNTIME527_TENSOR_OBJECT')
            data = tensor.detach().reshape(-1).view(torch.uint8)
            digest = hashlib.sha256()
            for start in range(0, data.numel(), 4*1024*1024):
                digest.update(data[start:start+4*1024*1024].numpy().tobytes())
            tensors.append(dict(kind=kind, name=name, identity=id(tensor), shape=list(tensor.shape),
                dtype=str(tensor.dtype), requires_grad=tensor.requires_grad, sha256=digest.hexdigest()))
    require(model.lm_head.weight.data_ptr() == model.model.embed_tokens.weight.data_ptr(),
            'RUNTIME527_TIED_EMBEDDINGS')
    return canonical(dict(modules=modules, tensors=tensors, global_rotary=global_rotary,
        generation_config=model.generation_config.to_dict()))


def model_from_material(material, shapes, torch):
    runtime_guard()
    require(torch.version.cuda is None and torch.version.hip is None, 'RUNTIME527_CPU_WHEEL')
    from safetensors.torch import load
    from transformers import GenerationConfig, LlamaConfig, LlamaForCausalLM
    raw_config = material.document('config.json')
    constructor_config = input_config(raw_config)
    expected = declarations.contract_module().architecture_shapes(declarations.architecture(raw_config))
    require(shapes == expected, 'RUNTIME527_SHAPE_DECLARATION')
    generation = material.document('generation_config.json')
    require(type(generation) is dict and set(generation) <= GENERATION_KEYS and
            all(generation.get(key) == raw_config[key] for key in
                ('bos_token_id', 'eos_token_id', 'pad_token_id')), 'RUNTIME527_GENERATION_CONFIG')
    tensors = load(material.raw('model.safetensors'))
    require(set(tensors) == set(shapes) and all(list(tensors[name].shape) == shape and
            tensors[name].dtype == torch.bfloat16 and tensors[name].device.type == 'cpu'
            for name, shape in shapes.items()), 'RUNTIME_BF16_INVENTORY')
    require(all(bool(torch.isfinite(tensor).all().item()) for tensor in tensors.values()),
            'RUNTIME_BASE_NONFINITE')
    model, information = LlamaForCausalLM.from_pretrained(None,
        config=LlamaConfig.from_dict(constructor_config),
        generation_config=GenerationConfig.from_dict(generation),
        state_dict=dict(tensors), local_files_only=True, trust_remote_code=False, use_safetensors=True,
        dtype=torch.float32, attn_implementation='eager', use_kernels=False, kernel_config=None,
        output_loading_info=True)
    require(set(information) == {'missing_keys', 'unexpected_keys', 'mismatched_keys', 'error_msgs'} and
            all(not value for value in information.values()), 'RUNTIME_BASE_LOADING_INCOMPLETE')
    require(loaded_architecture(model.config.to_dict()) == declarations.architecture(raw_config),
            'RUNTIME527_BASE_CONFIG_BINDING')
    actual = dict(model.named_parameters())
    require(set(actual) == set(tensors) and all(actual[name].device.type == 'cpu' and
            actual[name].dtype == torch.float32 and torch.equal(actual[name].detach(), tensor.float())
            for name, tensor in tensors.items()), 'RUNTIME527_LOADED_TENSOR_BYTES')
    _runtime_objects(model, torch)
    inventory = {name: dict(shape=list(tensor.shape), dtype='BF16') for name, tensor in tensors.items()}
    return model, inventory


@dataclass(frozen=True, slots=True)
class Loaded527V3Binding:
    profile: str
    lock_sha256: str
    manifest_raw: bytes
    config_raw: bytes
    model_config_raw: bytes
    tokenizer_state_sha256: str
    runtime_object_sha256: str


def bind_loaded(material, model, tokenizer):
    runtime_guard()
    import torch
    require(loaded_architecture(model.config.to_dict()) ==
            declarations.architecture(material.document('config.json')), 'RUNTIME527_BASE_CONFIG_BINDING')
    binding = Loaded527V3Binding(PROFILE, LOCK_SHA256, material.manifest_raw, material.raw('config.json'),
        canonical(model.config.to_dict()), hashlib.sha256(_tokenizer_state(tokenizer)).hexdigest(),
        hashlib.sha256(_runtime_objects(model, torch)).hexdigest())
    model._trnm_base_material_527_v3 = binding
    tokenizer._trnm_base_material_527_v3 = binding


def loaded_config(model, tokenizer, manifest):
    runtime_guard()
    import torch
    binding = getattr(model, '_trnm_base_material_527_v3', None)
    require(type(binding) is Loaded527V3Binding and binding.profile == PROFILE and
            binding.lock_sha256 == LOCK_SHA256 and
            getattr(tokenizer, '_trnm_base_material_527_v3', None) is binding, 'RUNTIME527_BASE_LOAD_BINDING')
    require(decode(binding.manifest_raw) == manifest, 'RUNTIME_BASE_MANIFEST_BINDING')
    require(canonical(model.config.to_dict()) == binding.model_config_raw and
            model.config._attn_implementation == 'eager', 'RUNTIME_BASE_CONFIG_CHANGED')
    require(hashlib.sha256(_tokenizer_state(tokenizer)).hexdigest() == binding.tokenizer_state_sha256,
            'RUNTIME_BASE_TOKENIZER_CHANGED')
    require(hashlib.sha256(_runtime_objects(model, torch)).hexdigest() == binding.runtime_object_sha256,
            'RUNTIME527_BASE_OBJECT_CHANGED')
    return decode(binding.config_raw)


def make_contract(model, tokenizer, shapes, materials, manifest, plan):
    """Reuse declarative target math only; never starts the old campaign."""
    config = loaded_config(model, tokenizer, manifest)
    require(loaded_architecture(model.config.to_dict()) == declarations.architecture(config),
            'RUNTIME527_BASE_CONFIG_BINDING')
    index = {name: declarations.tensor_descriptor(tensor)
             for name, tensor in declarations.backbone_tensors(model, shapes).items()}
    return declarations.contract_from_inventory(index, tokenizer.chat_template, config, manifest, plan)
