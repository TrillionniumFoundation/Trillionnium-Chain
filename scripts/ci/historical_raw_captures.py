"""Preserve one exact failed historical capture without accepting it as JSON.

The frozen manifest is not an extensible ignore list. Its SHA256, each original
path, byte length, SHA256 and Git blob name, and the failed-stage provenance must
all match before the repository scanner may classify the capture as raw output.
Changing or adding an exception requires a separately reviewed schema/version.
No runtime, release, complete-test, or immutable-checkout qualification follows.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pq_source_reader import SourceReadError, read_regular

MANIFEST = 'config/historical-raw-json-captures-v1.json'
REVIEWED_MANIFEST_SHA256 = '38aa89c69fbd7988b9ea4662630126d5ad1a7f1c9deb3dee83f2aa4c44467084'
MANIFEST_MAX_BYTES = 4096


class CaptureError(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise CaptureError(message)


def read_bound(root, descriptor):
    """Read a pinned regular file; Git SHA1 is an identity, not a security claim."""
    path = descriptor['path']
    try:
        raw = read_regular(Path(root), path, descriptor['bytes'])
    except SourceReadError as error:
        raise CaptureError('historical raw source: ' + str(error)) from error
    require(len(raw) == descriptor['bytes'], 'historical raw length mismatch: ' + path)
    require(hashlib.sha256(raw).hexdigest() == descriptor['sha256'],
            'historical raw SHA256 mismatch: ' + path)
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw,
                        usedforsecurity=False).hexdigest()
    require(blob == descriptor['git_blob_sha1'], 'historical raw Git blob mismatch: ' + path)
    return raw


def validate(root):
    """Return exact raw capture descriptors after binding their failure records."""
    try:
        raw = read_regular(Path(root), MANIFEST, MANIFEST_MAX_BYTES)
    except SourceReadError as error:
        raise CaptureError('historical raw manifest: ' + str(error)) from error
    # Check the reviewed bytes *before* parsing. Even a self-consistently
    # rehashed or duplicated JSON entry cannot expand this exception boundary.
    require(hashlib.sha256(raw).hexdigest() == REVIEWED_MANIFEST_SHA256,
            'unreviewed historical raw manifest')
    manifest = json.loads(raw)
    require(manifest['schema'] == 'trnm.historical-raw-json-captures.v1'
            and manifest['purpose'] == 'preserve-exact-failed-historical-output-only'
            and manifest['runtime_qualification'] is False
            and manifest['production_activation'] is False,
            'historical raw scope changed')
    captures = {}
    for row in manifest['captures']:
        path = row['path']
        require(path not in captures, 'duplicate historical raw path')
        read_bound(root, row)
        support = {name: json.loads(read_bound(root, descriptor))
                   for name, descriptor in row['supporting_files'].items()}
        launch, stages, report = (support[name] for name in ('launch', 'stages', 'reconciliation'))
        require(launch['source_head'] == report['head'] == report['expected_head'] == row['source_head'],
                'historical raw source revision mismatch')
        require(launch['source_count'] == report['source_count'] and launch['hosted_ci'] is False,
                'historical raw source scope mismatch')
        failed = [stage for stage in stages if stage['name'] == row['failure_stage']['name']]
        require(len(failed) == 1 and failed[0] == report['general_worker_stage'],
                'historical raw failure stage mismatch')
        for key, value in row['failure_stage'].items():
            require(type(failed[0][key]) is type(value) and failed[0][key] == value,
                    'historical raw failed-stage field mismatch: ' + key)
        require(report['schema'] == 'trnm.general-worker-incomplete-finalization-reconciliation.v1'
                and report['status'] == row['reconciliation_status']
                and report['original_runtime_terminal_outcome'] == row['original_runtime_terminal_outcome'],
                'historical raw failure outcome mismatch')
        for key in ('full_group_pass', 'full_test_count_available', 'original_evidence_modified',
                    'original_qualification_report_present', 'original_receipt_present'):
            require(report[key] is False, 'historical raw failure promoted: ' + key)
        for key in ('original_host_source_after_zero_bytes', 'stderr_ends_mid_traceback',
                    'source_check_is_delayed_reconciliation_not_original_terminal_receipt'):
            require(report[key] is True, 'historical raw failure provenance missing: ' + key)
        for descriptor in (row, row['supporting_files']['launch'], row['supporting_files']['stages']):
            name = Path(descriptor['path']).name
            require(report['original_top_files'][name] == {
                'bytes': descriptor['bytes'], 'sha256': descriptor['sha256']},
                'historical raw original inventory mismatch: ' + name)
        captures[path] = row
    require(len(captures) == 1, 'historical raw exception scope changed')
    return captures


def is_bound_capture(root, relative, captures):
    """Recheck the original bytes at the scanner's exact-path classification."""
    if relative not in captures:
        return False
    read_bound(root, captures[relative])
    return True
