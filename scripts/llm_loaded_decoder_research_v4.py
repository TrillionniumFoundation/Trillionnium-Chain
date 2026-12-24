"""Single-owner, full SmolLM capture/load/readback/bounded-decode research.

The parameter root is only one component: config, registered buffers, actual
RoPE, module scalar state, tokenizer v3, aliases, dtype/device and the declared
runtime closure are separately bound. This is not arbitrary Python/OS state
attestation, a Cell admission, FinalUse capability, or a default Hepta consumer.
V4 retains every v3 guard point and the fixed eight-step/no-EOS-stop policy.
Only redundant tokenizer readbacks within one state guard are combined.
This is a separate unexecuted candidate; the completed original v3 is retained.
"""
import argparse
import contextlib
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import sys
import time

import llm_base_material as base
import llm_runtime_pilot as materials
import llm_tokenizer_contract_v3 as tokenizer_v3
import llm_tokenizer_checked_snapshot_v1 as tokenizer_snapshot

PROFILE = 'trnm-smollm-full-captured-load-cpu-eager-fp32-fixed8-no-eos-stop-v4'
SCHEMA = 'trnm-loaded-decoder-research-contract-v4'
STATE_DOMAIN = b'trnm-loaded-decoder-research-state-v4\0'
PARAMETER_DOMAIN = b'trnm-loaded-parameter-bytes-root-v1\0'
CONTRACT_DOMAIN = b'trnm-loaded-decoder-research-contract-v4\0'
MAX_PROMPT_TOKENS, MAX_NEW_TOKENS = 128, 8
CASES = (
    {'id': 'raw-prefix', 'mode': 'raw', 'text': 'The capital of France is'},
    {'id': 'chat-greeting', 'mode': 'chat', 'text': 'Say one short greeting.'},
)
VERSIONS = {'torch': '2.13.0+cpu', 'transformers': '5.17.0', 'tokenizers': '0.23.1',
    'peft': '0.19.1', 'huggingface-hub': '1.5.0', 'safetensors': '0.8.0',
    'accelerate': '1.15.0', 'numpy': '1.26.4'}
SCALARS = ('variance_epsilon', 'head_dim', 'num_key_value_groups', 'scaling',
    'attention_dropout', 'is_causal', 'layer_idx', 'hidden_size', 'intermediate_size',
    'padding_idx', 'num_embeddings', 'embedding_dim', 'in_features', 'out_features',
    'max_seq_len_cached', 'original_max_seq_len', 'rope_type', 'attention_scaling', 'inplace')


def require(ok, code):
    if not ok:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(domain, value):
    return sha(domain + base.canonical(value))


def file_sha(path):
    before = path.stat()
    checksum = hashlib.sha256()
    with path.open('rb') as stream:
        while block := stream.read(1024 * 1024):
            checksum.update(block)
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            'V3_RUNTIME_FILE_CHANGED_DURING_READ')
    return checksum.hexdigest()


def tensor_record(value, torch):
    require(value.device.type == 'cpu' and value.layout == torch.strided
            and value.is_contiguous(), 'V3_TENSOR_LAYOUT')
    data = memoryview(value.detach().view(-1).view(torch.uint8).numpy()).cast('B')
    return {'dtype': str(value.dtype), 'shape': list(value.shape),
            'bytes': data.nbytes, 'sha256': sha(data)}


class Journal:
    def __init__(self, path):
        self.stream = Path(path).open('xb', buffering=0)
        self.rows = []

    def emit(self, row):
        raw = base.canonical(row) + b'\n'
        require(self.stream.tell() + len(raw) < 4 * 1024 * 1024, 'V3_PHASE_LOG_BOUND')
        self.stream.write(raw)
        os.fsync(self.stream.fileno())

    @contextlib.contextmanager
    def measure(self, name):
        self.emit({'phase': name, 'event': 'started'})
        start, error = time.monotonic(), None
        try:
            yield
        except BaseException as exc:
            error = {'type': type(exc).__name__, 'message': str(exc)}
            raise
        finally:
            row = {'phase': name, 'event': 'finished',
                   'wall_seconds': time.monotonic() - start, 'error': error}
            self.rows.append(row)
            self.emit(row)


