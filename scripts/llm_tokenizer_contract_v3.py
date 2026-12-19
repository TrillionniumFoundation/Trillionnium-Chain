"""Explicit captured-backend tokenizer contract; no legacy loader replacement.

The v3 profile is opt-in and qualified only against the two named dependency
versions below. A GPT2 class label selects the already admitted fast wrapper,
not a BPE reconstruction. The complete captured tokenizer backend is retained,
with the declared added tokens and an identity post-processor when absent.
Special-map objects are assertions over already captured full added-token
metadata: content is required, every present attribute must match exactly,
and omitted attributes never come from Transformers defaults.

This is a local material/semantic binding, not model admission, FinalUse,
signature verification, a sandbox, or a replacement for a v1 or v2 signed contract.
The object is single-owner; concurrent mutation/use is outside this interface.
"""

from dataclasses import dataclass
import hashlib

import llm_base_material as base


PROFILE = 'trnm-captured-backend-gpt2-asserted-special-map-v3'
CONTRACT_SCHEMA = 'trnm-tokenizer-material-and-semantics-contract-v3'
STATE_SCHEMA = 'trnm-tokenizer-backend-and-wrapper-state-v3'
STATE_DOMAIN = b'trnm-tokenizer-loaded-state-v3\x00'
CONTRACT_DOMAIN = b'trnm-tokenizer-material-and-semantics-contract-v3\x00'
QUALIFIED_VERSIONS = {'transformers': '5.17.0', 'tokenizers': '0.23.1'}
_NAMED = ('bos_token', 'eos_token', 'unk_token', 'sep_token', 'pad_token',
          'cls_token', 'mask_token')
_TOKEN_KEYS = frozenset(('content', 'single_word', 'lstrip', 'rstrip',
                         'normalized', 'special'))
_OPTIONS = frozenset(('tokenizer_class', 'added_tokens_decoder', 'bos_token',
    'eos_token', 'unk_token', 'sep_token', 'pad_token', 'cls_token', 'mask_token',
    'additional_special_tokens', 'extra_special_tokens', 'chat_template',
    'model_max_length', 'add_prefix_space', 'clean_up_tokenization_spaces',
    'vocab_size', 'padding_side', 'truncation_side', 'split_special_tokens',
    'model_input_names', 'errors'))
_BACKEND_KEYS = frozenset(('version', 'truncation', 'padding', 'added_tokens',
    'normalizer', 'pre_tokenizer', 'post_processor', 'decoder', 'model'))


def _require(condition, code):
    if not condition:
        raise ValueError(code)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _hash(domain, raw):
    return _sha(domain + raw)


def _versions():
    import tokenizers
    import transformers
    observed = {'transformers': transformers.__version__,
                'tokenizers': tokenizers.__version__}
    _require(observed == QUALIFIED_VERSIONS, 'TOKENIZER_V3_DEPENDENCY_VERSION')
    return observed


def _pins(public_files, weight_sha):
    pins = dict(public_files)
    _require(1 <= len(pins) <= 16, 'TOKENIZER_V3_MATERIAL_SPEC')
    for name, pair in pins.items():
        _require(isinstance(name, str) and name not in ('', '.', '..')
                 and '/' not in name and '\\' not in name,
                 'TOKENIZER_V3_MATERIAL_SPEC')
        _require(isinstance(pair, (tuple, list)) and len(pair) == 2,
                 'TOKENIZER_V3_MATERIAL_SPEC')
        size, digest = pair
        _require(type(size) is int and 0 < size <= base.MAX_MATERIAL_BYTES
                 and isinstance(digest, str) and len(digest) == 64
                 and all(c in '0123456789abcdef' for c in digest),
                 'TOKENIZER_V3_MATERIAL_SPEC')
        pins[name] = (size, digest)
    _require(sum(p[0] for p in pins.values()) <= base.MAX_MATERIAL_BYTES,
             'TOKENIZER_V3_MATERIAL_SPEC')
    _require({'model.safetensors', 'tokenizer.json', 'tokenizer_config.json',
              'special_tokens_map.json'} <= set(pins)
             and pins['model.safetensors'][1] == weight_sha,
             'TOKENIZER_V3_MATERIAL_SPEC')
    return pins


