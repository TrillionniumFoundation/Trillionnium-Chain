"""Fixed public SmolLM material and a limited Transformers 5 CPU caller.

This namespace does not replace the historical strict-v1 runner. It preserves
the captured tokenizer backend and binds a new configuration mapping, package
profile and caller source. Local readback is not remote execution attestation.
"""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path

import llm_base_material as base
import llm_current_cpu_v2 as environment_v2
import llm_runtime_pilot as legacy


ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / 'config/pon/model-runtime-smollm-current-cpu-v3.json'
PROFILE_SHA256 = 'ef12a3b29a0aa3ddfc7c40241e675768535caf5ca5456c99ed2e322e7f84c22a'
ORIGINAL_CONFIG_SHA256 = '80784a4891c51f3f2aef8f1ceb2a92665b4ccd934d878a432eae411628b8b52a'
MAPPED_CONFIG_SHA256 = '01cd9f0f1881dc56a6d839ea1c7c7b6add3e6c5774f51c4f9d7f41abfc65bdc9'
TEMPLATE_SHA256 = '872be49dbb638044ad01b60388f48d469ff2980e5f0dccdc22ec907db54d0788'
PARSED_BACKEND_SHA256 = '2928379f2f132a5004185204d6e9dff4201c2376b8fc09cb633a7804d05d9d17'
IDENTITY_POST_PROCESSOR = {
    'type': 'TemplateProcessing',
    'single': [{'Sequence': {'id': 'A', 'type_id': 0}}],
    'pair': [{'Sequence': {'id': 'A', 'type_id': 0}},
             {'Sequence': {'id': 'B', 'type_id': 1}}],
    'special_tokens': {},
}
TOKEN_FIELDS = ('content', 'single_word', 'lstrip', 'rstrip', 'normalized', 'special')


def require(condition, code):
    if not condition:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def environment():
    raw = PROFILE.read_bytes()
    require(sha(raw) == PROFILE_SHA256, 'SMOLLM_V3_PROFILE')
    profile = base.decode(raw)
    require(os.environ.get('TRNM_PON_EVALUATION_POLICY', 'legacy-first-two-v3') ==
            'legacy-first-two-v3', 'SMOLLM_V3_LEDGER_PARAMETER_PROFILE')
    require(all(sha((ROOT / path).read_bytes()) == expected
                for path, expected in profile['sources'].items()), 'SMOLLM_V3_SOURCE')
    require(sha((ROOT / profile['environment_profile']['path']).read_bytes()) ==
            profile['environment_profile']['sha256'], 'SMOLLM_V3_ENVIRONMENT_PROFILE')
    checked = environment_v2.environment()
    require(checked['requirements_sha256'] == profile['requirements']['sha256'],
            'SMOLLM_V3_REQUIREMENTS')
    expected = {name: (item['size'], item['sha256'])
                for name, item in profile['model']['files'].items()}
    require(expected == legacy.PUBLIC_FILES and profile['model']['name'] == legacy.MODEL
            and profile['model']['revision'] == legacy.REVISION, 'SMOLLM_V3_PUBLIC_PINS')
    return dict(schema=profile['schema'], profile_sha256=PROFILE_SHA256,
                caller_source_sha256=sha(Path(__file__).read_bytes()),
                package_closure=checked, production_qualification=False,
                historical_profile_reassigned=False, proof_of_execution=False)