def source_shapes(config):
    expected = {'model_type': 'llama', 'hidden_size': 576, 'intermediate_size': 1536,
        'num_hidden_layers': 30, 'num_attention_heads': 9, 'num_key_value_heads': 3,
        'vocab_size': 49152, 'max_position_embeddings': 8192, 'hidden_act': 'silu',
        'attention_bias': False, 'mlp_bias': False, 'tie_word_embeddings': True,
        'rope_interleaved': False, 'rope_scaling': None, 'rope_theta': 100000,
        'rms_norm_eps': 1e-5, 'attention_dropout': 0.0, 'bos_token_id': 1,
        'eos_token_id': 2, 'pad_token_id': 2}
    require(all(k in config and config[k] == v for k, v in expected.items()),
            'V3_SOURCE_ARCHITECTURE')
    shapes = {'model.embed_tokens.weight': [49152, 576], 'model.norm.weight': [576]}
    for i in range(30):
        prefix = f'model.layers.{i}.'
        shapes.update({prefix + name: dims for name, dims in {
            'input_layernorm.weight': [576], 'post_attention_layernorm.weight': [576],
            'self_attn.q_proj.weight': [576, 576], 'self_attn.k_proj.weight': [192, 576],
            'self_attn.v_proj.weight': [192, 576], 'self_attn.o_proj.weight': [576, 576],
            'mlp.gate_proj.weight': [1536, 576], 'mlp.up_proj.weight': [1536, 576],
            'mlp.down_proj.weight': [576, 1536]}.items()})
    require(len(shapes) == 272 and sum(math.prod(s) for s in shapes.values()) == 134515008,
            'V3_SOURCE_SHAPE_COUNT')
    return shapes


def parameter_identity(model, shapes, torch):
    rows = list(model.named_parameters(remove_duplicate=False))
    values = dict(rows)
    require(len(rows) == len(values) and set(values) == set(shapes) | {'lm_head.weight'},
            'V3_PARAMETER_NAMES')
    objects, storages, private = {}, {}, {}
    for name, value in values.items():
        require(value.dtype == torch.float32 and value.device.type == 'cpu'
                and value.is_contiguous() and not value.requires_grad and value.grad is None,
                'V3_PARAMETER_PROFILE')
        require(list(value.shape) == shapes.get(name, shapes['model.embed_tokens.weight']),
                'V3_PARAMETER_SHAPE')
        storage = value.untyped_storage()
        storage_key = (storage.data_ptr(), storage.nbytes())
        objects.setdefault(id(value), []).append(name)
        storages.setdefault(storage_key, []).append(name)
        private[name] = (id(value), storage_key, value.storage_offset(),
                         tuple(value.stride()), value._version)
    object_groups = sorted(sorted(v) for v in objects.values())
    require([g for g in object_groups if len(g) != 1]
            == [['lm_head.weight', 'model.embed_tokens.weight']], 'V3_ACTUAL_OBJECT_ALIAS')
    require(values['lm_head.weight'] is values['model.embed_tokens.weight']
            and private['lm_head.weight'] == private['model.embed_tokens.weight'],
            'V3_ACTUAL_STORAGE_ALIAS')
    storage_groups = sorted(sorted(v) for v in storages.values())
    for group in storage_groups:
        intervals = sorted((values[n].storage_offset() * 4,
            (values[n].storage_offset() + values[n].numel()) * 4, n) for n in group)
        for a, b in zip(intervals, intervals[1:]):
            if a[1] > b[0]:
                require(a[:2] == b[:2] and {a[2], b[2]}
                        == {'lm_head.weight', 'model.embed_tokens.weight'}, 'V3_UNDECLARED_OVERLAP')
    public = {'object_alias_groups': object_groups, 'storage_groups': storage_groups,
        'views': {n: {'offset_elements': v.storage_offset(), 'stride': list(v.stride()),
                     'storage_bytes': v.untyped_storage().nbytes(), 'version': v._version}
                  for n, v in sorted(values.items())},
        'tied_same_parameter_object': True, 'tied_identical_storage_view': True,
        'unique_parameter_count': len(objects),
        'unique_parameter_elements': sum(v.numel() for v in model.parameters())}
    require(public['unique_parameter_elements'] == 134515008, 'V3_PARAMETER_COUNT')
    return values, public, private