def _verify_captured(material, pins, model, revision):
    """BaseMaterial is immutable data, not an admission capability."""
    _require(type(material) is base.BaseMaterial
             and type(material.manifest_raw) is bytes
             and 0 < len(material.manifest_raw) <= base.MAX_MANIFEST_BYTES
             and type(material.files) is tuple,
             'TOKENIZER_V3_MATERIAL')
    manifest = material.manifest()
    _require(isinstance(manifest, dict) and manifest.get('model') == model
             and manifest.get('revision') == revision,
             'TOKENIZER_V3_MATERIAL')
    members = manifest.get('files')
    _require(isinstance(members, dict) and set(members) == set(pins),
             'TOKENIZER_V3_MATERIAL')
    _require(len(material.files) == len(pins)
             and all(type(pair) is tuple and len(pair) == 2
                     and isinstance(pair[0], str) and type(pair[1]) is bytes
                     for pair in material.files), 'TOKENIZER_V3_MATERIAL')
    files = dict(material.files)
    _require(len(files) == len(material.files) and set(files) == set(pins),
             'TOKENIZER_V3_MATERIAL')
    for name, (size, digest) in pins.items():
        member = members[name]
        _require(isinstance(member, dict) and type(member.get('size')) is int
                 and member.get('size') == size
                 and member.get('sha256') == digest
                 and member.get('revision') == revision
                 and len(files[name]) == size and _sha(files[name]) == digest,
                 'TOKENIZER_V3_MATERIAL')


