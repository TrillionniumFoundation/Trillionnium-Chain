#!/usr/bin/env python3
"""Reference source-pair inventory; does not replace legacy Rust FILES.

Original source guards run in their actual domains. JSON records bind source
identities; the payload commitment streams every real file, not a digest list.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import traceback

SCHEMA = 'trnm.distributed-source-pair-inventory.v2'
DONOR = 'd7624f818394c5d365f5d610dbd125396aa3cf7d'
HEPTA = 'f33d8da316de8fdf27b504371f1a5310997ff548'
CONTRACT_PATH = 'hia/platform/worker_ingress_graph_v10/contract.py'
CONTRACT_SHA256 = '15ddf6ae76dd8183f75c0a5b69bf51ce71677bf1c37940a0e21cdc3506523ad7'
LEGACY_SCRIPT = 'scripts/refresh_distributed_source_inventory.py'
LEGACY_SHA256 = '2d7cebbd939abecb39e4ba5754aec5612f7c760a4308388324f111875330de1d'
LEGACY_INVENTORY = 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'
GETTERS = ('task_lock_inputs', 'ack_append_inputs', 'log_append_inputs',
           'ingress_flush_update_inputs', 'private_owner_bridge_inputs', 'private_submission_v6_inputs')
DOMAIN_IDS = ('current', 'frozen_hia_donor')
PAYLOAD_PREFIX = b'TRNM-DISTRIBUTED-SOURCE-PAIR-ACTUAL-PAYLOAD-V2\0'


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key: ' + key)
        result[key] = value
    return result


def decode(raw):
    def nonfinite(value):
        raise ValueError('Nonfinite JSON value: ' + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False) + '\n').encode()


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical_path(value):
    if (type(value) is not str or not re.fullmatch(r'[A-Za-z0-9_./+-]+', value)
            or any(part in ('', '.', '..') for part in value.split('/'))):
        raise ValueError('Noncanonical source path')
    return value


def legacy_text(paths):
    rows = ['// Embedded exact bytes. Regenerate inventory when adding native source files.',
            'pub const FILES: &[(&str, &[u8])] = &[']
    for path in paths:
        canonical_path(path)
        rows.extend(('    (', f'        "{path}",', '        include_bytes!(concat!(',
                     '            env!("CARGO_MANIFEST_DIR"),', f'            "/../../../{path}"',
                     '        )),', '    ),'))
    return '\n'.join(rows + ['];', ''])


def legacy_paths(raw):
    text = raw.decode('utf-8')
    lines = text.splitlines()
    if len(lines) < 3 or (len(lines) - 3) % 7:
        raise ValueError('Inventory lacks the complete original emitter shape')
    paths = []
    for index in range(2, len(lines) - 1, 7):
        match = re.fullmatch(r'        "([A-Za-z0-9_./+-]+)",', lines[index + 1])
        if match is None:
            raise ValueError('Original inventory entry differs')
        paths.append(canonical_path(match[1]))
    if paths != sorted(set(paths)) or legacy_text(paths) != text:
        raise ValueError('Original inventory has a noncanonical or omitted row')
    return paths


def expected_environment(hepta):
    return {'PATH': '/usr/bin:/bin', 'LANG': 'C', 'LC_ALL': 'C',
        'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONNOUSERSITE': '1', 'PYTHONCOERCECLOCALE': '0',
        'GIT_NO_LAZY_FETCH': '1', 'GIT_NO_REPLACE_OBJECTS': '1', 'GIT_OPTIONAL_LOCKS': '0',
        'GIT_TERMINAL_PROMPT': '0', 'HIA_TOOLCHAIN_ROOT': str(hepta)}


def field(digest, value):
    if isinstance(value, str):
        value = value.encode('utf-8')
    digest.update(len(value).to_bytes(8, 'big'))
    digest.update(value)


def open_regular(root, relative):
    """Walk every directory and leaf without following symlinks."""
    canonical_path(relative)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    descriptor = os.open('/', flags)
    try:
        for part in (*root.parts[1:], *Path(relative).parts[:-1]):
            following = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = following
        leaf = os.open(Path(relative).name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=descriptor)
    finally:
        os.close(descriptor)
    try:
        info = os.fstat(leaf)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mode & 0o7000:
            raise ValueError('Source is not an ordinary single-link file: ' + relative)
        return os.fdopen(leaf, 'rb'), info
    except BaseException:
        os.close(leaf)
        raise


def consume(root, domain, relative, wanted, binding, payload):
    handle, before = open_regular(root, relative)
    mode = '100755' if before.st_mode & 0o111 else '100644'
    if mode != binding['mode'] or before.st_size != wanted['bytes']:
        handle.close()
        raise ValueError('Source mode or length differs: ' + relative)
    for value in (domain, relative, mode, binding['blob']):
        field(payload, value)
    payload.update(before.st_size.to_bytes(8, 'big'))
    sha256 = hashlib.sha256()
    git_blob = hashlib.sha1(b'blob ' + str(before.st_size).encode() + b'\0')
    count = 0
    with handle:
        while block := handle.read(65536):
            count += len(block)
            sha256.update(block)
            git_blob.update(block)
            payload.update(block)
        after = os.fstat(handle.fileno())
    stable = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if stable(before) != stable(after) or count != before.st_size:
        raise ValueError('Source changed during payload consumption: ' + relative)
    if sha256.hexdigest() != wanted['sha256'] or git_blob.hexdigest() != binding['blob']:
        raise ValueError('Actual source differs from original capture or Git: ' + relative)
    return {'domain': domain, 'path': relative, 'mode': mode, 'git_blob': git_blob.hexdigest(),
            'bytes': count, 'sha256': sha256.hexdigest()}


def frontend_capture(root):
    """Bind real package bytes to fixed Git objects, separately from inventory domains."""
    def git(*words):
        return subprocess.check_output(['git', '--no-replace-objects', '-C', str(root), *words])
    head = git('rev-parse', 'HEAD').decode().strip()
    tree = git('rev-parse', 'HEAD^{tree}').decode().strip()
    if head != HEPTA or git('status', '--porcelain=v1', '--untracked-files=all'):
        raise ValueError('Frontend is not the fixed clean source checkout')
    if git('for-each-ref', '--format=%(refname)', 'refs/replace/'):
        raise ValueError('Frontend replacement refs are not admitted')
    grafts = Path(git('rev-parse', '--git-path', 'info/grafts').decode().strip())
    if (grafts if grafts.is_absolute() else root / grafts).exists():
        raise ValueError('Frontend grafted history is not admitted')
    context = {'commit': head, 'tree': tree,
               'repository': git('remote', 'get-url', 'origin').decode().strip()}
    payload = hashlib.sha256(b'TRNM-SOURCE-PAIR-AUXILIARY-FRONTEND-V2\0')
    field(payload, encode(context))
    records = []
    entries = git('ls-tree', '-r', '-z', head, '--', 'hepta', 'pyproject.toml', 'setup.py')
    for entry in entries.split(b'\0'):
        if not entry:
            continue
        meta, name = entry.split(b'\t', 1)
        mode, kind, blob = meta.decode().split()
        name = canonical_path(name.decode())
        if mode not in ('100644', '100755') or kind != 'blob':
            raise ValueError('Frontend has a nonregular package entry')
        # Original Git blob bytes supply expected length and SHA256; consume()
        # separately opens the actual file descriptor and hashes its real bytes.
        raw = git('cat-file', 'blob', blob)
        records.append(consume(root, 'auxiliary_frontend', name, identity(raw),
                               {'mode': mode, 'blob': blob}, payload))
    if len(records) != 188 or head != git('rev-parse', 'HEAD').decode().strip():
        raise ValueError('Review a new frontend package closure explicitly')
    return {'source_domain': context, 'records': records,
            'actual_payload_bytes': sum(row['bytes'] for row in records),
            'actual_payload_sha256': payload.hexdigest(),
            'runtime_inventory_or_storage_failure_domain': False}


def publish_new(path, raw):
    """Expose a complete artifact atomically without overwriting any destination."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.source-pair-v2-', delete=False) as temporary:
        pending = Path(temporary.name)
        try:
            temporary.write(raw)
            temporary.flush()
            os.fsync(temporary.fileno())
        except BaseException:
            pending.unlink(missing_ok=True)
            raise
    try:
        os.link(pending, path)
    finally:
        pending.unlink(missing_ok=True)