def mapped_config(config):
    """One exact old configuration maps to one observed 5.10.2 configuration."""
    require(type(config) is dict and sha(base.canonical(config)) == ORIGINAL_CONFIG_SHA256,
            'SMOLLM_V3_ORIGINAL_CONFIG')
    require(config['rope_scaling'] is None and config['rope_interleaved'] is False
            and config['is_llama_config'] is True and config['torch_dtype'] == 'bfloat16',
            'SMOLLM_V3_ROPE_OR_STORAGE')
    keys = ('attention_bias', 'attention_dropout', 'bos_token_id', 'eos_token_id',
            'hidden_act', 'hidden_size', 'initializer_range', 'intermediate_size',
            'max_position_embeddings', 'mlp_bias', 'model_type', 'num_attention_heads',
            'num_hidden_layers', 'num_key_value_heads', 'pad_token_id', 'pretraining_tp',
            'rms_norm_eps', 'tie_word_embeddings', 'use_cache', 'vocab_size')
    require(set(config) == set(keys) | {'architectures', 'is_llama_config',
            'rope_interleaved', 'rope_scaling', 'rope_theta', 'torch_dtype',
            'transformers.js_config', 'transformers_version'}, 'SMOLLM_V3_CONFIG_FIELDS')
    from transformers import LlamaConfig
    selected = {key: config[key] for key in keys}
    selected.update(dtype='bfloat16',
                    rope_parameters=dict(rope_type='default', rope_theta=config['rope_theta']))
    result = LlamaConfig(**selected)
    result._attn_implementation = 'eager'
    raw = base.canonical(result.to_dict())
    require(sha(raw) == MAPPED_CONFIG_SHA256, 'SMOLLM_V3_MAPPED_CONFIG')
    return raw


def _token_value(token):
    return {name: str(token) if name == 'content' else getattr(token, name)
            for name in TOKEN_FIELDS}


def expected_backend(source):
    """Lossless representation mapping for this fixed original BPE merge list.

    The retained tokenizers 0.22.2 serializer writes pairs instead of the old
    space-delimited strings. All 48,900 entries and their rank order are checked;
    no other field is normalized or omitted from the whole-backend comparison.
    """
    merges = source['model']['merges']
    require(type(merges) is list and len(merges) == 48900 and
            all(type(row) is str for row in merges), 'SMOLLM_V3_MERGE_ENCODING')
    pairs = [row.split(' ') for row in merges]
    require(all(len(pair) == 2 and all(pair) and ' '.join(pair) == row
                for row, pair in zip(merges, pairs)), 'SMOLLM_V3_MERGE_ENCODING')
    expected = dict(source, model=dict(source['model'], merges=pairs))
    require(sha(base.canonical(expected)) == PARSED_BACKEND_SHA256,
            'SMOLLM_V3_EXPECTED_BACKEND')
    return expected


def _tokenizer_state(tokenizer):
    return base.canonical(dict(
        backend=base.decode(tokenizer.backend_tokenizer.to_str()),
        added_tokens={str(index): _token_value(token)
                      for index, token in tokenizer.added_tokens_decoder.items()},
        special_tokens=tokenizer.special_tokens_map,
        extra_special_tokens=list(map(str, tokenizer.extra_special_tokens)),
        chat_template=tokenizer.chat_template, padding_side=tokenizer.padding_side,
        truncation_side=tokenizer.truncation_side, model_max_length=tokenizer.model_max_length,
        clean_up_tokenization_spaces=tokenizer.clean_up_tokenization_spaces,
        add_bos_token=tokenizer.add_bos_token, add_eos_token=tokenizer.add_eos_token,
        add_prefix_space=tokenizer.add_prefix_space,
        split_special_tokens=tokenizer.split_special_tokens,
        encode_special_tokens=tokenizer.backend_tokenizer.encode_special_tokens))


