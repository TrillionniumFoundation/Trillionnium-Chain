#!/usr/bin/env python3
"""Check downloaded evidence bytes only. Never execute archived project code."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import tarfile

ROOT = Path(__file__).resolve().parent
PINS = {
    'native-cli-v3-cancelled.tar.gz': (4534552, 'dc2455b9be55d4847a9964dd05074d1fa399056596232edd90a5b83a874d388c'),
    'transfer-manifest.json': (129628, '5686b30a13b6cc28e7647f1a092e406eaa010b7be7a6d0efb3024933319d0d6d'),
    'transfer-result.json': (1029, '605e7126874ef291ed419db72106c966edf78865a95ab9b619053ef2af296f51'),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def main():
    for name, expected in PINS.items():
        require(identity((ROOT / name).read_bytes()) == expected, 'Downloaded identity differs: ' + name)
    raw_manifest = (ROOT / 'transfer-manifest.json').read_bytes()
    manifest = json.loads(raw_manifest)
    result = json.loads((ROOT / 'transfer-result.json').read_bytes())
    require(manifest['source_commit'] == '384220a665ef27bd830a0e873829c550fefea9b0'
            and manifest['original_job'] == '1a2a34f2276-d253-139e2'
            and manifest['original_runtime_status'] == 'CANCELLED'
            and manifest['original_exit_code'] == -15
            and manifest['completed_stage_count'] == 10
            and manifest['original_planned_stage_count'] == 23
            and manifest['complete_native_qualification'] is False
            and manifest['new_cli_qualification_completed'] is False,
            'Original canceled scope differs')
    require(result['full_native_pass'] is False and result['completed_stages'] == 10
            and result['planned_stages'] == 23 and result['new_tests_executed'] == 0,
            'Archive result promotes incomplete qualification')
    require(manifest['included_count'] == len(manifest['included_files']) == 276
            and manifest['excluded_count'] == len(manifest['excluded_files']) == 19,
            'Evidence denominator differs')
    selected = {}
    with tarfile.open(ROOT / 'native-cli-v3-cancelled.tar.gz', 'r:gz') as archive:
        members = archive.getmembers()
        names = [member.name for member in members]
        require(len(names) == len(set(names)) == 277, 'Duplicate or extra archive member')
        require(set(names) == set(manifest['included_files']) | {'transfer-manifest.json'},
                'Archive member list differs from original manifest')
        for member in members:
            path = PurePosixPath(member.name)
            require(member.isfile() and not path.is_absolute() and '..' not in path.parts
                    and str(path) == member.name, 'Unsafe/nonregular archive member')
            raw = archive.extractfile(member).read()
            if member.name == 'transfer-manifest.json':
                require(raw == raw_manifest and member.mode == 0o644, 'Embedded manifest differs')
                continue
            expected = manifest['included_files'][member.name]
            require(identity(raw) == (expected['bytes'], expected['sha256'])
                    and member.size == expected['bytes'] and member.mode == expected['mode'],
                    'Archived bytes/mode differ: ' + member.name)
            selected[member.name] = raw
    require(sum(row['bytes'] for row in manifest['included_files'].values()) == manifest['included_bytes']
            and sum(row['bytes'] for row in manifest['excluded_files'].values()) == manifest['excluded_bytes'],
            'Manifest byte totals differ')
    status = json.loads(selected['runtime/status.json'])
    require(identity(selected['runtime/status.json']) ==
            (733, 'cde2d6338b8ce709f63d5e001adb2765839c0c1eee157a5cec1848c7015df3a7')
            and status['cancelled'] is True and status['timed_out'] is False,
            'Original terminal status differs')
    require(identity(selected['runtime/stdout.raw']) ==
            (3780, '111649e5f4962a66a42f01a00bad54bf899973cb457558c76668fef6de969a2e')
            and selected['runtime/stderr.raw'] == b'', 'Original complete streams differ')
    returned = [json.loads(line) for line in selected['runtime/stdout.raw'].splitlines()]
    plan = json.loads(selected['qualification/plan.json'])
    require(len(returned) == 10 and plan['stage_count'] == len(plan['stages']) == 23
            and [row['stage'] for row in returned] == plan['stages'][:10]
            and manifest['completed_stage_names'] == plan['stages'][:10]
            and manifest['stages_without_completed_result'] == plan['stages'][10:],
            'Completed prefix differs')
    validations = {}
    for row in returned:
        stage = json.loads(selected['qualification/stages/' + row['stage'] + '.json'])
        require(row['passed'] is stage['passed'] is True and not stage['errors']
                and row['validation'] == stage['validation'], 'Stage receipt differs')
        command = stage['command']
        require(command['returncode'] == 0 and command['timed_out'] is False
                and command['launch_error'] is None, 'Completed command did not pass')
        for stream in ('stdout', 'stderr'):
            output = command[stream]
            matching = [name for name, item in manifest['included_files'].items()
                        if item['original_path'] == output['path']]
            require(len(matching) == 1, 'Raw command output not uniquely included')
            require(identity(selected[matching[0]]) == (output['bytes'], output['sha256']),
                    'Raw command output differs')
        validations[row['stage']] = stage['validation']
    inventory = json.loads(selected['runtime/artifact-availability.json'])
    require(identity(selected['runtime/artifact-availability.json']) ==
            (8473, 'f671b681c1256f5be64fddfd752417696b23be4acf17593647608939b2d7355e')
            and inventory['artifacts'] == manifest['known_node_initialization_artifacts'],
            'Fixed physical availability observation differs')
    require(manifest['current_capture_count_observed'] == 6
            and manifest['current_cargo_count_observed'] == 0
            and manifest['current_cargo_paths_missing'] == 6
            and manifest['original_c_cargo_physical_preservation'] is False
            and manifest['current_artifact_observation_unchanged'] is True,
            'Physical availability claim differs')
    require(all(item['capture']['state'] == 'available' and item['cargo']['state'] == 'ENOENT'
                and item['cargo']['errno'] == 2 for item in inventory['artifacts'].values()),
            'Exact twelve-path observation differs')
    before = json.loads(selected['qualification/sources.before.json'])
    require(manifest['source_git_before_archival'] == manifest['source_git_after_archival'] == before['git']
            and manifest['source_count_observed'] == len(before['files'])
            and manifest['this_is_not_the_missing_original_final_guard'] is True
            and manifest['historical_a_continuous_physical_preservation'] is False
            and manifest['all_repository_source_bytes_archived'] is False,
            'Source or historical boundary differs')
    original_summary = manifest['original_final_artifact_observations']['summary.json']
    verification = {
        'schema': 'native-c-v3-cancelled-download-verification-v1',
        'archive_byte_identity_verified': True, 'all_276_included_member_bytes_and_modes_verified': True,
        'included_count': 276, 'excluded_count': 19, 'tar_member_count': 277,
        'source_commit': manifest['source_commit'], 'source_count': manifest['source_count_observed'],
        'original_runtime_status': 'CANCELLED', 'original_completed_stages': 10,
        'original_planned_stages': 23, 'original_full_native_pass': False,
        'original_final_summary_observation': original_summary,
        'completed_stage_validations': validations, 'capture_available_count_at_archival': 6,
        'cargo_available_count_at_archival': 0, 'cargo_missing_paths_at_archival': 6,
        'historical_a_continuous_physical_preservation': False,
        'archive_is_not_missing_original_final_guard': True,
        'all_repository_source_bytes_archived': False, 'large_snapshots_kept_only_in_tar': True,
        'tests_executed_by_this_verifier': 0, 'project_code_executed_by_this_verifier': False,
        'remote_files_read_by_this_local_verifier': False,
    }
    encoded = (json.dumps(verification, indent=2, sort_keys=True) + '\n').encode()
    dest = ROOT / 'archive-verification.json'
    if dest.exists():
        require(dest.read_bytes() == encoded, 'Previous verification differs')
    else:
        with dest.open('xb') as stream:
            stream.write(encoded)
    print(encoded.decode(), end='')


if __name__ == '__main__':
    main()