def model_semantics(model, source, torch):
    from transformers.activations import ACT2FN
    for key in ('hidden_size', 'intermediate_size', 'num_hidden_layers',
                'num_attention_heads', 'num_key_value_heads', 'vocab_size',
                'max_position_embeddings', 'rms_norm_eps', 'hidden_act',
                'attention_dropout', 'attention_bias', 'mlp_bias', 'tie_word_embeddings'):
        require(getattr(model.config, key) == source[key], 'V3_LOADED_CONFIG_SEMANTICS')
    buffers = dict(model.named_buffers(remove_duplicate=False))
    require(set(buffers) == {'model.rotary_emb.inv_freq', 'model.rotary_emb.original_inv_freq'},
            'V3_REGISTERED_BUFFER_SET')
    rotary = model.model.rotary_emb
    require(rotary.config is model.config and rotary.rope_type == 'default'
            and rotary.attention_scaling == 1.0
            and rotary.max_seq_len_cached == rotary.original_max_seq_len == 8192,
            'V3_ACTUAL_ROPE_PROFILE')
    rope = model.config.rope_parameters
    require(type(rope) is dict and rope.get('rope_type') == 'default'
            and rope.get('rope_theta') == source['rope_theta'] and model.config.head_dim == 64,
            'V3_LOADED_ROPE_CONFIG')
    reference = (1.0 / (float(source['rope_theta']) **
        (torch.arange(0, 64, 2, dtype=torch.float64) / 64))).to(torch.float32)
    errors = {}
    for name, value in buffers.items():
        require(value.dtype == torch.float32 and value.device.type == 'cpu'
                and tuple(value.shape) == (32,) and bool(torch.isfinite(value).all())
                and torch.allclose(value, reference, rtol=2e-6, atol=1e-12), 'V3_ROPE_BUFFER_VALUES')
        errors[name] = {'max_absolute_error': float((value - reference).abs().max()),
                        'reference': 'float64-formula-cast-float32', 'rtol': 2e-6, 'atol': 1e-12}
    require(torch.equal(rotary.inv_freq, rotary.original_inv_freq), 'V3_ORIGINAL_ROPE_BUFFER')
    modules = {}
    for name, module in model.named_modules():
        require(module.training is False and not module._forward_hooks
                and not module._forward_pre_hooks and not module._backward_hooks,
                'V3_MODULE_MODE_OR_HOOK')
        require(getattr(module, 'config', model.config) is model.config, 'V3_MODULE_CONFIG_ALIAS')
        scalars = {}
        for key in SCALARS:
            if hasattr(module, key):
                value = getattr(module, key)
                require(value is None or type(value) in (str, bool, int, float), 'V3_SCALAR_TYPE')
                require(type(value) is not float or math.isfinite(value), 'V3_SCALAR_FINITE')
                scalars[key] = value
        if hasattr(module, 'variance_epsilon'):
            require(module.variance_epsilon == source['rms_norm_eps'], 'V3_ACTUAL_RMS_EPSILON')
        if name.endswith('.self_attn'):
            require(module.head_dim == 64 and module.num_key_value_groups == 3
                    and module.scaling == 64 ** -0.5 and module.attention_dropout == 0
                    and module.is_causal is True and module.layer_idx == int(name.split('.')[2]),
                    'V3_ACTUAL_ATTENTION')
        if name.endswith('.mlp'):
            require(type(module.act_fn) is type(ACT2FN['silu']), 'V3_ACTUAL_ACTIVATION')
        modules[name] = {'class': type(module).__module__ + '.' + type(module).__qualname__,
            'training': module.training, 'config_is_root': True, 'scalars': scalars}
    return {'registered_buffers': {n: tensor_record(v, torch) for n, v in sorted(buffers.items())},
            'rope_reference_comparison': errors, 'modules': modules}


