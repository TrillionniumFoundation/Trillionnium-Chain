"""Research reader with decoded data reused only within one strict verification.

Pinned contract and numerical-reader source execute in private module namespaces.
Public modules are not patched. Cached decoded values become reusable only after
the original strict task validator has returned successfully in this same call.
"""
import builtins
from contextvars import ContextVar
import hashlib
from pathlib import Path
import sys
import types

import pft_field_contract_v1 as public_contract

RESEARCH_SCHEMA = 'trnm.pft.research-numpy-readback-context.v1'
RESEARCH_PROFILE = 'trnm.pft.research.numpy-per-call-decoded-context.v1'
CONTRACT_SHA = 'fe4b26665081ca6133c30ee445af4272d762aa6a6d5ca9ee33d410cb87ee8c15'
READER_SHA = '1abe6707e0c1184888a78001aa7447fa108ce741dba13bfaec3cf08974ea4fc6'
HERE = Path(__file__).resolve().parent
CHAIN = HERE.parents[2]
CONTRACT_PATH = CHAIN/'scripts/pft_field_contract_v1.py'
READER_PATH = HERE.parent/'vector_readback_study_v1/vector_readback_v1.py'
_CALL_CONTEXT = ContextVar('pft_research_decoded_call_context', default=None)


def _load_pinned(path, expected, name, private_contract=None):
    source = path.read_bytes()
    public_contract.require(hashlib.sha256(source).hexdigest() == expected,
                            'PFT_CONTEXT_SOURCE_PIN_CHANGED')
    module = types.ModuleType(name)
    module.__file__ = str(path)
    if private_contract is not None:
        original_import = builtins.__import__

        def import_private(name, globals=None, locals=None, fromlist=(), level=0):
            if name == 'pft_field_contract_v1' and level == 0:
                return private_contract
            return original_import(name, globals, locals, fromlist, level)

        module.__dict__['__builtins__'] = dict(vars(builtins), __import__=import_private)
    previous = sys.modules.get(name)
    sys.modules[name] = module
    try:
        exec(compile(source, str(path), 'exec'), module.__dict__)
    finally:
        if previous is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = previous
    return module


_CONTRACT = _load_pinned(CONTRACT_PATH, CONTRACT_SHA, '_pft_context_contract_'+CONTRACT_SHA)
_ORIGINAL_DECODE = _CONTRACT.decode
_ORIGINAL_VALIDATE = _CONTRACT.validate_task


def _decode_current_call(raw):
    context = _CALL_CONTEXT.get()
    if context is None:
        return _ORIGINAL_DECODE(raw)
    context['requested_decode_calls'] += 1
    if type(raw) is bytes and context['validation_complete'] and raw in context['decoded']:
        context['post_validation_cache_hits'] += 1
        return context['decoded'][raw]
    parsed = _ORIGINAL_DECODE(raw)
    context['actual_json_parses'] += 1
    if type(raw) is bytes:
        context['decoded'][raw] = parsed
    return parsed


def _validate_current_call(*args, **kwargs):
    context = _CALL_CONTEXT.get()
    result = _ORIGINAL_VALIDATE(*args, **kwargs)
    if context is not None:
        context['strict_validation_calls'] += 1
        context['validation_complete'] = True
    return result


_CONTRACT.decode = _decode_current_call
_CONTRACT.validate_task = _validate_current_call
_READER = _load_pinned(READER_PATH, READER_SHA, '_pft_context_reader_'+READER_SHA, _CONTRACT)


def verify_result_vector(task, result_raw):
    """Run all original checks, reusing successful task parsing in this call only."""
    public_contract.require(type(task) is public_contract.ValidatedTask, 'PFT_FIELD_VALIDATED_TASK')
    private_task = _CONTRACT.ValidatedTask(task.manifest_raw, task.expected_manifest_sha256, task.payloads)
    context = dict(decoded={}, validation_complete=False, requested_decode_calls=0,
                   actual_json_parses=0, post_validation_cache_hits=0, strict_validation_calls=0)
    token = _CALL_CONTEXT.set(context)
    try:
        report = _READER.verify_result_vector(private_task, result_raw)
        public_contract.require(context['strict_validation_calls'] == 1 and context['validation_complete'],
                                'PFT_CONTEXT_STRICT_VALIDATION_REQUIRED')
        report['schema'] = RESEARCH_SCHEMA
        report['scientific_result']['verifier_profile'] = RESEARCH_PROFILE
        report['decoded_context_reuse'] = dict(
            scope='current-call-after-successful-original-strict-validation',
            requested_decode_calls=context['requested_decode_calls'],
            actual_json_parses=context['actual_json_parses'],
            post_validation_cache_hits=context['post_validation_cache_hits'],
            strict_validation_calls=context['strict_validation_calls'],
            context_entries=len(context['decoded']), cross_request_cache=False,
            public_modules_patched=False, contract_source_sha256=CONTRACT_SHA,
            numerical_reader_source_sha256=READER_SHA)
        return report
    finally:
        context['decoded'].clear()
        _CALL_CONTEXT.reset(token)