class LimitedTokenizer:
    """Only the scalar methods used by the fixed existing caller are exposed.

    No general attribute/keyword forwarding, batching, implicit truncation,
    padding or tensor-return API is supplied. This is not GPT2Tokenizer class
    compatibility. The backend property is for local readback; changes are
    checked before and after supported calls, not certified remotely.
    """
    __slots__ = ('_tokenizer', '_state_raw', '_trnm_smollm_current_v3')

    def __init__(self, tokenizer):
        self._tokenizer = tokenizer
        self._state_raw = _tokenizer_state(tokenizer)
        self._trnm_smollm_current_v3 = None

    def state(self):
        raw = _tokenizer_state(self._tokenizer)
        require(raw == self._state_raw, 'SMOLLM_V3_TOKENIZER_CHANGED')
        return raw

    def __len__(self):
        self.state()
        return len(self._tokenizer)

    @property
    def bos_token_id(self):
        return self._tokenizer.bos_token_id

    @property
    def eos_token_id(self):
        return self._tokenizer.eos_token_id

    @property
    def pad_token_id(self):
        return self._tokenizer.pad_token_id

    @property
    def chat_template(self):
        return self._tokenizer.chat_template

    @property
    def backend_tokenizer(self):
        return self._tokenizer.backend_tokenizer

    def encode(self, text, *, add_special_tokens=False):
        require(type(text) is str and add_special_tokens is False, 'SMOLLM_V3_ENCODE_INTERFACE')
        self.state()
        result = self._tokenizer.encode(text, add_special_tokens=False)
        require(type(result) is list and all(type(x) is int and 0 <= x < 49152 for x in result),
                'SMOLLM_V3_ENCODE_RESULT')
        self.state()
        return result

    def decode(self, ids, *, skip_special_tokens=True, clean_up_tokenization_spaces=False):
        require(type(ids) is list and all(type(x) is int and 0 <= x < 49152 for x in ids)
                and skip_special_tokens is True and clean_up_tokenization_spaces is False,
                'SMOLLM_V3_DECODE_INTERFACE')
        self.state()
        result = self._tokenizer.decode(ids[:], skip_special_tokens=True,
                                        clean_up_tokenization_spaces=False)
        require(type(result) is str, 'SMOLLM_V3_DECODE_RESULT')
        self.state()
        return result

    def apply_chat_template(self, messages, *, tokenize=False, add_generation_prompt=True):
        require(type(messages) is list and len(messages) == 1 and type(messages[0]) is dict
                and set(messages[0]) == {'role', 'content'} and messages[0]['role'] == 'user'
                and type(messages[0]['content']) is str and tokenize is False
                and add_generation_prompt is True, 'SMOLLM_V3_TEMPLATE_INTERFACE')
        self.state()
        result = self._tokenizer.apply_chat_template([dict(messages[0])],
                        tokenize=False, add_generation_prompt=True)
        require(type(result) is str, 'SMOLLM_V3_TEMPLATE_RESULT')
        self.state()
        return result


