"""Paired original/resident calls through the actual selected-owner example.

The fixed historical data is re-bound to the observed executable. All children,
including warmups and failures, are retained. This performs no model training,
live-user use, FinalUse, settlement or consensus operation.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import statistics
import struct
import subprocess
import sys
import tarfile
import time


ARCHIVE_SHA256 = '6c7790ee20c844c8c96ab7015fe0aeafa532c1dcbab4363f09038dc40723bdfe'
INPUTS = {
    'candidate.json': '001f322da2ac470f83a9e502971b79e47c0dca3baa9211fc4abd10ba10b115ae',
    'features.json': '2b9114a30d26f36ce6b20eea8e9f7ed3bae0b8926920b50325334e1524b1e6d1',
    'source-manifest.json': 'd112e6770e0d85b4eb83319cdc9b8bd4818bc14deab2bccc67cfc6160c583d3a',
    'reference-exact-sum.f64le': '16e2be9cede5e71b63e17a06baa8201a078c9128e5fd0bbdf6f163131750f001',
}
PAIRS = 21
REPETITIONS = (1, 64)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def record(path, value):
    with path.open('xb') as handle:
        handle.write(canonical(value) + b'\n')


def prepare(repo, executable, output):
    old = repo / 'evidence/pft-historical-selected-readout-20261128'
    archive = old / 'native-observation-decimal-v1.tar.gz'
    if sha(archive.read_bytes()) != ARCHIVE_SHA256:
        raise ValueError('retained Chain observation archive differs')
    bundle = output / 'bundle'
    bundle.mkdir()
    (bundle / 'chunks').mkdir()
    with tarfile.open(archive) as tar:
        prepared = json.load(tar.extractfile('bundle-decimal-v1/PREPARED.json'))
        for name in (*INPUTS, 'original-manifest.json', 'review.json'):
            member = tar.getmember('bundle-decimal-v1/' + name)
            if not member.isfile() or member.size > 16 * 1024 * 1024:
                raise ValueError('invalid retained bundle member')
            raw = tar.extractfile(member).read()
            pin = prepared['files'][name]
            if len(raw) != pin['bytes'] or sha(raw) != pin['sha256']:
                raise ValueError('original bundle member differs: ' + name)
            if name in INPUTS and sha(raw) != INPUTS[name]:
                raise ValueError('independently pinned input differs: ' + name)
            (bundle / name).write_bytes(raw)
        expected = json.load(tar.extractfile('bundle-decimal-v1/expectations.json'))
    candidate_raw = (bundle / 'candidate.json').read_bytes()
    candidate = json.loads(candidate_raw)
    packet = json.loads((bundle / 'features.json').read_bytes())
    x, w = packet['features'], candidate['weight']
    if len(x) != 192 or any(len(row) != 41 for row in x) or len(w) != 41 or any(len(row) != 3 for row in w):
        raise ValueError('original data shape differs')
    exact = b''.join(struct.pack('<d', math.fsum(float(a) * float(row[col]) for a, row in zip(features, w)))
                     for features in x for col in range(3))
    if exact != (bundle / 'reference-exact-sum.f64le').read_bytes():
        raise ValueError('independent exact-sum reference differs')
    spec = importlib.util.spec_from_file_location('original_pft_bundle', old / 'prepare_bundle.py')
    original = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(original)
    contract = candidate['contract']
    executable_pin = sha(executable.read_bytes())
    environment = canonical(dict(schema='pft-resident-research-runtime-observation-v1',
        executable_file_sha256=executable_pin, numeric_profile=original.NUMERIC,
        native_loader_profile=original.LOADER, source_base='1bed30a590cfd3b73a0bfb5b731d38cbba355bdd',
        full_runtime_dependencies_inventoried=False, host_authorization_verified=False,
        production_activation=False))
    origin = original.sha(b'trnm.pft.historical-research-origin.v1\0' + bytes.fromhex(contract['parent_model_sha256']))
    chunks = {}
    env, env_manifest = original.closure(
        original.context(contract, origin, original.sha(b'trnm.pft.historical-research-runtime-reference.v1\0')),
        environment, b'research/native-observation.json', 6,
        original.sha(b'trnm.pft.historical-research-environment.v1\0'), chunks)
    env_id = original.sha(b'trnm.cell-dependency-closure.v1\0' + env)
    profile = original.sha(b'\0'.join(v.encode() for v in (original.SELECTED, original.FAMILY.decode(), original.LOADER, original.NUMERIC)) + b'\0')
    closure, manifest = original.closure(original.context(contract, origin, env_id), candidate_raw,
        b'pft/online-candidate.json', 1, profile, chunks)
    router = original.sha(b'trnm.cell-model-router-roster.v1\0' + original.number(0, 2))
    model = b'TMR1' + original.number(len(closure), 4) + closure + router + original.number(0, 1)
    wire = b'TCV1' + original.number(len(model), 4) + model + original.number(len(env), 4) + env + original.number(2, 2)
    for _, raw in sorted((manifest, env_manifest)):
        wire += original.number(len(raw), 4) + raw
    expected['execution']['node_software'] = executable_pin
    expected['version_wire_sha256'] = sha(wire)
    expected['version_commitment_sha512'] = hashlib.sha512(b'TRNM/Cell/CompleteVersion/v1\0' + wire).hexdigest()
    for name, raw in [('version.tcv1', wire), ('environment.json', environment), ('expectations.json', canonical(expected))]:
        (bundle / name).write_bytes(raw)
    for name, raw in chunks.items():
        (bundle / 'chunks' / name).write_bytes(raw)
    return bundle, sha(canonical(expected)), exact


def run_child(command, output, label):
    stdout, stderr = output / (label + '.stdout'), output / (label + '.stderr')
    started = time.monotonic_ns()
    with stdout.open('xb') as out, stderr.open('xb') as err:
        child = subprocess.Popen(command, stdout=out, stderr=err, cwd=output)
        deadline = started + 60_000_000_000
        timed_out = False
        while True:
            pid, status, usage = os.wait4(child.pid, os.WNOHANG)
            if pid:
                child.returncode = os.waitstatus_to_exitcode(status)
                break
            if time.monotonic_ns() >= deadline:
                timed_out = True
                child.kill()
                pid, status, usage = os.wait4(child.pid, 0)
                child.returncode = os.waitstatus_to_exitcode(status)
                break
            time.sleep(0.001)
    wall_ns = time.monotonic_ns() - started
    receipt = dict(label=label, command=[str(v) for v in command], returncode=child.returncode,
        timed_out=timed_out, complete_child_wall_ns=wall_ns,
        complete_child_cpu_ns=round((usage.ru_utime + usage.ru_stime) * 1_000_000_000),
        max_rss_kib=usage.ru_maxrss, stdout_sha256=sha(stdout.read_bytes()), stderr_sha256=sha(stderr.read_bytes()))
    record(output / (label + '.json'), receipt)
    if timed_out or child.returncode != 0:
        raise RuntimeError('retained failed child: ' + label)
    return receipt, json.loads(stdout.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--executable', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.repo = args.repo.resolve(strict=True)
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    executable = args.executable.resolve(strict=True)
    bundle, expected, reference = prepare(args.repo, executable, args.output)
    record(args.output / 'PLAN.json', dict(schema='pft-resident-selected-cost-plan-v1',
        executable_sha256=sha(executable.read_bytes()), script_sha256=sha(Path(__file__).read_bytes()),
        original_inputs=INPUTS, retained_archive_sha256=ARCHIVE_SHA256, pairs=PAIRS,
        repetitions=REPETITIONS, warmup_children_per_arm_per_repetition_count=2,
        order='alternating pair arm order; alternating 1/64 condition order',
        measured_scope='complete cold child and original selected-owner readout loop',
        readout_deadline_seconds=30, child_owner_deadline_seconds=60,
        native_training_executed=False, live_user_trajectory=False, final_use_verified=False,
        independent_efficacy_evaluation=False, production_activation=False))
    _, init = run_child([executable, 'init', bundle, args.output / 'state', expected], args.output, 'init')
    floor = init['external_recovery_floor_hex']
    rows = []

    def run(arm, repetitions, label, warmup):
        mode = 'predict-repeat' if arm == 'original' else 'predict-resident'
        receipt, result = run_child([executable, mode, bundle, args.output / 'state', expected, floor, str(repetitions)], args.output, label)
        if bytes.fromhex(result['prediction_f64_le_hex']) != reference:
            raise ValueError('prediction differs: ' + label)
        if result['readout_repetitions'] != repetitions or result['cooperative_deadline_checks'] != repetitions * 772:
            raise ValueError('original per-call checkpoints differ: ' + label)
        if result['selection_revision'] != 1 or result['resident_weight_bytes'] != (984 if arm == 'resident' else 0):
            raise ValueError('owner or resident payload differs: ' + label)
        receipt.update(arm=arm, repetitions=repetitions, warmup=warmup,
            readout_wall_ns=result['readout_wall_ns'], prediction_sha256=sha(reference),
            cooperative_deadline_checks=result['cooperative_deadline_checks'],
            resident_weight_bytes=result['resident_weight_bytes'])
        rows.append(receipt)
        with (args.output / 'observations.jsonl').open('ab') as handle:
            handle.write(canonical(receipt) + b'\n')

    for repetitions in REPETITIONS:
        for n in range(2):
            for arm in ('original', 'resident'):
                run(arm, repetitions, f'warmup-{repetitions}-{n}-{arm}', True)
    for pair in range(PAIRS):
        for repetitions in (REPETITIONS if pair % 2 == 0 else tuple(reversed(REPETITIONS))):
            for arm in (('original', 'resident') if pair % 2 == 0 else ('resident', 'original')):
                run(arm, repetitions, f'pair-{pair:02}-{repetitions}-{arm}', False)
    summary = {}
    for repetitions in REPETITIONS:
        condition = {}
        for metric in ('complete_child_cpu_ns', 'complete_child_wall_ns', 'readout_wall_ns'):
            values = {arm: [r[metric] for r in rows if not r['warmup'] and r['arm'] == arm and r['repetitions'] == repetitions]
                      for arm in ('original', 'resident')}
            left, right = values['original'], values['resident']
            condition[metric] = dict(original_median=statistics.median(left), resident_median=statistics.median(right),
                median_change_percent=(statistics.median(right) / statistics.median(left) - 1) * 100,
                paired_ratio_median_change_percent=statistics.median([(b/a-1)*100 for a,b in zip(left,right)]),
                original_sum=sum(left), resident_sum=sum(right), resident_faster_pairs=sum(b<a for a,b in zip(left,right)))
        summary[str(repetitions)] = condition
    result = dict(schema='pft-resident-selected-cost-observation-v1', status='completed', pairs=PAIRS,
        warmup_children=8, measured_children=84, summary=summary,
        all_576_output_elements_equal=True, source_scope='retained historical synthetic-source training features',
        native_training_executed=False, live_user_trajectory=False, final_use_verified=False,
        useful_work_reward_authorized=False, production_activation=False)
    record(args.output / 'RESULT.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