DONOR_PROGRAM = r'''from pathlib import Path
import hashlib, importlib.util, json
root = Path.cwd().resolve(strict=True)
path = root / 'scripts/refresh_distributed_source_inventory.py'
raw = path.read_bytes()
if hashlib.sha256(raw).hexdigest() != '2d7cebbd939abecb39e4ba5754aec5612f7c760a4308388324f111875330de1d':
    raise ValueError('Original donor inventory script differs')
spec = importlib.util.spec_from_file_location('trnm_actual_frozen_inventory_v2', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
if module.ROOT != root or Path(module.__file__).resolve() != path:
    raise ValueError('Original donor getter has another real module root')
getters = ('task_lock_inputs','ack_append_inputs','log_append_inputs','ingress_flush_update_inputs',
           'private_owner_bridge_inputs','private_submission_v6_inputs')
value = {'schema':'trnm.distributed-original-donor-getters-observed.v2',
    'root':str(root), 'module':str(path), 'getters':{name:sorted(getattr(module,name)()) for name in getters},
    'worker_static_inputs':list(module.WORKER_STATIC_INPUTS), 'rendered_text':module.render()}
print(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False))
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('render', 'check'))
    for name in ('current-root', 'donor-root', 'hepta-root', 'inventory', 'evidence-directory'):
        parser.add_argument('--' + name, required=True, type=Path)
    parser.add_argument('--current-commit', required=True)
    args = parser.parse_args()
    current, donor, hepta = (path.resolve(strict=True) for path in (args.current_root, args.donor_root, args.hepta_root))
    roots = (current, donor, hepta)
    if any(a == b or a.is_relative_to(b) or b.is_relative_to(a)
           for i, a in enumerate(roots) for b in roots[i + 1:]):
        raise ValueError('Require three distinct genuine source directories')
    if args.inventory.is_symlink() or args.evidence_directory.is_symlink():
        raise ValueError('Do not follow an output symlink')
    inventory, evidence = args.inventory.resolve(), args.evidence_directory.resolve()
    if any(path.is_relative_to(root) or root.is_relative_to(path)
           for root in roots for path in (inventory, evidence)):
        raise ValueError('Keep new inventory/evidence outside all source roots')
    if evidence.exists():
        raise ValueError('Evidence destination must be absent')
    if args.operation == 'render' and inventory.exists():
        raise ValueError('Render is create-only')
    if not re.fullmatch(r'[0-9a-f]{40}', args.current_commit):
        raise ValueError('Use a fixed actual current commit')
    evidence.mkdir(parents=True, mode=0o700)
    report = {'schema': 'trnm.distributed-source-pair-reference-observation.v2', 'status': 'FAIL',
        'operation': args.operation, 'driver': identity(Path(__file__).read_bytes()),
        'inventory_is_runtime_embedded_payload': False, 'actual_payload_bytes_consumed': False,
        'legacy_generic_inventory_gate': 'HOLD_PREEXISTING_FROZEN_COMPONENTS_IDENTITY',
        'legacy_schema_or_getter_changed': False, 'rust_runtime_consumer_migrated': False,
        'compile_time_include_bytes_migrated': False, 'release_workflow_migrated': False,
        'native_or_worker_qualification': False, 'production_activation': False}

    def save(name, value):
        raw = encode(value)
        (evidence / name).write_bytes(raw)
        return identity(raw)

    try:
        if not all(getattr(sys.flags, key) for key in (
                'isolated', 'no_site', 'no_user_site', 'ignore_environment', 'dont_write_bytecode')):
            raise ValueError('Launch a new Python process with -I -S -B')
        if dict(os.environ) != expected_environment(hepta):
            raise ValueError('Use the complete documented startup environment')
        if any(name == 'hia' or name.startswith('hia.') or name == 'hepta' or name.startswith('hepta.')
               for name in sys.modules):
            raise ValueError('Require a fresh process without preloaded project namespaces')
        if identity((current / CONTRACT_PATH).read_bytes())['sha256'] != CONTRACT_SHA256:
            raise ValueError('Review a new original source-admission interface explicitly')
        if any(identity((root / LEGACY_SCRIPT).read_bytes())['sha256'] != LEGACY_SHA256
               for root in (current, donor)):
            raise ValueError('Original inventory interface differs')
        frontend_before = frontend_capture(hepta)
        report['auxiliary_frontend_before'] = save('auxiliary-frontend-before.json', frontend_before)
        sys.path.insert(0, str(current))
        from hia.platform.worker_ingress_graph_v10 import contract as c
        if c.ROOT != current or Path(c.__file__).resolve() != current / CONTRACT_PATH or c.DONOR != DONOR:
            raise ValueError('Original current module has another real source domain')
        admission = c.reference_admission(current, donor)
        if admission['actual_context']['head'] != args.current_commit or admission['donor_context']['head'] != DONOR:
            raise ValueError('Actual source pair differs from requested fixed commits')
        current_snapshot, donor_snapshot = admission['current_snapshot'], admission['donor_snapshot']
        report['unchanged_full_original_admission'] = save('original-reference-admission.json', admission)
        core = c.graph_core(current, current_snapshot, admission['graph_relation'])
        if not core['all_added_include_closures_checked_by_original_parser'] or core['machine_code_emitted'] is not False:
            raise ValueError('Original Core source admission failed')
        report['unchanged_full_original_core'] = save('original-graph-core.json', core)
        command = [str(Path(sys.executable).resolve(strict=True)), '-I', '-S', '-B', '-c', DONOR_PROGRAM]
        process = subprocess.run(command, cwd=donor, env=expected_environment(hepta), capture_output=True, timeout=120)
        (evidence / 'original-donor-getters.stdout').write_bytes(process.stdout)
        (evidence / 'original-donor-getters.stderr').write_bytes(process.stderr)
        report['original_donor_getters_command'] = {'argv': command, 'cwd': str(donor),
            'complete_environment': expected_environment(hepta), 'returncode': process.returncode,
            'stdout': identity(process.stdout), 'stderr': identity(process.stderr)}
        if process.returncode or process.stderr:
            raise ValueError('Original donor getters/render failed; original refusal is retained')
        getter_result = decode(process.stdout)
        if getter_result['root'] != str(donor) or getter_result['module'] != str(donor / LEGACY_SCRIPT):
            raise ValueError('Getter result has another actual source domain')
        if set(getter_result['getters']) != set(GETTERS):
            raise ValueError('An original getter was omitted')
        donor_render = getter_result['rendered_text'].encode()
        donor_original = (donor / LEGACY_INVENTORY).read_bytes()
        current_original = (current / LEGACY_INVENTORY).read_bytes()
        donor_render_paths = legacy_paths(donor_render)
        donor_committed_paths = legacy_paths(donor_original)
        current_committed_paths = legacy_paths(current_original)
        (evidence / 'original-donor-render.rs.txt').write_bytes(donor_render)
        groups = {'current_legacy_committed_files': {'domain': 'current', 'paths': current_committed_paths},
            'donor_legacy_committed_files': {'domain': 'frozen_hia_donor', 'paths': donor_committed_paths},
            'donor_original_rendered_files': {'domain': 'frozen_hia_donor', 'paths': donor_render_paths},
            'donor_worker_static_inputs': {'domain': 'frozen_hia_donor',
                                           'paths': sorted(getter_result['worker_static_inputs'])}}
        for name in GETTERS:
            paths = getter_result['getters'][name]
            if paths != sorted(set(paths)):
                raise ValueError('Original getter path sequence differs: ' + name)
            groups['donor_original_' + name] = {'domain': 'frozen_hia_donor', 'paths': paths}
        if shutil.which('rg'):
            discovery = ['rg', '--files', 'trillionnium/crates', 'config', '-g', '*.rs',
                         '-g', 'Cargo.toml', '-g', '*.json', '-g', '*.der']
            discovered = subprocess.check_output(discovery, cwd=current, text=True).splitlines()
        else:
            discovery = ['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard',
                         '--', 'trillionnium/crates', 'config']
            raw = subprocess.check_output(discovery, cwd=current)
            discovered = [item.decode() for item in raw.split(b'\0') if item
                if Path(item.decode()).suffix in {'.rs', '.json', '.der'} or Path(item.decode()).name == 'Cargo.toml']
        current_discovery = set(discovered) | {'trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', LEGACY_INVENTORY}
        current_discovery.update(getter_result['worker_static_inputs'])
        groups['current_original_native_path_discovery'] = {'domain': 'current', 'paths': sorted(current_discovery)}
        groups['current_original_graph_core_inputs'] = {'domain': 'current',
            'paths': sorted({name for entry in core['entries'].values() for name in entry['inputs']})}
        groups['current_original_retained_worker_union'] = {'domain': 'current', 'paths': sorted(admission['sources'])}
        snapshots = {'current': current_snapshot, 'frozen_hia_donor': donor_snapshot}
        actual_roots = {'current': current, 'frozen_hia_donor': donor}
        domains = {domain: {'repository': snapshot['context']['origin'], 'commit': snapshot['context']['head'],
            'tree': snapshot['context']['tree'], 'materialization_policy': snapshot['materialization_policy'],
            'active_source_count': snapshot['active_source_count'],
            'genuine_tree_entries': snapshot['genuine_tree_entries'],
            'unmaterialized_tree_paths': snapshot['unmaterialized_tree_paths'],
            'unmaterialized_path_roster': snapshot['unmaterialized_path_roster']}
            for domain, snapshot in snapshots.items()}
        for group in groups.values():
            for name in group['paths']:
                canonical_path(name)
                if name not in snapshots[group['domain']]['sources']:
                    raise ValueError('Existing consumer path is outside the full active capture: ' + name)
        payload = hashlib.sha256(PAYLOAD_PREFIX)
        field(payload, encode(domains))
        records = []
        for domain in DOMAIN_IDS:
            snapshot = snapshots[domain]
            if set(snapshot['sources']) != set(snapshot['git_bindings']):
                raise ValueError('Full original source capture lost a binding')
            for path in sorted(snapshot['sources']):
                records.append(consume(actual_roots[domain], domain, path, snapshot['sources'][path],
                                       snapshot['git_bindings'][path], payload))
        if current_snapshot != c.capture(current, 'reference') or donor_snapshot != c.donor_snapshot(donor):
            raise ValueError('Actual source domain changed during v2 payload consumption')
        if dict(os.environ) != expected_environment(hepta):
            raise ValueError('Environment changed during original source admission')
        frontend_after = frontend_capture(hepta)
        report['auxiliary_frontend_after'] = save('auxiliary-frontend-after.json', frontend_after)
        if frontend_before != frontend_after:
            raise ValueError('Actual frontend source package changed')
        different = sorted(name for name in set(current_snapshot['sources']) & set(donor_snapshot['sources'])
            if current_snapshot['sources'][name] != donor_snapshot['sources'][name]
            or current_snapshot['git_bindings'][name] != donor_snapshot['git_bindings'][name])
        manifest = {'schema': SCHEMA, 'source_domains': domains, 'records': records, 'consumer_groups': groups,
            'auxiliary_frontend': frontend_before,
            'payload_commitment': {'algorithm': 'sha256', 'framing': 'length64be-domain-metadata-and-actual-files.v2',
                'prefix_hex': PAYLOAD_PREFIX.hex(), 'sha256': payload.hexdigest(),
                'records': len(records), 'actual_bytes': sum(row['bytes'] for row in records)},
            'same_path_different_domain_identity': different,
            'source_admission_interfaces': {'current_v10_contract': CONTRACT_SHA256,
                'unchanged_legacy_inventory_script': LEGACY_SHA256},
            'legacy_inventory_sources': {'current_committed': identity(current_original),
                'donor_committed': identity(donor_original), 'donor_original_rendered': identity(donor_render),
                'donor_original_render_matches_committed': donor_original == donor_render},
            'original_graph_relation': admission['graph_relation'],
            'original_core_input_projection': {name: entry['inputs'] for name, entry in core['entries'].items()},
            'claims': {'full_active_capture_in_both_domains': True, 'actual_payload_read_by_reference_verifier': True,
                'manifest_contains_embedded_payload': False, 'old_generic_gate_became_pass': False,
                'original_frozen_hash_rebound': False, 'current_relabelled_as_frozen_donor': False,
                'runtime_consumer_migrated': False, 'native_or_worker_qualified': False, 'production_activation': False}}
        raw = encode(manifest)
        if args.operation == 'render':
            publish_new(inventory, raw)
        else:
            actual = inventory.read_bytes()
            if encode(decode(actual)) != actual or actual != raw:
                raise ValueError('Exact v2 inventory differs from both actual source domains')
        report.update(status='REFERENCE_SOURCE_PAIR_INVENTORY_V2_PASS_WITH_LEGACY_HOLD',
            actual_payload_bytes_consumed=True, inventory={'path': str(inventory), **identity(raw)},
            payload_commitment=manifest['payload_commitment'], source_domains=domains,
            old_consumer_group_counts={name: len(group['paths']) for name, group in groups.items()},
            same_path_different_domain_identity_count=len(different),
            donor_original_render_matches_committed=donor_original == donor_render,
            original_parser_roots=len(core['entries']),
            all_original_outputs_preserved_in_evidence=True, source_unchanged=True)
    except BaseException as error:
        report['failure'] = repr(error)
        (evidence / 'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        save('result.json', report)
        print(json.dumps({'status': report['status'], 'failure': report.get('failure'),
                          'payload_commitment': report.get('payload_commitment')}), flush=True)


if __name__ == '__main__':
    main()