def tokenizer_from_material(material):
    from tokenizers import Tokenizer
    from transformers import AddedToken, PreTrainedTokenizerFast
    for name in ('tokenizer.json', 'tokenizer_config.json', 'special_tokens_map.json'):
        raw = material.raw(name)
        require((len(raw), sha(raw)) == legacy.PUBLIC_FILES[name], 'SMOLLM_V3_TOKENIZER_PIN')
    options = material.document('tokenizer_config.json')
    require(set(options) == {'add_prefix_space', 'added_tokens_decoder', 'additional_special_tokens',
            'bos_token', 'chat_template', 'clean_up_tokenization_spaces', 'eos_token',
            'model_max_length', 'pad_token', 'tokenizer_class', 'unk_token', 'vocab_size'}
            and options.pop('tokenizer_class') == 'GPT2Tokenizer'
            and options.pop('vocab_size') == 49152, 'SMOLLM_V3_TOKENIZER_OPTIONS')
    require(options['add_prefix_space'] is False and options['clean_up_tokenization_spaces'] is False
            and type(options['model_max_length']) is int and options['model_max_length'] == 8192
            and sha(options['chat_template'].encode()) == TEMPLATE_SHA256,
            'SMOLLM_V3_TOKENIZER_DEFAULTS')
    declared = options['added_tokens_decoder']
    require(type(declared) is dict and set(declared) == {str(i) for i in range(17)}
            and all(type(value) is dict and set(value) == set(TOKEN_FIELDS)
                    for value in declared.values()), 'SMOLLM_V3_ADDED_TOKENS')
    source_backend = expected_backend(material.document('tokenizer.json'))
    expected_added = [dict(id=i, **declared[str(i)]) for i in range(17)]
    require(source_backend['added_tokens'] == expected_added and
            source_backend['post_processor'] is None and source_backend['padding'] is None
            and source_backend['truncation'] is None, 'SMOLLM_V3_SERIALIZED_OPTIONS')
    tokens = {i: AddedToken(**declared[str(i)]) for i in range(17)}
    by_content = {str(token): token for token in tokens.values()}
    special = material.document('special_tokens_map.json')
    require(set(special) == {'bos_token', 'eos_token', 'pad_token', 'unk_token',
                            'additional_special_tokens'}, 'SMOLLM_V3_SPECIAL_FIELDS')
    for name in ('bos_token', 'eos_token', 'pad_token', 'unk_token'):
        value = declared[str(next(i for i, token in tokens.items() if str(token) == options[name]))]
        require(special[name] == {key: item for key, item in value.items() if key != 'special'},
                'SMOLLM_V3_SPECIAL_TOKEN')
        options[name] = by_content[options[name]]
    extra = options.pop('additional_special_tokens')
    require(extra == special['additional_special_tokens'] == ['<|im_start|>', '<|im_end|>'],
            'SMOLLM_V3_EXTRA_SPECIAL_TOKENS')
    options['extra_special_tokens'] = [by_content[value] for value in extra]
    options['added_tokens_decoder'] = tokens
    options.update(padding_side='left', truncation_side='right', add_bos_token=False,
                   add_eos_token=False, split_special_tokens=False)
    backend = Tokenizer.from_str(material.raw('tokenizer.json').decode('utf-8'))
    require(base.canonical(base.decode(backend.to_str())) == base.canonical(source_backend),
            'SMOLLM_V3_BACKEND_PARSE')
    tokenizer = PreTrainedTokenizerFast(tokenizer_object=backend, **options)
    # 5.10.2 adds exactly this identity processor to a null processor. Restore
    # the fixed original with the public backend API; no old loader is patched.
    expected_constructed = dict(source_backend, post_processor=IDENTITY_POST_PROCESSOR)
    require(base.canonical(base.decode(tokenizer.backend_tokenizer.to_str())) ==
            base.canonical(expected_constructed), 'SMOLLM_V3_CONSTRUCTOR_DELTA')
    tokenizer.backend_tokenizer.post_processor = None
    require(base.canonical(base.decode(tokenizer.backend_tokenizer.to_str())) ==
            base.canonical(source_backend), 'SMOLLM_V3_BACKEND_CHANGED')
    require({str(i): _token_value(token) for i, token in tokenizer.added_tokens_decoder.items()}
            == declared and list(map(str, tokenizer.extra_special_tokens)) == extra
            and tokenizer.special_tokens_map == {name: special[name]['content'] for name in
                ('bos_token', 'eos_token', 'pad_token', 'unk_token')}, 'SMOLLM_V3_SPECIAL_STATE')
    require(tokenizer.split_special_tokens is False
            and tokenizer.backend_tokenizer.encode_special_tokens is False
            and tokenizer.add_bos_token is False and tokenizer.add_eos_token is False
            and tokenizer.add_prefix_space is False and tokenizer.padding_side == 'left'
            and tokenizer.truncation_side == 'right' and tokenizer.model_max_length == 8192
            and tokenizer.clean_up_tokenization_spaces is False
            and tokenizer.chat_template == options['chat_template'], 'SMOLLM_V3_CALLER_DEFAULTS')
    require(len(tokenizer) == 49152 and tokenizer.bos_token_id == 1
            and tokenizer.eos_token_id == tokenizer.pad_token_id == 2, 'SMOLLM_V3_TOKEN_IDS')
    return LimitedTokenizer(tokenizer)


@dataclass(frozen=True, slots=True)
class DerivedModelInputs:
    """A declared configuration adapter, not a rewritten original manifest."""
    original: base.BaseMaterial
    config_raw: bytes

    def raw(self, name):
        return self.config_raw if name == 'config.json' else self.original.raw(name)

    def document(self, name):
        return base.decode(self.raw(name))


@dataclass(frozen=True, slots=True)
class CurrentBinding:
    environment_raw: bytes
    manifest_raw: bytes
    original_config_raw: bytes
    mapped_config_raw: bytes
    loaded_config_raw: bytes
    tokenizer_state_sha256: str