def _options(material):
    options = material.document('tokenizer_config.json')
    _require(isinstance(options, dict) and set(options) <= _OPTIONS,
             'TOKENIZER_V3_UNSUPPORTED_OPTION')
    _require(options.get('tokenizer_class') in ('GPT2Tokenizer', 'GPT2TokenizerFast'),
             'TOKENIZER_V3_WRAPPER_CLASS')
    _require(type(options.get('model_max_length')) is int
             and 0 < options['model_max_length'] <= 2**31 - 1,
             'TOKENIZER_V3_WRAPPER_OPTION')
    for key in ('add_prefix_space', 'clean_up_tokenization_spaces',
                'split_special_tokens'):
        _require(options.get(key, False) is False, 'TOKENIZER_V3_WRAPPER_OPTION')
    _require(options.get('padding_side', 'left') == 'left'
             and options.get('truncation_side', 'right') == 'right'
             and options.get('errors', 'replace') == 'replace'
             and options.get('model_input_names', ['input_ids', 'attention_mask'])
                 == ['input_ids', 'attention_mask'], 'TOKENIZER_V3_WRAPPER_OPTION')
    _require(isinstance(options.get('chat_template'), str)
             and options['chat_template'], 'TOKENIZER_V3_CHAT_TEMPLATE')
    _require(not ('additional_special_tokens' in options
                  and 'extra_special_tokens' in options),
             'TOKENIZER_V3_SPECIAL_TOKENS')
    declared = options.get('added_tokens_decoder')
    _require(isinstance(declared, dict) and declared, 'TOKENIZER_V3_ADDED_TOKENS')
    by_content = {}
    for index, token in declared.items():
        _require(isinstance(index, str) and index.isascii() and index.isdecimal()
                 and index == str(int(index)) and int(index) <= 2**32 - 1,
                 'TOKENIZER_V3_ADDED_TOKENS')
        _require(isinstance(token, dict) and set(token) == _TOKEN_KEYS
                 and isinstance(token['content'], str) and token['content']
                 and all(type(token[k]) is bool for k in _TOKEN_KEYS - {'content'})
                 and token['content'] not in by_content, 'TOKENIZER_V3_ADDED_TOKENS')
        by_content[token['content']] = token
    for name in _NAMED:
        value = options.get(name)
        _require(value is None or (isinstance(value, str) and value in by_content
                 and by_content[value]['special']), 'TOKENIZER_V3_SPECIAL_TOKENS')
    _require(all(isinstance(options.get(name), str) for name in
                 ('bos_token', 'eos_token', 'unk_token', 'pad_token')),
             'TOKENIZER_V3_SPECIAL_TOKENS')
    extras = options.get('extra_special_tokens', options.get('additional_special_tokens', []))
    _require(isinstance(extras, list)
             and all(isinstance(t, str) and t in by_content
                     and by_content[t]['special'] for t in extras)
             and len(set(extras)) == len(extras),
             'TOKENIZER_V3_SPECIAL_TOKENS')
    special = material.document('special_tokens_map.json')
    _require(isinstance(special, dict)
             and set(special) <= set(_NAMED) | {'additional_special_tokens', 'extra_special_tokens'},
             'TOKENIZER_V3_SPECIAL_MAP')
    for key, value in special.items():
        if key in ('additional_special_tokens', 'extra_special_tokens'):
            _require(value == extras, 'TOKENIZER_V3_SPECIAL_MAP')
        else:
            if isinstance(value, dict):
                _require('content' in value and set(value) <= _TOKEN_KEYS
                         and type(value['content']) is str
                         and all(type(v) is bool for k, v in value.items()
                                 if k != 'content'), 'TOKENIZER_V3_SPECIAL_MAP')
                declared_token = by_content.get(value['content'])
                _require(declared_token is not None
                         and all(declared_token[k] == v for k, v in value.items()),
                         'TOKENIZER_V3_SPECIAL_MAP')
                # A partial map may only refer to metadata already present in
                # the captured backend. Do not obtain an omitted field from
                # HF defaults or construct an unpinned replacement document.
                original = material.document('tokenizer.json')
                added = original.get('added_tokens') if type(original) is dict else None
                _require(type(added) is list, 'TOKENIZER_V3_SPECIAL_MAP_BACKEND')
                matches = [t for t in added if type(t) is dict
                           and t.get('content') == value['content']]
                _require(len(matches) == 1 and set(matches[0]) == _TOKEN_KEYS | {'id'}
                         and type(matches[0]['id']) is int
                         and all(type(matches[0][k]) is bool
                                 for k in _TOKEN_KEYS - {'content'}),
                         'TOKENIZER_V3_SPECIAL_MAP_BACKEND')
                declared_index = next(k for k, v in declared.items()
                                      if v['content'] == value['content'])
                _require(matches[0] == dict(declared_token, id=int(declared_index)),
                         'TOKENIZER_V3_SPECIAL_MAP_BACKEND')
                value = value['content']
            _require(value == options.get(key), 'TOKENIZER_V3_SPECIAL_MAP')
    return options, extras


def _expected_backend(material, options):
    """Compose through Tokenizers only, independently of HF class conversion."""
    from tokenizers import AddedToken, Tokenizer, processors
    raw = material.document('tokenizer.json')
    _require(isinstance(raw, dict) and set(raw) == _BACKEND_KEYS
             and raw['version'] == '1.0' and raw['padding'] is None
             and raw['truncation'] is None, 'TOKENIZER_V3_BACKEND_PROFILE')
    backend = Tokenizer.from_str(material.raw('tokenizer.json').decode('utf-8'))
    before = base.decode(backend.to_str())
    existing = {t['id']: t for t in before['added_tokens']}
    tokens = []
    for key, token in sorted(options['added_tokens_decoder'].items(), key=lambda item: int(item[0])):
        index = int(key)
        _require(index not in existing or existing[index] == dict(token, id=index),
                 'TOKENIZER_V3_ADDED_TOKEN_CONFLICT')
        tokens.append(AddedToken(**token))
    backend.add_tokens(tokens)
    for key, token in options['added_tokens_decoder'].items():
        _require(backend.token_to_id(token['content']) == int(key),
                 'TOKENIZER_V3_ADDED_TOKEN_ID')
    if backend.post_processor is None:
        backend.post_processor = processors.TemplateProcessing(
            single='$A', pair='$A $B:1', special_tokens=[])
    backend.encode_special_tokens = False
    if 'vocab_size' in options:
        _require(type(options['vocab_size']) is int
                 and options['vocab_size'] == backend.get_vocab_size(),
                 'TOKENIZER_V3_VOCAB_SIZE')
    return base.decode(backend.to_str())


