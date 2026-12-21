import hashlib, json, os, sys
from pathlib import Path

raw, prereg_path, proof_path, output = map(Path, sys.argv[1:5])
prereg = json.loads(prereg_path.read_text())
proof = json.loads(proof_path.read_text())
rows = [json.loads(line) for line in raw.read_text().splitlines() if line.strip()]
obs = [row['observation'] for row in rows if row['event'] == 'observation']
checks = 0

def check(value, label):
    global checks
    checks += 1
    if not value:
        raise AssertionError(label)

def parse_process(raw_text):
    result = {}
    for line in raw_text.splitlines():
        name, value = line.split(':', 1)
        check(name not in result, 'unique process I/O key')
        result[name] = int(value.strip())
    return result

check(len(obs) == 36, 'full observations')
check(prereg['filesystem']['mount']['filesystem_type'] == 'ext4', 'registered filesystem')
check(proof['complete'] is True and proof['destination_observed'] is True, 'actual native destination path')
check(1 <= proof['polls'] <= 31, 'metadata scan bound')
check(proof['read_file_contents'] is False and proof['metadata_only'] is True, 'metadata-only probe')
check(proof['errors'] == [], 'no missing path probe')
basename = set()
for capture in proof['captures']:
    check(capture['actual_open_path'].startswith(prereg['env_delta']['TMPDIR'] + '/'), 'actual path below explicit TMPDIR')
    check(capture['st_dev'] == prereg['filesystem']['st_dev'], 'actual open-file device')
    check(capture['device_major'] == prereg['filesystem']['device_major'] and capture['device_minor'] == prereg['filesystem']['device_minor'], 'major/minor agreement')
    check(capture['device_matches_preregistered_ext4'] is True, 'device consistency marker')
    basename.add(Path(capture['actual_open_path'].removesuffix(' (deleted)')).name)
check('source.sqlite' in basename and 'destination.sqlite' in basename, 'both real fixture and receiver database observed')
keys = ['rchar', 'wchar', 'syscr', 'syscw', 'read_bytes', 'write_bytes', 'cancelled_write_bytes']
totals = dict.fromkeys(keys, 0)
io_available = 0
per_row = []
for value in obs:
    resources = value['normal_phase']['resources']
    check(resources['declared_cpu_and_process_io_complete'] is True, 'declared bookends complete')
    check(resources['bookends_bracket_transfer'] is True, 'resource sample order')
    before, after = resources['before']['process_io'], resources['after']['process_io']
    check(before['available'] is True and after['available'] is True, 'both raw process I/O samples')
    b, a = parse_process(before['raw']), parse_process(after['raw'])
    check(set(b) == set(keys) and set(a) == set(keys), 'exact process I/O fields')
    d = resources['process_io_delta']
    check(d['status'] == 'COMPLETE', 'process delta complete')
    check(d['missing_at_one_bookend'] == [] and d['regressed_counters'] == [], 'no missing/regressed samples')
    delta = {}
    for key in keys:
        check(a[key] >= b[key], 'nonnegative native I/O difference')
        delta[key] = a[key] - b[key]
        check(delta[key] == d['counters'][key], 'recomputed native I/O delta ' + key)
        totals[key] += delta[key]
    if resources['cgroup_io_available']:
        io_available += 1
    else:
        check(resources['cgroup_io_delta']['counters'] is None, 'unavailable cgroup I/O is null')
        check(resources['missing_io_is_zero'] is False, 'missing I/O never treated as zero')
    check(resources['process_io_write_bytes_is_durable_write_completion'] is False, 'write accounting not durable completion')
    per_row.append({'payload_bytes': value['payload_bytes'], 'mode': value['mode'],
                    'source_budget_on': value['source_budget_on'], 'repeat': value['repeat'], 'process_io_delta': delta})
check(totals['write_bytes'] > 0, 'native write accounting observed on ext4 cohort')
names = list(obs[0]['normal_phase']['client']['phases'])
times = {name: {unit: sum(o['normal_phase']['client']['phases'][name][unit] for o in obs)
                for unit in ['wall_ns', 'thread_cpu_ns']} for name in names}
complete = sum(o['complete_transfer_wall_ns'] for o in obs)
result = {
    'schema': 'trnm-r4-independent-ext4-path-and-io-v1', 'status': 'PASS_INDEPENDENT_EXT4_PATH_AND_IO',
    'raw_sha256': hashlib.sha256(raw.read_bytes()).hexdigest(), 'checks': checks,
    'observations': len(obs), 'actual_open_files_observed': len(proof['captures']),
    'actual_source_and_destination_devices_match_ext4': True, 'metadata_probe_polls': proof['polls'],
    'process_io_sum_delta': totals, 'cgroup_io_available_observations': io_available,
    'sum_complete_transfer_wall_ns': complete, 'sum_consumer_phase_times': times,
    'publication_fraction_of_sum_complete_transfer_wall': times['receiver_chunk_publish']['wall_ns'] / complete,
    'per_row': per_row, 'native_executions_added': 0,
    'limitations': [
        'native /proc/self/io bookends are not atomic per-stage physical-device counters',
        'write_bytes accounts storage I/O; it is not exclusive fsync latency or proof of completed durable writes',
        'read_bytes may remain zero for warm OS cache; no cold-read device benchmark',
        'the bounded external path probe is disclosed and no causal speedup comparison with tmpfs is made',
        'one shared-host ext4 cohort; no power-cut, hardware cache reliability, WAN or whole-chain qualification',
    ],
    'power_loss_durability_qualification': False, 'whole_chain_qualification': False,
}
output.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({key: value for key, value in result.items() if key != 'per_row'}))
