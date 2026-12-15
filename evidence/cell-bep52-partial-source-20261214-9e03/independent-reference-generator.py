import hashlib, json, struct, sys
from pathlib import Path
PAYLOADS = (8 * 1024 * 1024 + 252, 16 * 1024 * 1024 + 252)
BATCH = 8192
rows = []
for payload in PAYLOADS:
    count, remainder = divmod(payload - 4104, 4)
    assert remainder == 0 and 2 * count + 1 < 2**24
    source = hashlib.sha256()
    output = hashlib.sha256()
    for begin in range(0, count, BATCH):
        end = min(begin + BATCH, count)
        fmt = '<' + 'f' * (end - begin)
        source.update(struct.pack(fmt, *range(begin, end)))
        output.update(struct.pack(fmt, *range(2 * begin + 1, 2 * end + 1, 2)))
    rows.append({'tensor_payload_bytes': payload, 'tensor_elements': count,
        'tensor_input_sha256': source.hexdigest(), 'all_output_sha256': output.hexdigest(),
        'first_expected_output': 1, 'last_expected_output': 2 * count - 1})
record = {'schema': 'partial-release-independent-integer-reference-v1',
    'python': sys.version, 'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'method': 'Independent CPython integer ranges packed as explicit little-endian F32; generator reads no CAS, Rust output or floating-point multiply/add results',
    'batch_elements': BATCH, 'cases': rows}
print(json.dumps(record, indent=2))
