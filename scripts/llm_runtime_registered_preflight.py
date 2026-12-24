"""Read-only source/material/plan preflight for the registered public pilot.

This is local run preparation, not independent custody, a reservation, or model
execution. The original ledger remains the only owner of its spending counter.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat
import sys

SCHEMA = 'llm-runtime-registered-source-preflight-v1'
FIELD = 'registered_source_preflight'
MAX_SOURCE = 4 * 1024 * 1024
SOURCES = (
    'scripts/llm_runtime_pilot.py',
    'scripts/llm_runtime_registered_preflight.py',
    'scripts/llm_runtime_trial_ledger.py',
    'scripts/llm_runtime_assessment.py',
    'scripts/llm_parent_material.py',
    'scripts/llm_base_material.py',
    'scripts/llm_runtime_parent_step.py',
    'scripts/llm_runtime_exit_observation.py',
    'scripts/llm_runtime_exit_subset_observation.py',
    'scripts/llm_runtime_exit_worker_observation.py',
    'scripts/llm_runtime_rss_diagnostics.py',
    'formal/pon-nakamoto-v1/llm_adapter_contract.py',
    'formal/pon-nakamoto-v1/contract_wire.py',
    'config/pon/model-family-smollm2-135m-v1.json',
    'config/pon/ledger-v1.json',
    'config/pon/work-profile-v1.json',
    'config/pon/model-family-v1.json',
    'config/pon/devnet-v1.json',
    'config/pon/evaluation-round-v1.json',
)


def need(value, code):
    if not value:
        raise ValueError(code)


def root_identity(root):
    root = Path(root).absolute()
    need(root.resolve(strict=True) == root and root.is_dir(),
         'RUNTIME_PREFLIGHT_SOURCE_ROOT')
    info = root.stat()
    # Keep the local root binding opaque in the plan; not a global trust anchor.
    token = hashlib.sha256(os.fsencode(root) + b'\0' + str(info.st_dev).encode()
                           + b':' + str(info.st_ino).encode()).hexdigest()
    return root, token


def source_bytes(root, name):
    path = root / name
    try:
        need(path.resolve(strict=True) == path, 'RUNTIME_PREFLIGHT_SOURCE_PATH:' + name)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError as error:
        raise ValueError('RUNTIME_PREFLIGHT_SOURCE_MISSING:' + name) from error
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= MAX_SOURCE,
             'RUNTIME_PREFLIGHT_SOURCE_EXTENT:' + name)
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(MAX_SOURCE + 1)
        after = os.fstat(fd)
        identity = lambda value: (value.st_dev, value.st_ino, value.st_size,
                                  value.st_mtime_ns, value.st_ctime_ns)
        need(len(raw) == before.st_size and identity(before) == identity(after)
             and identity(after) == identity(path.stat(follow_symlinks=False)),
             'RUNTIME_PREFLIGHT_SOURCE_CHANGED:' + name)
        return raw
    finally:
        os.close(fd)


def source_capture(root):
    raw = {name: source_bytes(root, name) for name in SOURCES}
    return raw, {name: {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()}
                 for name, value in raw.items()}


def actual_modules(runtime, root, raw, config):
    contract = runtime.contract_module()
    wire = sys.modules.get('contract_wire')
    for module, name in ((contract, 'formal/pon-nakamoto-v1/llm_adapter_contract.py'),
                         (wire, 'formal/pon-nakamoto-v1/contract_wire.py')):
        need(module is not None and Path(module.__file__).absolute() == root / name
             and Path(module.__file__).resolve(strict=True) == root / name,
             'RUNTIME_PREFLIGHT_IMPORT_ORIGIN:' + name)
    # Read the very same captured source config bytes and compare their decoded
    # values to the original imported oracle's actual configuration.
    configs = {name: __import__('json').loads(raw['config/pon/' + name],
                                          object_pairs_hook=wire.unique)
               for name in ('ledger-v1.json', 'work-profile-v1.json',
                            'model-family-v1.json', 'devnet-v1.json',
                            'evaluation-round-v1.json')}
    need(wire.SCHEMA == configs['ledger-v1.json'] and
         wire.WORK_PROFILE == configs['work-profile-v1.json'] and
         wire.MODEL_FAMILY == configs['model-family-v1.json'],
         'RUNTIME_PREFLIGHT_IMPORTED_CONFIG')
    policy = os.environ.get('TRNM_PON_EVALUATION_POLICY', 'legacy-first-two-v3')
    params = configs['devnet-v1.json']
    if policy == 'closed-round-all-eligible-min-v1':
        rule = configs['evaluation-round-v1.json']
        need(rule['id'] == policy and rule['production_activation'] is False,
             'RUNTIME_PREFLIGHT_EVALUATION_POLICY')
        params.update(rule['genesis_overrides'])
        params['evaluation_policy_hash'] = wire.H('evaluation-policy', wire.canonical(rule)).hex()
    else:
        need(policy == 'legacy-first-two-v3', 'RUNTIME_PREFLIGHT_EVALUATION_POLICY')
    need(wire.PARAMS == params and wire.NETWORK == wire.H('network', params['chain_label'].encode())
         and wire.PARAMETER_HASH == wire.H('parameters', wire.canonical(params),
              wire.canonical(wire.SCHEMA), wire.canonical(wire.WORK_PROFILE),
              wire.canonical(wire.MODEL_FAMILY)), 'RUNTIME_PREFLIGHT_IMPORTED_PARAMETERS')
    architecture = runtime.architecture(config)
    shapes = contract.architecture_shapes(architecture)
    need(type(shapes) is dict and len(shapes) == 272, 'RUNTIME_PREFLIGHT_ARCHITECTURE_SHAPES')
    return {'architecture': runtime.identity(architecture),
            'architecture_shapes': runtime.identity(shapes),
            'architecture_shape_count': len(shapes),
            'wire_policy': policy, 'wire_network': wire.NETWORK.hex(),
            'wire_parameters': wire.PARAMETER_HASH.hex()}


def common(runtime, plan, manifest, config):
    root, token = root_identity(runtime.REPOSITORY)
    raw, sources = source_capture(root)
    need(Path(runtime.__file__).absolute() == root / SOURCES[0] and
         sources[SOURCES[0]]['sha256'] == plan['runtime_source'] and
         sources['config/pon/model-family-smollm2-135m-v1.json']['sha256'] ==
         plan['model_family_configuration_sha256'], 'RUNTIME_PREFLIGHT_SOURCE_PLAN')
    need(runtime.identity(manifest) == plan['snapshot'], 'RUNTIME_PREFLIGHT_MATERIAL_PLAN')
    observed = actual_modules(runtime, root, raw, config)
    after_root, after_token = root_identity(runtime.REPOSITORY)
    _, after = source_capture(after_root)
    need(after_root == root and after_token == token and after == sources,
         'RUNTIME_PREFLIGHT_SOURCE_CHANGED')
    return dict(schema=SCHEMA, root_identity=token, sources=sources,
                material_identity=runtime.identity(manifest),
                model_config_identity=runtime.identity(config), **observed)


def plan_without_preflight(plan):
    return {name: value for name, value in plan.items() if name != FIELD}


def capture(runtime, plan, manifest, config):
    need(FIELD not in plan, 'RUNTIME_PREFLIGHT_ALREADY_BOUND')
    row = common(runtime, plan, manifest, config)
    loader = dict(plan, threads=1)
    row.update(main_plan=runtime.identity(plan), one_thread_loader_plan=runtime.identity(loader))
    return row


def verify_child(runtime, plan, manifest, config, phase, role):
    expected = plan.get(FIELD)
    need(type(expected) is dict and set(expected) == {
        'schema', 'root_identity', 'sources', 'material_identity', 'model_config_identity',
        'architecture', 'architecture_shapes', 'architecture_shape_count', 'wire_policy',
        'wire_network', 'wire_parameters', 'main_plan', 'one_thread_loader_plan'},
        'RUNTIME_PREFLIGHT_REQUIRED')
    current = runtime.identity(plan_without_preflight(plan))
    need(current == expected['main_plan'] or
         (current == expected['one_thread_loader_plan'] and phase == 'loader'
          and role == 'current-backbone' and plan['threads'] == 1),
         'RUNTIME_PREFLIGHT_CHILD_PLAN')
    actual = common(runtime, plan, manifest, config)
    need(actual == {name: value for name, value in expected.items()
                    if name not in ('main_plan', 'one_thread_loader_plan')},
         'RUNTIME_PREFLIGHT_CHILD_BINDING')
    return actual