def runtime_state(torch, closure, *, full_files):
    versions = {n: importlib.metadata.version(n) for n in VERSIONS}
    require(versions == VERSIONS, 'V3_RUNTIME_VERSIONS')
    require(os.environ.get('HF_HUB_OFFLINE') == os.environ.get('TRANSFORMERS_OFFLINE') == '1',
            'V3_OFFLINE_PROFILE')
    require(sys.platform == 'linux' and sys.byteorder == 'little'
            and torch.get_num_threads() == torch.get_num_interop_threads() == 1
            and torch.are_deterministic_algorithms_enabled(), 'V3_RUNTIME_PROFILE')
    distributions = sorted([d.metadata['Name'], d.version] for d in importlib.metadata.distributions())
    require(distributions == closure['installed_distributions'], 'V3_DISTRIBUTIONS_CHANGED')
    library = Path(importlib.util.find_spec('transformers').origin).resolve().parent.parent
    observed = []
    for row in closure['installed_files']:
        relative = Path(row['relative_path'])
        require(not relative.is_absolute() and '..' not in relative.parts, 'V3_CLOSURE_PATH')
        path = library / relative
        require(path.is_file() and not path.is_symlink() and path.stat().st_size == row['bytes'],
                'V3_RUNTIME_FILE_KIND_SIZE')
        if full_files:
            require(file_sha(path) == row['sha256'], 'V3_RUNTIME_FILE_HASH')
        observed.append({k: row[k] for k in ('relative_path', 'bytes', 'sha256')})
    return {'closure': closure, 'checked_installed_files': observed, 'versions': versions,
        'python': {'version': platform.python_version(), 'implementation': platform.python_implementation(),
                   'cache_tag': sys.implementation.cache_tag, 'byteorder': sys.byteorder},
        'torch_build_configuration_sha256': sha(torch.__config__.show().encode()),
        'torch_cpu_capability': torch.backends.cpu.get_cpu_capability(),
        'num_threads': torch.get_num_threads(), 'num_interop_threads': torch.get_num_interop_threads(),
        'deterministic_algorithms': torch.are_deterministic_algorithms_enabled(),
        'device': 'cpu', 'parameter_dtype': 'torch.float32', 'autocast_used': False,
        'attention_implementation': 'eager', 'use_cache': False, 'python_os_attestation': False}