def _state(tokenizer):
    """Complete serialized backend and the wrapper fields admitted by PROFILE.

    This deliberately does not claim to enumerate arbitrary Python object
    state, method replacements, concurrent mutations, or unsupported HF APIs.
    """
    return base.canonical({
        'schema': STATE_SCHEMA,
        'wrapper_class': f'{type(tokenizer).__module__}.{type(tokenizer).__qualname__}',
        'backend': base.decode(tokenizer.backend_tokenizer.to_str()),
        'backend_encode_special_tokens': tokenizer.backend_tokenizer.encode_special_tokens,
        'wrapper': {
            'named_special_tokens': {key: getattr(tokenizer, key) for key in _NAMED},
            'named_special_token_ids': {key: getattr(tokenizer, key + '_id') for key in _NAMED},
            'extra_special_tokens': [str(t) for t in tokenizer.extra_special_tokens],
            'extra_special_token_ids': list(tokenizer.extra_special_tokens_ids),
            'all_special_tokens': list(tokenizer.all_special_tokens),
            'all_special_ids': list(tokenizer.all_special_ids),
            'model_input_names': list(tokenizer.model_input_names),
            'model_max_length': tokenizer.model_max_length,
            'padding_side': tokenizer.padding_side,
            'truncation_side': tokenizer.truncation_side,
            'clean_up_tokenization_spaces': tokenizer.clean_up_tokenization_spaces,
            'split_special_tokens': tokenizer.split_special_tokens,
            'add_bos_token': tokenizer.add_bos_token,
            'add_eos_token': tokenizer.add_eos_token,
            'add_prefix_space': tokenizer.add_prefix_space,
            'chat_template': tokenizer.chat_template,
        },
    })


@dataclass(frozen=True, slots=True)
class CapturedTokenizerV3:
    """Checked local interface. Public receipt bytes never grant execution rights."""
    _tokenizer: object
    _state_raw: bytes
    contract_raw: bytes

    def check(self):
        _require(_state(self._tokenizer) == self._state_raw,
                 'TOKENIZER_V3_STATE_CHANGED')
        return _hash(STATE_DOMAIN, self._state_raw)

    def state(self):
        self.check()
        return base.decode(self._state_raw)

    def contract(self):
        self.check()
        return base.decode(self.contract_raw)

    def contract_hash(self):
        self.check()
        return _hash(CONTRACT_DOMAIN, self.contract_raw)

    def encode(self, text, *, add_special_tokens=False):
        _require(isinstance(text, str) and type(add_special_tokens) is bool,
                 'TOKENIZER_V3_ENCODE_ARGUMENT')
        self.check()
        result = self._tokenizer.encode(text, add_special_tokens=add_special_tokens)
        self.check()
        return result

    def decode(self, ids, *, skip_special_tokens=False):
        _require(isinstance(ids, (list, tuple)) and type(skip_special_tokens) is bool
                 and all(type(i) is int and i >= 0 for i in ids),
                 'TOKENIZER_V3_DECODE_ARGUMENT')
        self.check()
        result = self._tokenizer.decode(ids, skip_special_tokens=skip_special_tokens,
                                       clean_up_tokenization_spaces=False)
        self.check()
        return result

    def render_chat(self, messages, *, add_generation_prompt=False):
        _require(isinstance(messages, list) and messages
                 and type(add_generation_prompt) is bool
                 and all(isinstance(m, dict) and set(m) == {'role', 'content'}
                         and isinstance(m['role'], str) and isinstance(m['content'], str)
                         for m in messages), 'TOKENIZER_V3_CHAT_ARGUMENT')
        self.check()
        result = self._tokenizer.apply_chat_template(messages, tokenize=False,
                    add_generation_prompt=add_generation_prompt)
        self.check()
        return result


