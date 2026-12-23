#!/usr/bin/env python3
"""Reproduce bounded source identity and arithmetic; this is not a benchmark."""
import ast
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent


def constant(filename, name):
    text = (ROOT / 'source' / filename).read_text()
    expression = re.search(r'(?:pub )?const ' + re.escape(name) + r':[^=]+=(.*?);', text, re.S).group(1)
    expression = expression.strip().replace('_', '')

    def integer(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return node.value
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
            return integer(node.left) * integer(node.right)
        raise ValueError('Unsupported constant expression')

    return integer(ast.parse(expression, mode='eval').body)


rows = json.loads((ROOT / 'source_manifest.json').read_text())
for row in rows:
    data = (ROOT / 'source' / row['file']).read_bytes()
    actual = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
    row.update(actual_git_blob=actual, byte_length=len(data), matches_remote_blob=actual == row['expected_git_blob'])
assert all(row['matches_remote_blob'] for row in rows), 'Source differs from retrieved remote Git blob'

cap = constant('bep52_peer__release.rs', 'MAX_CELL_BEP52_RELEASE_PAYLOAD_V2')
chunks = constant('bep52_peer__release.rs', 'MAX_CELL_BEP52_RELEASE_CHUNKS_V2')
chunk_bytes = constant('manifest.rs', 'MAX_CHUNK_BYTES')
window = constant('bep52_storage__peer__window.rs', 'MAX_CELL_BEP52_REQUEST_WINDOW_V1')
peers = constant('bep52_storage__peer__parallel.rs', 'MAX_CELL_BEP52_PARALLEL_PEERS_V1')
assert cap == chunks * chunk_bytes == 16 * 1024**3

models = []
for parameters in [7_000_000_000, 8_000_000_000, 70_000_000_000]:
    data_bytes = parameters * 2
    models.append({
        'parameter_count': parameters,
        'hypothetical_dtype': 'BF16',
        'weight_bytes_excluding_metadata': data_bytes,
        'weight_GiB': data_bytes / 1024**3,
        'fits_complete_release_payload_cap': data_bytes <= cap,
        'hypothetical_cold_wire_lower_bound_seconds_1Gbps': data_bytes * 8 / 1e9,
    })

windows = []
for requests in [1, window]:
    for suppliers in [1, peers]:
        for rtt in [0.02, 0.1, 0.2]:
            windows.append({
                'requests_per_peer': requests, 'peers': suppliers, 'RTT_seconds': rtt,
                'ideal_request_window_MiB_per_second': suppliers * requests * 16384 / rtt / 1024**2,
            })

result = {
    'schema': 'trnm.audit.storage.capacity.observation.v1',
    'kind': 'source_identity_and_arithmetic_only_not_runtime_benchmark',
    'source_sha': '8089632b9307882fdade69e20d951bcdcf6d3d15',
    'source_hash_checks': rows,
    'constants': {
        'complete_release_bytes': cap, 'complete_release_chunks': chunks,
        'max_storage_chunk_bytes': chunk_bytes, 'max_BEP52_request_window': window,
        'max_BEP52_parallel_peers': peers, 'private_chunk_staging_max_bytes': peers * chunk_bytes,
    },
    'model_capacity_scenarios': models,
    'ideal_BDP_scenarios': windows,
    'limitations': [
        'No Cargo build or native tests executed by this subagent.',
        'Theoretical transfer lower bounds omit metadata, protocol overhead, queueing, loss, disk writes, complete verification, CPU/GPU allocation and inference.',
        'The request-window model assumes sufficient distinct pieces, homogeneous RTT and continuously available providers; it is not a measured throughput claim.',
        'These limits apply to this explicitly selected BEP52 complete-release V2 profile, not to the entire decentralized storage network.',
    ],
}
(ROOT / 'capacity_observation.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({'matched_source_blobs': len(rows), 'constants': result['constants'], 'model_capacity_scenarios': models}, indent=2))