class LoadedDecoderV4:
    def __init__(self, model, tokenizer, material, shapes, closure, torch):
        self.model, self.tokenizer, self.torch, self.shapes = model, tokenizer, torch, shapes
        self.source_config = material.document('config.json')
        self.runtime = runtime_state(torch, closure, full_files=True)
        self.material_identity = {'model': materials.MODEL, 'revision': materials.REVISION,
            'manifest_sha256': sha(material.manifest_raw),
            'files': {n: {'bytes': size, 'sha256': checksum}
                      for n, (size, checksum) in sorted(materials.PUBLIC_FILES.items())}}
        state = tokenizer.state()
        ids = state['wrapper']['named_special_token_ids']
        require(ids['bos_token'] == 1 and ids['eos_token'] == ids['pad_token'] == 2,
                'V3_ACTUAL_TOKEN_IDS')
        values, _, self.identities = parameter_identity(model, shapes, torch)
        from safetensors.torch import load
        tensors = load(material.raw('model.safetensors'))
        require(set(tensors) == set(shapes), 'V3_SOURCE_WEIGHT_SET')
        expected, actual = {}, {}
        for name in sorted(shapes):
            source = tensors[name]
            require(source.dtype == torch.bfloat16 and source.device.type == 'cpu'
                    and list(source.shape) == shapes[name] and bool(torch.isfinite(source).all()),
                    'V3_SOURCE_WEIGHT_PROFILE')
            converted = source.to(torch.float32)
            expected[name] = tensor_record(converted, torch)
            actual[name] = tensor_record(values[name], torch)
            require(actual[name] == expected[name], 'V3_ACTUAL_LOADED_WEIGHT_BYTES')
            del converted
        del tensors
        self.expected_parameters = expected
        self.parameter_root = digest(PARAMETER_DOMAIN, actual)
        self.initial_state = self.state(full=True)
        self.state_root = digest(STATE_DOMAIN, self.initial_state)
        self.contract = {'schema': SCHEMA, 'profile': PROFILE,
            'tokenizer_profile': tokenizer_v3.PROFILE,
            'tokenizer_snapshot_api_profile': tokenizer_snapshot.PROFILE,
            'material': self.material_identity,
            'loaded_state': self.initial_state, 'loaded_state_sha256': self.state_root,
            'parameter_root_scope': 'all_272_source_parameters_after_exact_bf16_to_fp32_conversion',
            'other_execution_state_bound_separately': True,
            'decode_policy': {'steps': 8, 'sampling': False, 'cache': False,
                'eos_break': False, 'eos_token_id': 2,
                'ordinary_chat_termination_semantics': False},
            'guard_scope': 'single-owner-eager-cpu-explicit-objects-and-declared-runtime-closure',
            'arbitrary_python_or_os_attestation': False, 'chain_cell_root_or_admission': False,
            'final_use_authority': False, 'ordinary_hepta_consumer_qualified': False,
            'production_qualified': False, 'model_quality_improvement_claimed': False}
        self.contract_hash = digest(CONTRACT_DOMAIN, self.contract)

    def state(self, *, full):
        values, aliases, identities = parameter_identity(self.model, self.shapes, self.torch)
        require(identities == self.identities, 'V3_ACTUAL_OBJECT_CHANGED')
        if full:
            actual = {n: tensor_record(values[n], self.torch) for n in sorted(self.shapes)}
            require(actual == self.expected_parameters, 'V3_PARAMETER_BYTES_CHANGED')
            root = digest(PARAMETER_DOMAIN, actual)
        else:
            root = self.parameter_root
        require(self.model.config._attn_implementation == 'eager', 'V3_ATTENTION_CHANGED')
        observed = {'consumer_profile': PROFILE,
            'tokenizer_snapshot_api_profile': tokenizer_snapshot.PROFILE,
            'parameter_root': root, 'parameter_inventory': self.expected_parameters,
            'actual_aliases': aliases, 'config': self.model.config.to_dict(),
            'generation_config': self.model.generation_config.to_dict(),
            'attention_implementation': self.model.config._attn_implementation,
            'buffers_and_modules': model_semantics(self.model, self.source_config, self.torch)}
        snapshot = tokenizer_snapshot.checked_snapshot(self.tokenizer)
        observed.update(tokenizer_contract=snapshot.contract(),
            tokenizer_contract_hash=snapshot.contract_hash,
            tokenizer_state_hash=snapshot.state_hash,
            runtime=runtime_state(self.torch, self.runtime['closure'], full_files=full))
        return observed

    def check(self, *, full):
        observed = self.state(full=full)
        require(observed == self.initial_state, 'V3_LOADED_STATE_CHANGED')
        return digest(STATE_DOMAIN, observed)

    def decode(self, case):
        require(case in CASES, 'V3_UNREGISTERED_INPUT')
        phases = {}
        mark = time.monotonic()
        before = self.check(full=True)
        phases['full_loaded_state_before'] = time.monotonic() - mark
        mark = time.monotonic()
        text = case['text'] if case['mode'] == 'raw' else self.tokenizer.render_chat(
            [{'role': 'user', 'content': case['text']}], add_generation_prompt=True)
        phases['template_render_or_raw_selection'] = time.monotonic() - mark
        mark = time.monotonic()
        prompt = self.tokenizer.encode(text, add_special_tokens=False)
        phases['tokenizer_encode_with_full_backend_guards'] = time.monotonic() - mark
        require(0 < len(prompt) <= MAX_PROMPT_TOKENS
                and all(type(i) is int and 0 <= i < 49152 for i in prompt), 'V3_PROMPT_BOUND')
        ids, generated, steps = list(prompt), [], []
        torch = self.torch
        loop_start = time.monotonic()
        stop = 'fixed_eight_steps_no_eos_stop'
        for step in range(MAX_NEW_TOKENS):
            mark = time.monotonic()
            self.check(full=False)
            guard_before = time.monotonic() - mark
            mark = time.monotonic()
            tokens = torch.tensor([ids], dtype=torch.int64, device='cpu')
            positions = torch.arange(len(ids), dtype=torch.int64, device='cpu').unsqueeze(0)
            prep_wall = time.monotonic() - mark
            with torch.inference_mode():
                mark = time.monotonic()
                output = self.model(input_ids=tokens, attention_mask=torch.ones_like(tokens),
                    position_ids=positions, past_key_values=None, use_cache=False,
                    logits_to_keep=1, return_dict=True)
                forward_wall = time.monotonic() - mark
                mark = time.monotonic()
                logits = output.logits
                require(tuple(logits.shape) == (1, 1, 49152) and logits.dtype == torch.float32
                        and bool(torch.isfinite(logits).all()), 'V3_LOGIT_PROFILE')
                next_id = int(logits[0, -1].argmax().item())
                record = tensor_record(logits, torch)
                require(output.past_key_values is None, 'V3_UNEXPECTED_CACHE')
                audit_wall = time.monotonic() - mark
            generated.append(next_id)
            ids.append(next_id)
            del output, logits, tokens, positions
            mark = time.monotonic()
            self.check(full=False)
            guard_after = time.monotonic() - mark
            steps.append({'step': step, 'input_tokens': len(ids) - 1,
                'next_token_id': next_id, 'logits': record,
                'forward_api_wall_seconds': forward_wall,
                'forward_api_includes_mask_allocation_and_framework_dispatch': True,
                'logit_validation_argmax_and_hash_wall_seconds': audit_wall,
                'input_tensor_preparation_wall_seconds': prep_wall,
                'light_state_guard_before_wall_seconds': guard_before,
                'light_state_guard_after_wall_seconds': guard_after})
        loop_wall = time.monotonic() - loop_start
        mark = time.monotonic()
        output_text = self.tokenizer.decode(generated, skip_special_tokens=False)
        phases['tokenizer_decode_with_full_backend_guards'] = time.monotonic() - mark
        mark = time.monotonic()
        after = self.check(full=True)
        phases['full_loaded_state_after'] = time.monotonic() - mark
        require(before == after and len(steps) == len(generated)
                and len(generated) == MAX_NEW_TOKENS, 'V3_DECODE_ACCOUNTING')
        return {'case': case, 'rendered_prompt': text, 'prompt_ids': prompt,
            'prompt_tokens': len(prompt), 'generated_ids': generated,
            'generated_text_with_special_tokens': output_text,
            'actual_generated_tokens': len(generated), 'actual_forward_calls': len(steps),
            'stop_reason': stop, 'eos_does_not_stop_generation': True,
            'eos_token_positions': [i for i, token in enumerate(generated) if token == 2],
            'steps': steps, 'phase_wall_seconds': phases,
            'loop_wall_seconds': loop_wall,
            'loop_includes_light_guards_tensor_creation_and_logit_hashing': True,
            'loop_excludes_full_checks_prompt_encoding_and_final_text_decode': True,
            'loaded_state_before': before, 'loaded_state_after': after,
            'is_model_quality_evaluation': False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--materials', required=True)
    parser.add_argument('--runtime-closure', required=True)
    parser.add_argument('--runtime-closure-sha256', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--phase-events', required=True)
    args = parser.parse_args()
    require(os.environ.get('TRNM_FULL_LOADED_DECODER_V4') == '1', 'V4_EXPLICIT_OPT_IN')
    closure_raw = Path(args.runtime_closure).read_bytes()
    require(sha(closure_raw) == args.runtime_closure_sha256, 'V3_CLOSURE_HASH')
    closure = base.decode(closure_raw)
    require(closure['schema'] == 'trnm-loaded-decoder-runtime-closure-v3'
            and closure['full_runtime_attestation'] is False, 'V3_CLOSURE_SCHEMA')
    journal = Journal(args.phase_events)
    started = time.monotonic()
    with journal.measure('optional_runtime_import_and_profile_setup'):
        import torch
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
    with journal.measure('complete_material_descriptor_capture_and_hash_verification'):
        material = base.capture(args.materials, materials.PUBLIC_FILES, materials.MODEL,
                                materials.REVISION, materials.WEIGHT_SHA)
    with journal.measure('tokenizer_v3_construction_including_repeat_full_roster_hashes'):
        tokenizer = tokenizer_v3.from_material(material, profile=tokenizer_v3.PROFILE,
            public_files=materials.PUBLIC_FILES, model=materials.MODEL,
            revision=materials.REVISION, weight_sha=materials.WEIGHT_SHA)
    with journal.measure('source_architecture_validation_model_construction_and_weight_loading'):
        shapes = source_shapes(material.document('config.json'))
        model, inventory = base.model_from_material(material, shapes, torch)
    with journal.measure('configure_eval_and_frozen_parameters'):
        model.eval()
        for parameter in model.parameters():
            parameter.requires_grad_(False)
    with journal.measure('loaded_parameter_buffer_alias_config_tokenizer_and_runtime_readback'):
        bound = LoadedDecoderV4(model, tokenizer, material, shapes, closure, torch)
    result = {'schema': 'trnm-full-loaded-decoder-v4-observation-v1',
        'state': 'RUNNING_NOT_QUALIFIED', 'profile': PROFILE,
        'contract': bound.contract, 'contract_hash': bound.contract_hash,
        'runtime_closure_sha256': sha(closure_raw), 'source_inventory': inventory,
        'setup_wall_seconds': time.monotonic() - started,
        'runtime_import_included_in_setup': True, 'phase_rows': journal.rows, 'cases': [],
        'production_qualified': False, 'final_use_qualified': False,
        'ordinary_hepta_consumer_qualified': False, 'quality_improvement_qualified': False,
        'legacy_tests_reclassified': False, 'prior_pilot_reexecuted': False,
        'cpu_rss_only_from_outer_whole_process_getrusage': True}
    output = Path(args.output)
    require(not output.exists(), 'V3_OUTPUT_ALREADY_EXISTS')

    def save():
        temporary = output.with_name(output.name + '.new')
        raw = base.canonical(result) + b'\n'
        require(len(raw) <= 4 * 1024 * 1024, 'V3_OUTPUT_BOUND')
        with temporary.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, output)

    save()
    try:
        for case in CASES:
            with journal.measure('request_' + case['id'] + '_end_to_end_audited_decode'):
                result['cases'].append(bound.decode(case))
            save()
        with journal.measure('final_complete_loaded_state_readback'):
            final_state = bound.state(full=True)
        require(final_state == bound.initial_state, 'V3_FINAL_STATE_CHANGED')
        result.update(state='PASS_LOCAL_FULL_LOADED_DECODE_V4_ONLY', actual_cases=len(result['cases']),
            actual_generated_tokens=sum(r['actual_generated_tokens'] for r in result['cases']),
            actual_forward_calls=sum(r['actual_forward_calls'] for r in result['cases']),
            final_loaded_state=final_state, final_loaded_state_sha256=digest(STATE_DOMAIN, final_state),
            complete_inner_wall_seconds=time.monotonic() - started)
        save()
    except BaseException as error:
        result.update(state='FAILED_LOCAL_RESEARCH_EVENT', error_type=type(error).__name__, error=str(error))
        save()
        raise
    finally:
        journal.stream.close()
    print(json.dumps({'state': result['state'], 'cases': result['actual_cases'],
        'forward_calls': result['actual_forward_calls'], 'tokens': result['actual_generated_tokens'],
        'contract_hash': bound.contract_hash, 'production_qualified': False}, sort_keys=True))


if __name__ == '__main__':
    main()