def _load_checked(material, pins, model, revision, weight_sha):
    versions = _versions()
    options, extras = _options(material)
    expected = _expected_backend(material, options)
    tokenizer = base.tokenizer_from_material(material)
    _require(base.decode(tokenizer.backend_tokenizer.to_str()) == expected,
             'TOKENIZER_V3_BACKEND_CHANGED')
    _require(all(getattr(tokenizer, key) == options.get(key) for key in _NAMED)
             and [str(t) for t in tokenizer.extra_special_tokens] == extras
             and tokenizer.chat_template == options['chat_template']
             and tokenizer.model_max_length == options['model_max_length']
             and tokenizer.padding_side == 'left' and tokenizer.truncation_side == 'right'
             and tokenizer.model_input_names == ['input_ids', 'attention_mask']
             and tokenizer.clean_up_tokenization_spaces is False
             and tokenizer.split_special_tokens is False
             and tokenizer.add_bos_token is False and tokenizer.add_eos_token is False
             and tokenizer.add_prefix_space is False,
             'TOKENIZER_V3_WRAPPER_CHANGED')
    state_raw = _state(tokenizer)
    contract = {
        'schema': CONTRACT_SCHEMA, 'profile': PROFILE,
        'backend_authority': 'complete-captured-tokenizer-json-with-declared-token-metadata',
        'absent_post_processor': 'identity-single-A-pair-A-B-type1',
        'class_label_policy': 'admitted-wrapper-only-no-model-or-pretokenizer-conversion',
        'special_map_policy': 'content-required-present-attributes-exact-omissions-from-full-captured-backend-only',
        'source_class_label': options['tokenizer_class'],
        'versions': versions, 'model': model, 'revision': revision,
        'weight_sha256': weight_sha, 'manifest_sha256': _sha(material.manifest_raw),
        'files': {name: {'bytes': size, 'sha256': digest}
                  for name, (size, digest) in sorted(pins.items())},
        'loaded_state_sha256': _hash(STATE_DOMAIN, state_raw),
        'execution_or_final_use_authority': False,
        'legacy_contract_compatibility_claimed': False,
    }
    return CapturedTokenizerV3(tokenizer, state_raw, base.canonical(contract))


def from_material(material, *, profile, public_files, model, revision, weight_sha):
    """Verify a complete immutable capture against externally selected file pins."""
    _require(profile == PROFILE, 'TOKENIZER_V3_PROFILE')
    pins = _pins(public_files, weight_sha)
    _verify_captured(material, pins, model, revision)
    return _load_checked(material, pins, model, revision, weight_sha)


def from_directory(directory, *, profile, public_files, model, revision, weight_sha):
    """Capture the entire material roster once, then use the same v3 semantics.

    Path loading does not invoke AutoTokenizer or reopen materials after capture.
    The original descriptor-bound capture validates every pinned member, not
    only the tokenizer subset. Pins select bytes, not deployment authority.
    """
    _require(profile == PROFILE, 'TOKENIZER_V3_PROFILE')
    pins = _pins(public_files, weight_sha)
    material = base.capture(directory, pins, model, revision, weight_sha)
    return _load_checked(material, pins, model, revision, weight_sha)
