#!/usr/bin/env python3
"""Explicit source-bound CPU Transformers and Torch security-upgrade research, no owner admission.

Only the independently pinned public SmolLM material is admitted by the
original fixed-class loader. No arbitrary model, remote code, installation,
selection, independent evaluation, or public reward is authorized here.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import llm_python_runtime_torch213_profile as python_runtime
import llm_runtime_pilot as runtime
import llm_inherited_runtime as inherited
import llm_runtime_v5_contract_candidate as contract_candidate

LOCK = ROOT / 'scripts/ci/model-runtime-cpu-security-525-torch213-x64.lock.txt'
LOCK_SHA = '55baf0e87d80078bdb43fec212afc07f5a571e5a6625caa34a79fc549de83c52'
PROFILE = 'trnm-transformers-525-torch213-cpu-x64-public-research-v1'
TORCH_URL = 'https://download-r2.pytorch.org/whl/cpu/torch-2.13.0%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl'


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    return python_runtime.file_digest(path)[0]


def normalized(name):
    return re.sub(r'[-_.]+', '-', name).lower()


def wheel_lock():
    require(digest(LOCK) == LOCK_SHA, 'SECURITY_PROFILE_LOCK_DRIFT')
    expected = {}
    for line in LOCK.read_text().splitlines():
        if not line or line.startswith('#'):
            continue
        spec, sep, sha = line.partition(' --hash=sha256:')
        require(sep and re.fullmatch('[0-9a-f]{64}', sha) is not None, 'SECURITY_WHEEL_LOCK')
        if spec == 'torch @ ' + TORCH_URL:
            name, version = 'torch', '2.13.0+cpu'
        else:
            name, sep, version = spec.partition('==')
            require(sep and name and version, 'SECURITY_WHEEL_LOCK')
        name = normalized(name)
        require(name not in expected, 'SECURITY_WHEEL_LOCK_DUPLICATE')
        expected[name] = [version, sha]
    require(len(expected) == 50 and expected['transformers'][0] == '5.25.0',
            'SECURITY_WHEEL_LOCK_ROSTER')
    return expected


def verify_install(path, expected_sha):
    require(platform.machine() == 'x86_64' and sys.platform == 'linux'
            and sys.version_info[:2] == (3, 12), 'SECURITY_PLATFORM')
    expected = wheel_lock()
    require(digest(path) == expected_sha, 'SECURITY_INSTALL_REPORT_IDENTITY')
    report = runtime.read_json(path)
    actual = {}
    for row in report['install']:
        meta, download = row['metadata'], row['download_info']
        package = normalized(meta['name'])
        require(package not in actual, 'SECURITY_INSTALL_DUPLICATE')
        actual[package] = [meta['version'], download['archive_info']['hashes']['sha256']]
    require(actual == expected, 'SECURITY_INSTALL_WHEEL_ROSTER')
    installed = {}
    for dist in importlib.metadata.distributions():
        package = normalized(dist.metadata['Name'])
        require(package not in installed, 'SECURITY_INSTALLED_DUPLICATE')
        installed[package] = dist.version
    pip = installed.pop('pip', None)
    require(installed == {k: v[0] for k, v in expected.items()}, 'SECURITY_INSTALLED_VERSIONS')
    return dict(locked_packages=len(expected), bootstrap_pip_version=pip)


def project_pins():
    paths = sorted((ROOT / 'scripts').glob('llm_*.py'))
    paths += [ROOT / name for name in (
        'formal/pon-nakamoto-v1/contract_wire.py',
        'formal/pon-nakamoto-v1/llm_adapter_contract.py',
        'config/pon/devnet-v1.json', 'config/pon/ledger-v1.json',
        'config/pon/model-family-v1.json', 'config/pon/work-profile-v1.json',
        'config/pon/model-family-smollm2-135m-v1.json',
        'scripts/ci/model-runtime-cpu-security-525-torch213-x64.lock.txt',
    )]
    return {str(path): digest(path) for path in paths}


def profile(pins):
    return runtime.identity(dict(schema=PROFILE, wheel_lock_sha256=LOCK_SHA,
        sources={str(Path(k).relative_to(ROOT)): v for k, v in pins.items()},
        target='linux-x86_64-cp312-cpu'))


def make_plan(args, pins):
    inputs_raw = runtime.read_json(args.input)
    require(digest(args.input) == args.input_sha256, 'SECURITY_INPUT_PIN')
    manifest, _ = runtime.verify_materials(args.materials)
    pilot = runtime.experiment_plan(manifest, threads=4, steps=10)
    pilot['runtime_source'] = profile(pins)
    prior = None
    if args.mode == 'train':
        pilot['tasks'] = inherited.training_rows(inputs_raw)
        require(args.parent is None, 'SECURITY_FRESH_BOOTSTRAP_ONLY')
    else:
        require(args.parent is not None and digest(args.parent) == args.parent_sha256,
                'SECURITY_PARENT_PIN')
        prior = inherited.validate_parent(runtime.read_json(args.parent))
        inherited.read_parent(prior)
        require(inputs_raw['schema'] == 'hepta-smollm-inference-input-v1'
                and inputs_raw['request_id'] == args.operation_id, 'SECURITY_INFERENCE_INPUT')
    runtime.validate_plan(pilot)
    return dict(schema=PROFILE, profile=profile(pins), mode=args.mode,
                operation_id=args.operation_id, inputs=inputs_raw, input_sha256=args.input_sha256,
                parent=prior, pilot=pilot, install_report_sha256=args.install_report_sha256,
                snapshot_sha256=args.runtime_snapshot_sha256, source_pins=pins,
                authority=inherited.NO_AUTHORITY)


def child(args):
    require(digest(args.plan) == args.plan_sha256, 'SECURITY_PLAN_PIN')
    value = python_runtime.load_snapshot(args.runtime_snapshot, args.runtime_snapshot_sha256)
    python_runtime.configure(value)
    python_runtime.verify_files(value)
    pins = project_pins()
    plan = runtime.read_json(args.plan)
    require(plan['source_pins'] == pins and plan['profile'] == profile(pins)
            and plan['pilot']['runtime_source'] == profile(pins)
            and plan['snapshot_sha256'] == args.runtime_snapshot_sha256
            and plan['install_report_sha256'] == args.install_report_sha256
            and plan['authority'] == inherited.NO_AUTHORITY, 'SECURITY_PROFILE_BINDING')
    runtime.validate_plan(plan['pilot'])
    guard = python_runtime.install_import_guard(value, pins)
    directory = Path(args.output)
    observer = runtime.Observer(directory, 'cpu')
    report = dict(schema=PROFILE, mode=plan['mode'], operation_id=plan['operation_id'],
                  profile=profile(pins), source_pins=pins, authority=inherited.NO_AUTHORITY,
                  input_sha256=plan['input_sha256'], install_report_sha256=args.install_report_sha256,
                  runtime_snapshot_sha256=args.runtime_snapshot_sha256, outcome='failed')
    try:
        report['install'] = verify_install(args.install_report, args.install_report_sha256)
        pilot = plan['pilot']
        manifest, _ = observer.stage('material-verification', lambda: runtime.verify_materials(args.materials))
        require(runtime.identity(manifest) == pilot['snapshot'], 'SECURITY_MATERIAL_DRIFT')
        imports = observer.stage('runtime-import', lambda: runtime.runtime_import(pilot))
        torch, device, _, _, _, save_file, _ = imports
        model, tokenizer, shapes, _ = observer.stage('model-load',
            lambda: runtime.load_model(args.materials, pilot, imports))
        contract, raw, cid = observer.stage('complete-backbone-tokenizer-verification',
            lambda: contract_candidate.make_contract(model, tokenizer, shapes, args.materials, manifest, pilot))
        prior = plan['parent']
        if prior is not None:
            previous, original_raw, factors = observer.stage('parent-material-verification',
                lambda: inherited.read_parent(prior))
            require({k: v for k, v in contract.items() if k != 'registration'} ==
                    {k: v for k, v in previous.items() if k != 'registration'},
                    'SECURITY_PARENT_CONTRACT')
            contract, raw, cid = previous, original_raw, prior['contract']
        model = observer.stage('adapter-insertion',
            lambda: runtime.insert_lora(model, pilot, 'candidate', torch))
        if prior is None:
            _, before, _ = runtime.wrap_adapter(model, contract, cid)
        else:
            before = observer.stage('actual-parent-reload',
                lambda: inherited.load_factors(model, contract, cid, factors, prior['adapter'], torch, device))
        python_runtime.verify_loaded(value, pins, guard)
        report.update(contract=cid, actual_loaded_parent=before,
            backbone=contract['backbone']['index_root'], tokenizer=contract['tokenizer']['files_root'],
            observed_runtime_origin='source-bound')
        if plan['mode'] == 'train':
            training = observer.stage('training',
                lambda: runtime.train(model, tokenizer, pilot, 'candidate', torch, device))
            after = runtime.contract_module().H('llm-tensor-index-v1',
                runtime.contract_module().canonical({name: runtime.tensor_descriptor(t)
                    for name,t in runtime.backbone_tensors(model, shapes).items()})).hex()
            require(after == contract['backbone']['index_root'], 'SECURITY_BACKBONE_MUTATION')
            adapter_raw, adapter, tensors = runtime.wrap_adapter(model, contract, cid)
            (directory/'target-contract.json').write_bytes(raw)
            (directory/'wrapped-adapter.json').write_bytes(adapter_raw)
            observer.stage('artifact-save', lambda: save_file({name: val.detach().cpu().contiguous()
                for name,val in tensors.items()}, str(directory/'artifact.safetensors')))
            descriptor = dict(schema=inherited.PARENT_SCHEMA, generation=1,
                operation_id=plan['operation_id'], directory=str(directory.resolve()),
                contract=cid, adapter=adapter,
                file_sha256=runtime.file_sha(directory/'artifact.safetensors'))
            inherited.read_parent(descriptor)
            runtime.save(directory/'parent-material.json', descriptor)
            report.update(artifact=adapter, parameter_change=adapter != before, training=training,
                          parent_material_sha256=digest(directory/'parent-material.json'))
        else:
            row = dict(id=runtime.identity(plan['inputs']), prompt=plan['inputs']['prompt'])
            prediction = observer.stage('original-input-forward',
                lambda: runtime.decode(model, tokenizer, row, contract, cid, pilot, torch, device,
                                    before, 'security-profile-research-input'))
            report.update(artifact=before, prediction=prediction, forward_executed=True)
        python_runtime.verify_loaded(value, pins, guard)
        python_runtime.verify_files(value)
        require(project_pins() == pins, 'SECURITY_SOURCE_DRIFT')
        report['outcome'] = 'success'
    except BaseException as error:
        report['error_type'] = type(error).__name__
        raise
    finally:
        report['cost_events'] = observer.events
        runtime.save(directory/'actual-receipt.json', report)


def main():
    require(os.environ.get('HF_HUB_OFFLINE') == '1' and os.environ.get('TRANSFORMERS_OFFLINE') == '1',
            'SECURITY_OFFLINE_REQUIRED')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('train', 'infer', '_child'))
    for name in ('materials', 'output', 'runtime-snapshot', 'runtime-snapshot-sha256',
                 'install-report', 'install-report-sha256'):
        parser.add_argument('--'+name, required=True)
    for name in ('operation-id', 'input', 'input-sha256', 'parent', 'parent-sha256', 'plan', 'plan-sha256'):
        parser.add_argument('--'+name)
    args = parser.parse_args()
    if args.mode == '_child':
        child(args)
        return
    require(args.operation_id and args.input and args.input_sha256, 'SECURITY_REQUEST_FIELDS')
    verify_install(args.install_report, args.install_report_sha256)
    pins = project_pins()
    plan = make_plan(args, pins)
    directory = Path(args.output)
    require(directory.is_absolute(), 'SECURITY_OUTPUT_PATH')
    directory.mkdir(mode=0o700)
    plan_path = directory/'execution-plan.json'
    runtime.save(plan_path, plan)
    process = directory/'worker'
    argv = [sys.executable, '-I', '-S', '-B', '-X',
        'pycache_prefix='+str(directory/'unused-bytecode'), str(Path(__file__).resolve()), '_child',
        '--materials', args.materials, '--output', str(process), '--plan', str(plan_path),
        '--plan-sha256', digest(plan_path), '--runtime-snapshot', args.runtime_snapshot,
        '--runtime-snapshot-sha256', args.runtime_snapshot_sha256, '--install-report', args.install_report,
        '--install-report-sha256', args.install_report_sha256]
    result = runtime.supervise(argv, process, plan['pilot'][
        'training_budget' if args.mode == 'train' else 'inference_budget'])
    runtime.save(directory/'supervisor.json', result)
    require(result['outcome'] == 'success', 'SECURITY_CHILD_FAILED')
    receipt = runtime.read_json(process/'actual-receipt.json')
    require(receipt['outcome'] == 'success', 'SECURITY_CHILD_RECEIPT')
    print(json.dumps({'outcome':'success','mode':args.mode,'profile':plan['profile'],
                      'contract':receipt['contract'],'artifact':receipt['artifact'],
                      'authority':inherited.NO_AUTHORITY}, sort_keys=True))


if __name__ == '__main__':
    main()