def load(directory):
    observed_environment = environment()
    import torch
    material = base.capture(directory, dict(legacy.PUBLIC_FILES), legacy.MODEL,
                            legacy.REVISION, legacy.WEIGHT_SHA)
    original = material.document('config.json')
    mapped = mapped_config(original)
    shapes = legacy.contract_module().architecture_shapes(legacy.architecture(original))
    tokenizer = tokenizer_from_material(material)
    model, inventory = base.model_from_material(DerivedModelInputs(material, mapped), shapes, torch)
    require(set(dict(model.named_parameters())) == set(shapes) and len(inventory) == 272
            and sum(value.numel() for value in model.parameters()) == 134515008
            and all(value.dtype == torch.float32 and value.device.type == 'cpu'
                    for value in model.parameters()), 'SMOLLM_V3_PARAMETER_INVENTORY')
    require(model.model.embed_tokens.weight.data_ptr() == model.lm_head.weight.data_ptr(),
            'SMOLLM_V3_TIED_EMBEDDINGS')
    model.eval()
    binding = CurrentBinding(base.canonical(observed_environment), material.manifest_raw,
        material.raw('config.json'), mapped, base.canonical(model.config.to_dict()),
        sha(tokenizer.state()))
    model._trnm_smollm_current_v3 = binding
    tokenizer._trnm_smollm_current_v3 = binding
    return model, tokenizer, shapes, inventory, material.manifest()


def readback(model, tokenizer, manifest):
    binding = getattr(model, '_trnm_smollm_current_v3', None)
    require(type(binding) is CurrentBinding and type(tokenizer) is LimitedTokenizer and
            tokenizer._trnm_smollm_current_v3 is binding, 'SMOLLM_V3_BINDING')
    require(base.canonical(environment()) == binding.environment_raw and
            base.canonical(manifest) == base.canonical(base.decode(binding.manifest_raw)),
            'SMOLLM_V3_CONTEXT_CHANGED')
    require(base.canonical(model.config.to_dict()) == binding.loaded_config_raw and
            model.config._attn_implementation == 'eager' and
            mapped_config(base.decode(binding.original_config_raw)) == binding.mapped_config_raw,
            'SMOLLM_V3_LOADED_CONFIG_CHANGED')
    require(sha(tokenizer.state()) == binding.tokenizer_state_sha256, 'SMOLLM_V3_TOKENIZER_CHANGED')
    return base.decode(binding.original_config_raw)


def observation_plan(manifest):
    return dict(schema='trnm-smollm-current-cpu-v3-observation-plan',
        runtime_profile_sha256=PROFILE_SHA256, runtime_source=sha(Path(__file__).read_bytes()),
        snapshot=legacy.identity(manifest), backend='cpu', input_tokens_max=128,
        generation_tokens=2, threads=1, seed=17, training_steps=1,
        recipes={'candidate': dict(kind='lora', learning_rate='0.002', initialization_seed=17)},
        tasks=legacy.tasks(), production_qualification=False, historical_profile_reassigned=False)


def make_contract(model, tokenizer, shapes, manifest):
    """Reuse the unchanged semantic constructor with a new caller/source ID.

    The old make_contract guard is not changed or given fabricated old runtime
    configuration. The original family supplies material/architecture constants;
    its historical execution qualification is not carried into this namespace.
    """
    original = readback(model, tokenizer, manifest)
    expected_shapes = legacy.contract_module().architecture_shapes(legacy.architecture(original))
    require(shapes == expected_shapes, 'SMOLLM_V3_CONTRACT_SHAPES')
    index = {name: legacy.tensor_descriptor(value)
             for name, value in legacy.backbone_tensors(model, shapes).items()}
    return legacy.contract_from_inventory(index, tokenizer.chat_template, original,
                                          manifest, observation_plan(manifest))


def decode_existing_caller(model, tokenizer, shapes, manifest, row):
    import torch
    require(type(row) is dict and row in legacy.tasks(), 'SMOLLM_V3_PUBLIC_FIXTURE')
    contract, _, cid = make_contract(model, tokenizer, shapes, manifest)
    return legacy.decode(model, tokenizer, row, contract, cid, observation_plan(manifest),
                         torch, torch.device('cpu'))


def main():
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--materials', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    model, tokenizer, shapes, inventory, manifest = load(args.materials)
    row = next(row for row in legacy.tasks() if row['partition'] == 'training')
    decoded = decode_existing_caller(model, tokenizer, shapes, manifest, row)
    result = dict(schema='trnm-smollm-current-cpu-v3-local-observation', environment=environment(),
        snapshot=manifest, tensor_count=len(inventory), decoded=decoded,
        production_qualification=False, proof_of_execution=False,
        historical_profile_reassigned=False, all_old_runtime_callers_migrated=False)
    with Path(args.output).open('x') as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()
