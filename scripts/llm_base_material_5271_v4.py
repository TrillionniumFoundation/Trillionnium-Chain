"""Current Transformers 5.27.1 CPU loader preserving the fixed tokenizer backend.

Uses the original immutable byte capture and an explicit current CPU pilot
profile. Historical sources and intents retain their original identities. The
new binding is unusable by the original loader. This is object consistency, not admission,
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
from pathlib import Path
import stat
import sys

import llm_base_material as original
import llm_runtime_pilot as declarations

PROFILE = 'trnm-transformers5271-cpu312-base-material-v4'
LOCK_SHA256 = '3e7f59a92640308182beca806b0ae5ee7bc6c6bc9dd0fbe33bd1e7a40d9e3453'
LOCK_RELATIVE = 'scripts/ci/model-runtime-5271-cpu-requirements.txt'
ACTIVE_LOCK_RELATIVE = 'scripts/ci/model-runtime-cpu-requirements.txt'
VERSIONS = {'torch': '2.9.1+cpu', 'transformers': '5.27.1', 'peft': '0.22.0',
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


def _checked_lock(relative):
    path = Path(__file__).resolve().parents[1] / relative
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= 65536,
                'RUNTIME5271_LOCK_FILE')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(65537)
        after = os.fstat(fd)
        require(len(raw) == before.st_size and
                (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                'RUNTIME5271_LOCK_FILE')
        return hashlib.sha256(raw).hexdigest()
    finally:
        os.close(fd)


def source_profile():
    """Data-only profile; importing it never imports optional model packages."""
    require(len(LOCK_SHA256) == 64 and all(c in '0123456789abcdef' for c in LOCK_SHA256),
            'RUNTIME5271_DEPENDENCY_CLOSURE_PENDING')
    require(_checked_lock(LOCK_RELATIVE) == LOCK_SHA256 and
            _checked_lock(ACTIVE_LOCK_RELATIVE) == LOCK_SHA256, 'RUNTIME5271_LOCK_CHANGED')
    return dict(schema='trnm-model-runtime-source-profile-v4', profile=PROFILE,
                lock_sha256=LOCK_SHA256, source_sha256=declarations.file_sha(__file__),
                versions=dict(VERSIONS))


def runtime_guard():
    source_profile()
    require(sys.implementation.name == 'cpython' and sys.version_info[:2] == (3, 12) and
            sys.byteorder == 'little' and platform.machine() in ('x86_64', 'aarch64'),
            'RUNTIME5271_PLATFORM')
    require(os.environ.get('USE_HUB_KERNELS') == '0' and
            os.environ.get('HF_HUB_OFFLINE') == '1' and
            os.environ.get('TRANSFORMERS_OFFLINE') == '1', 'RUNTIME5271_KERNEL_OFFLINE_POLICY')
    require({name: importlib.metadata.version(name) for name in VERSIONS} == VERSIONS,
            'RUNTIME5271_PACKAGE_PROFILE')


def architecture_shapes(architecture):
    """Exact dense, tied Llama inventory; no model execution or admission."""
    require(type(architecture) is dict and architecture.get('schema') ==
            'pon-decoder-rms-rope-gqa-swiglu-v1', 'RUNTIME5271_ARCHITECTURE')
    names = ('layers', 'hidden', 'intermediate', 'attention_heads', 'kv_heads', 'vocabulary')
    require(all(type(architecture.get(name)) is int and architecture[name] > 0 for name in names),
            'RUNTIME5271_ARCHITECTURE')
    layers, hidden, intermediate, heads, kv_heads, vocabulary = (architecture[n] for n in names)
    require(layers <= 96 and hidden % heads == 0 and heads % kv_heads == 0 and
            architecture.get('tied_embeddings') is True and architecture.get('bias') is False,
            'RUNTIME5271_ARCHITECTURE')
    kv = kv_heads * (hidden // heads)
    result = {'model.embed_tokens.weight': [vocabulary, hidden], 'model.norm.weight': [hidden]}
    for layer in range(layers):
        prefix = 'model.layers.' + str(layer)
        for name, shape in {
            'self_attn.q_proj.weight': [hidden, hidden],
            'self_attn.k_proj.weight': [kv, hidden],
            'self_attn.v_proj.weight': [kv, hidden],
            'self_attn.o_proj.weight': [hidden, hidden],
            'mlp.gate_proj.weight': [intermediate, hidden],
            'mlp.up_proj.weight': [intermediate, hidden],
            'mlp.down_proj.weight': [hidden, intermediate],
            'input_layernorm.weight': [hidden],
            'post_attention_layernorm.weight': [hidden],
        }.items():
            result[prefix + '.' + name] = shape
    require(sum(math.prod(shape) * 2 for shape in result.values()) <= original.MAX_MATERIAL_BYTES,
            'RUNTIME5271_ARCHITECTURE_BOUND')
    return result


def input_config(config):
    """Closed fields of this fixed Llama CPU family; metadata is explicit."""
    require(type(config) is dict and set(config) <= CONFIG_KEYS and
            config.get('model_type') == 'llama' and config.get('torch_dtype') == 'bfloat16' and
            config.get('tie_word_embeddings') is True and config.get('pretraining_tp') == 1 and
            type(config.get('use_cache')) is bool, 'RUNTIME5271_CONFIG_INPUT')
    require(config.get('architectures', ['LlamaForCausalLM']) == ['LlamaForCausalLM'] and
            config.get('is_llama_config', True) is True, 'RUNTIME5271_CONFIG_INPUT')
    if 'transformers.js_config' in config:
        require(config['transformers.js_config'] ==
            {'kv_cache_dtype': {'q4f16': 'float16', 'fp16': 'float16'}}, 'RUNTIME5271_CONFIG_METADATA')
    if 'transformers_version' in config:
        require(type(config['transformers_version']) is str and
                0 < len(config['transformers_version']) <= 64, 'RUNTIME5271_CONFIG_METADATA')
    architecture = declarations.architecture(config)
    architecture_shapes(architecture)
    # The JavaScript-only export metadata and source serialization dtype do not
    # select a Torch implementation. They remain in the captured raw binding.
    return {key: value for key, value in config.items() if key not in CONFIG_METADATA}


def loaded_architecture(config):
    require(type(config) is dict, 'RUNTIME5271_LOADED_CONFIG')
    rope = config.get('rope_parameters')
    require(type(rope) is dict and set(rope) == {'rope_type', 'rope_theta'} and
            rope['rope_type'] == 'default', 'RUNTIME5271_ROPE_PROFILE')
    require(type(config.get('hidden_size')) is int and
            type(config.get('num_attention_heads')) is int and config['num_attention_heads'] > 0 and
            config.get('head_dim') == config['hidden_size'] // config['num_attention_heads'],
            'RUNTIME5271_HEAD_DIM')
    require('rope_theta' not in config and 'rope_scaling' not in config,
            'RUNTIME5271_DUPLICATE_ROPE')
    legacy = dict(config, rope_theta=rope['rope_theta'], rope_scaling=None)
    return declarations.architecture(legacy)


def _source_tokenizer_backend(material):
    """Closed backend of the fixed SmolLM2 revision, without automatic conversion."""
    backend = material.document('tokenizer.json')
    require(type(backend) is dict and set(backend) == {
        'version', 'truncation', 'padding', 'added_tokens', 'normalizer',
        'pre_tokenizer', 'post_processor', 'decoder', 'model'},
        'RUNTIME5271_TOKENIZER_SOURCE_PROFILE')
    model = backend.get('model')
    require(type(model) is dict and type(model.get('vocab')) is dict and
            type(model.get('merges')) is list, 'RUNTIME5271_TOKENIZER_SOURCE_PROFILE')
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
            type(backend['added_tokens']) is list, 'RUNTIME5271_TOKENIZER_SOURCE_PROFILE')
    # The pinned public file stores legacy "left right" merge rows; tokenizers
    # 0.23 serializes the same ordered ranks as two-string arrays. Normalize only
    # that representation for comparison. Captured bytes and snapshot hashes
    # remain unchanged; no row is trimmed, discarded, reordered or deduplicated.
    merges = []
    for row in model['merges']:
        pair = row.split(' ') if type(row) is str else row
        require(type(pair) is list and len(pair) == 2 and
                all(type(piece) is str and piece for piece in pair),
                'RUNTIME5271_TOKENIZER_SOURCE_MERGES')
        merges.append(pair)
    return dict(backend, model=dict(model, merges=merges))


def tokenizer_from_material(material):
    runtime_guard()
    options = material.document('tokenizer_config.json')
    require(type(options) is dict and set(options) <= TOKENIZER_KEYS,
            'RUNTIME5271_TOKENIZER_INPUT')
    require(options.get('add_bos_token', False) is False and
            options.get('add_eos_token', False) is False and
            options.get('add_prefix_space') is False and
            options.get('clean_up_tokenization_spaces') is False,
            'RUNTIME5271_TOKENIZER_PROFILE')
    require(type(options.get('chat_template')) is str and
            0 < len(options['chat_template']) <= 16384, 'RUNTIME5271_TOKENIZER_TEMPLATE')
    source_backend = _source_tokenizer_backend(material)
    tokenizer = original.tokenizer_from_material(material)
    from transformers import GPT2Tokenizer
    require(type(tokenizer) is GPT2Tokenizer, 'RUNTIME5271_TOKENIZER_CLASS')
    actual_backend = decode(tokenizer.backend_tokenizer.to_str())
    require(set(actual_backend) == set(source_backend) and
            all(canonical(actual_backend[key]) == canonical(source_backend[key])
                for key in source_backend if key not in ('added_tokens', 'post_processor')),
            'RUNTIME5271_TOKENIZER_SOURCE_SEMANTICS')
    # The fixed 5.27 constructor replaces a null source processor with this
    # exact empty template. Verify that known constructor effect before restoring
    # null; an altered processor must not be silently repaired into acceptance.
    empty_template = dict(type='TemplateProcessing',
        single=[dict(Sequence=dict(id='A', type_id=0))],
        pair=[dict(Sequence=dict(id='A', type_id=0)), dict(Sequence=dict(id='B', type_id=1))],
        special_tokens={})
    require(source_backend['post_processor'] is None and
            canonical(actual_backend['post_processor']) == canonical(empty_template),
            'RUNTIME5271_TOKENIZER_CONSTRUCTOR_POSTPROCESSOR')
    tokenizer.backend_tokenizer.post_processor = None
    actual_backend = decode(tokenizer.backend_tokenizer.to_str())
    require(set(actual_backend) == set(source_backend) and
            all(canonical(actual_backend[key]) == canonical(source_backend[key])
                for key in source_backend if key != 'added_tokens'),
            'RUNTIME5271_TOKENIZER_SOURCE_SEMANTICS')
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
        require(math.isfinite(value), 'RUNTIME5271_TOKENIZER_STATE'); return value
    if type(value) in (list, tuple):
        return [_token_value(item) for item in value]
    if type(value) is dict:
        require(all(type(key) in (str, int) for key in value), 'RUNTIME5271_TOKENIZER_STATE')
        # Preserve key types and reject neither side by string-key collision.
        return dict(mapping=sorted(
            [[type(key).__name__, str(key), _token_value(item)] for key, item in value.items()],
            key=lambda row: (row[0], row[1])))
    raise ValueError('RUNTIME5271_TOKENIZER_STATE')


def _tokenizer_state(tokenizer):
    from transformers import GPT2Tokenizer
    require(type(tokenizer) is GPT2Tokenizer, 'RUNTIME5271_TOKENIZER_CLASS')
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
        'RUNTIME5271_MODULE_CALL_SHADOW')
    forward = module.forward
    require(getattr(forward, '__self__', None) is module and
        getattr(forward, '__func__', None) is type(module).forward,
        'RUNTIME5271_MODULE_FORWARD_SELF')
    require(not any(getattr(module, key, None) for key in
        ('_forward_hooks', '_forward_pre_hooks', '_backward_hooks', '_backward_pre_hooks')) and
        getattr(module, '_compiled_call_impl', None) is None, 'RUNTIME5271_MODULE_HOOKS')
    return dict(forward_identity=id(forward.__func__), forward_self_identity=id(forward.__self__),
        call_identity=id(type(module).__call__), call_impl_identity=id(type(module)._call_impl),
        slow_forward_identity=id(type(module)._slow_forward))


def _rotary_wrapper(wrapper, expected_type, torch):
    require(type(wrapper) is expected_type and
        type(wrapper).__module__ == 'transformers.models.llama.modeling_llama' and
        type(wrapper).__qualname__ == '_create_func_module.<locals>.Func' and
        wrapper.kernel_layer_name == 'rotary_pos_emb', 'RUNTIME5271_KERNEL_WRAPPER_CLASS')
    require('_kernel_repo' not in wrapper.__dict__ and '_kernel_funcs' not in wrapper.__dict__ and
        not wrapper._modules and not wrapper._parameters and not wrapper._buffers and
        type(wrapper).__call__ is torch.nn.Module.__call__, 'RUNTIME5271_KERNEL_WRAPPER_STATE')
    calls = _default_module_call(wrapper)
    return dict(identity=id(wrapper), class_identity=id(type(wrapper)),
        implementation=type(wrapper).__module__+'.'+type(wrapper).__qualname__,
        training=wrapper.training, kernel_layer_name=wrapper.kernel_layer_name, calls=calls)


def _hidden_rotary_functions(module, global_wrapper, torch):
    from transformers.models.llama import modeling_llama as llama
    if type(module) is not llama.LlamaAttention:
        require('_kernel_funcs' not in module.__dict__, 'RUNTIME5271_KERNEL_HIDDEN_ROSTER')
        return None
    # kernels 0.19.1's decorator falls back to kernel_layer_name because the
    # Func instance has no __name__. The fixed Llama declaration is rotary_pos_emb.
    hidden = module.__dict__.get('_kernel_funcs')
    require(type(hidden) is dict and set(hidden) == {'rotary_pos_emb'},
        'RUNTIME5271_KERNEL_HIDDEN_ROSTER')
    wrapper = hidden['rotary_pos_emb']
    require(wrapper is not global_wrapper, 'RUNTIME5271_KERNEL_PRIVATE_WRAPPER')
    return dict(mapping_identity=id(hidden), key='rotary_pos_emb',
        wrapper=_rotary_wrapper(wrapper, type(global_wrapper), torch))


def _runtime_objects(model, torch):
    """Exact local module identities/behavior and all parameter/buffer bytes."""
    from transformers import LlamaForCausalLM
    require(type(model) is LlamaForCausalLM and model.use_kernels is False and
            model.config._attn_implementation == 'eager', 'RUNTIME5271_OBJECT_PROFILE')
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
                'RUNTIME5271_MODULE_IMPLEMENTATION')
        require(not hasattr(module, 'config') or module.config is model.config,
                'RUNTIME5271_MODULE_CONFIG')
        require('_kernel_repo' not in module.__dict__, 'RUNTIME5271_MODULE_KERNEL_REPO')
        calls = _default_module_call(module)
        hidden = _hidden_rotary_functions(module, global_wrapper, torch)
        values = {}
        for key in scalar_names:
            if hasattr(module, key):
                value = getattr(module, key)
                require(value is None or type(value) in (str, bool, int, float), 'RUNTIME5271_MODULE_STATE')
                require(type(value) is not float or math.isfinite(value), 'RUNTIME5271_MODULE_STATE')
                values[key] = value
        modules.append(dict(name=name, implementation=type(module).__module__+'.'+type(module).__qualname__,
            identity=id(module), calls=calls, hidden_kernel_functions=hidden,
            training=module.training, scalars=values))
    tensors = []
    for kind, values in [('parameter', model.named_parameters()), ('buffer', model.named_buffers())]:
        for name, tensor in values:
            require(tensor.device.type == 'cpu' and tensor.is_contiguous(), 'RUNTIME5271_TENSOR_OBJECT')
            data = tensor.detach().reshape(-1).view(torch.uint8)
            digest = hashlib.sha256()
            for start in range(0, data.numel(), 4*1024*1024):
                digest.update(data[start:start+4*1024*1024].numpy().tobytes())
            tensors.append(dict(kind=kind, name=name, identity=id(tensor), shape=list(tensor.shape),
                dtype=str(tensor.dtype), requires_grad=tensor.requires_grad, sha256=digest.hexdigest()))
    require(model.lm_head.weight.data_ptr() == model.model.embed_tokens.weight.data_ptr(),
            'RUNTIME5271_TIED_EMBEDDINGS')
    return canonical(dict(modules=modules, tensors=tensors, global_rotary=global_rotary,
        generation_config=model.generation_config.to_dict()))


def model_from_material(material, shapes, torch):
    runtime_guard()
    require(torch.version.cuda is None and torch.version.hip is None, 'RUNTIME5271_CPU_WHEEL')
    from safetensors.torch import load
    from transformers import GenerationConfig, LlamaConfig, LlamaForCausalLM
    raw_config = material.document('config.json')
    constructor_config = input_config(raw_config)
    expected = architecture_shapes(declarations.architecture(raw_config))
    require(shapes == expected, 'RUNTIME5271_SHAPE_DECLARATION')
    generation = material.document('generation_config.json')
    require(type(generation) is dict and set(generation) <= GENERATION_KEYS and
            all(generation.get(key) == raw_config[key] for key in
                ('bos_token_id', 'eos_token_id', 'pad_token_id')), 'RUNTIME5271_GENERATION_CONFIG')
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
            'RUNTIME5271_BASE_CONFIG_BINDING')
    actual = dict(model.named_parameters())
    require(set(actual) == set(tensors) and all(actual[name].device.type == 'cpu' and
            actual[name].dtype == torch.float32 and torch.equal(actual[name].detach(), tensor.float())
            for name, tensor in tensors.items()), 'RUNTIME5271_LOADED_TENSOR_BYTES')
    _runtime_objects(model, torch)
    inventory = {name: dict(shape=list(tensor.shape), dtype='BF16') for name, tensor in tensors.items()}
    return model, inventory


@dataclass(frozen=True, slots=True)
class Loaded5271V4Binding:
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
            declarations.architecture(material.document('config.json')), 'RUNTIME5271_BASE_CONFIG_BINDING')
    binding = Loaded5271V4Binding(PROFILE, LOCK_SHA256, material.manifest_raw, material.raw('config.json'),
        canonical(model.config.to_dict()), hashlib.sha256(_tokenizer_state(tokenizer)).hexdigest(),
        hashlib.sha256(_runtime_objects(model, torch)).hexdigest())
    model._trnm_base_material_5271_v4 = binding
    tokenizer._trnm_base_material_5271_v4 = binding


def loaded_config(model, tokenizer, manifest):
    runtime_guard()
    import torch
    binding = getattr(model, '_trnm_base_material_5271_v4', None)
    require(type(binding) is Loaded5271V4Binding and binding.profile == PROFILE and
            binding.lock_sha256 == LOCK_SHA256 and
            getattr(tokenizer, '_trnm_base_material_5271_v4', None) is binding, 'RUNTIME5271_BASE_LOAD_BINDING')
    require(decode(binding.manifest_raw) == manifest, 'RUNTIME_BASE_MANIFEST_BINDING')
    require(canonical(model.config.to_dict()) == binding.model_config_raw and
            model.config._attn_implementation == 'eager', 'RUNTIME_BASE_CONFIG_CHANGED')
    require(hashlib.sha256(_tokenizer_state(tokenizer)).hexdigest() == binding.tokenizer_state_sha256,
            'RUNTIME_BASE_TOKENIZER_CHANGED')
    require(hashlib.sha256(_runtime_objects(model, torch)).hexdigest() == binding.runtime_object_sha256,
            'RUNTIME5271_BASE_OBJECT_CHANGED')
    return decode(binding.config_raw)


def readback_inventory(model, tokenizer, shapes, manifest):
    """Read bound real objects before any model contract is serialized."""
    config = loaded_config(model, tokenizer, manifest)
    require(loaded_architecture(model.config.to_dict()) == declarations.architecture(config),
            'RUNTIME5271_BASE_CONFIG_BINDING')
    index = {name: declarations.tensor_descriptor(tensor)
             for name, tensor in declarations.backbone_tensors(model, shapes).items()}
    require(set(index) == set(shapes), 'RUNTIME5271_READBACK_INVENTORY')
    return config, index


def make_contract(model, tokenizer, shapes, materials, manifest, plan):
    config, index = readback_inventory(model, tokenizer, shapes, manifest)
    return declarations.contract_from_inventory(index, tokenizer.chat_template, config, manifest, plan)
