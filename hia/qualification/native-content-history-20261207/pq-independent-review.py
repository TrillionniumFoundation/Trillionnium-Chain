from pathlib import Path
import hashlib
import json
import random
import struct
import subprocess
import sys

ROOT = Path('/home/agent/trnm-hia-77729e81c62e/chain-hia')
sys.path.insert(0, str(ROOT))
from hia.tests.test_pq_content_checked import build_reference, original_sources
from hia.platform.pq_content_checked.build import build

HERE = Path('/tmp/trnm-pq-content-independent-review')
U64 = struct.Struct('<Q')
SOURCES = [ROOT / name for name in (
    'hia/platform/pq_content_checked/controller.hepta',
    'hia/platform/pq_content_checked/emitter.hepta',
    'hia/platform/pq_content_checked/build.py',
    'hia/platform/pq_content_checked/README.md',
    'hia/tests/test_pq_content_checked.py',
    'hia/tests/rust_pq_content_checked_reference.rs',
    'hia/components.json',
)]

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

before = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in SOURCES}
original_before = original_sources()
reference, original_proof = build_reference(HERE)
image, native_proof = build(HERE / 'native')
(HERE / 'original-build.json').write_text(json.dumps(original_proof, indent=2, sort_keys=True))
cases = []
fixtures = []
failed = []

def invoke(executable, raw, prefix, arguments=()):
    run = subprocess.run([str(executable), *map(str, arguments)], input=raw,
                         capture_output=True, timeout=40)
    (HERE / f'{prefix}.input').write_bytes(raw)
    (HERE / f'{prefix}.stdout').write_bytes(run.stdout)
    (HERE / f'{prefix}.stderr').write_bytes(run.stderr)
    return run

def fixture(algorithm, kind, signers, content):
    name = f'fixture-{len(fixtures):03}'
    run = invoke(reference, content, name, ('--fixture', algorithm, kind, signers))
    assert run.returncode == 0 and not run.stderr, (name, run.returncode, run.stderr)
    fixtures.append({'name': name, 'algorithm': algorithm, 'kind': kind,
                     'signers': signers, 'content_bytes': len(content), 'sha256': sha(run.stdout)})
    return run.stdout

def decode(raw):
    key_stop = 176 + U64.unpack_from(raw, 16)[0]
    header, keys, rows = raw[:176], raw[176:key_stop], []
    at = key_stop
    for _ in range(U64.unpack_from(raw, 24)[0]):
        expected_n, wire_n, content_n = struct.unpack_from('<QQQ', raw, at)
        context, claim = raw[at+24:at+165], raw[at+165:at+378]
        at += 378
        expected = raw[at:at+expected_n]
        at += expected_n
        wire = raw[at:at+wire_n]
        at += wire_n
        content = raw[at:at+content_n]
        at += content_n
        rows.append(dict(context=context, claim=claim, expected=expected, wire=wire, content=content))
    assert at == len(raw)
    return header, keys, rows

def replace(raw, at, value):
    return raw[:at] + value + raw[at+len(value):]

def encode(base, rows, *, reads=None, byte_budget=None, keys=None, header=None):
    h, k, _ = decode(base)
    h = bytearray(h if header is None else header)
    k = k if keys is None else keys
    U64.pack_into(h, 16, len(k))
    U64.pack_into(h, 24, len(rows))
    if reads is not None: U64.pack_into(h, 32, reads)
    if byte_budget is not None: U64.pack_into(h, 40, byte_budget)
    out = bytes(h) + k
    for row in rows:
        out += struct.pack('<QQQ', len(row['expected']), len(row['wire']), len(row['content']))
        out += b''.join(row[key] for key in ('context', 'claim', 'expected', 'wire', 'content'))
    assert len(out) <= 2 << 20
    return out

def statuses(raw):
    assert raw[:8] == b'PCRES001'
    count, kind, detail = struct.unpack_from('<QQQ', raw, 8)
    assert len(raw) == 32 + count*1536
    return [(kind, detail)] if kind else [struct.unpack_from('<QQ', raw, 32+i*1536) for i in range(count)]

def compare(raw, label, *, all_success=False):
    name = f'case-{len(cases):03}-{label}'
    original = invoke(reference, raw, name + '-rust')
    native = invoke(image, raw, name + '-native')
    row = dict(name=name, input_sha256=sha(raw), input_bytes=len(raw),
               attempts=U64.unpack_from(raw, 24)[0], original_returncode=original.returncode,
               native_returncode=native.returncode, original_stdout_sha256=sha(original.stdout),
               native_stdout_sha256=sha(native.stdout), original_stderr_sha256=sha(original.stderr),
               native_stderr_sha256=sha(native.stderr))
    success = (original.returncode == native.returncode == 0 and original.stderr == native.stderr == b''
               and original.stdout == native.stdout)
    if success:
        row['statuses'] = statuses(original.stdout)
        if all_success:
            success = all(pair == (0, 0) for pair in row['statuses'])
    row['pass'] = success
    cases.append(row)
    if not success: failed.append(row)
    if len(cases) % 10 == 0 or not success:
        print(json.dumps({'cases': len(cases), 'attempts': sum(c['attempts'] for c in cases),
                          'last': name, 'pass': success}), flush=True)
    return original.stdout

def resign(raw, label):
    run = invoke(reference, raw, 'resign-' + label, ('--resign',))
    assert run.returncode == 0 and not run.stderr, (label, run.returncode, run.stderr)
    return run.stdout

# Independent positive SHA-512 padding/block/reader boundaries. Three signers
# also exercises a signer-count remainder not present in the original corpus.
lengths = (0, 1, 58, 59, 60, 74, 75, 76, 127, 128, 129, 186, 187, 188, 8191, 8192, 8193)
bases = {}
for algorithm in (2, 3):
    for index, length in enumerate(lengths):
        content = bytes((j*73+index) & 255 for j in range(length))
        raw = fixture(algorithm, 1 if index % 2 else 5, 3, content)
        compare(raw, f'padding-{algorithm}-{length}', all_success=True)
        if length == 59: bases[algorithm] = raw

for algorithm, base in bases.items():
    header, pins, [row] = decode(base)
    rows = []
    # Fully consistent newly signed claims bind full u64 generation and
    # independently varied nonzero instance and complete content.
    for generation, instance in ((1, bytes([255])*64), ((1 << 64)-1, bytes(63)+b'\x01')):
        context = replace(replace(row['context'], 69, instance), 133, generation.to_bytes(8, 'big'))
        claim_header = context + len(row['content']).to_bytes(8, 'big')
        claim = claim_header + hashlib.sha512(b'TRNM/CPQ1/FullContent/SHA512/v1\0' + claim_header + row['content']).digest()
        signer_count = U64.unpack_from(row['expected'], 48)[0]
        payload_at = 64 + 64*signer_count
        expected = replace(row['expected'][:payload_at], 8, U64.pack(generation)) + claim
        rows.append(row | dict(context=context, claim=claim, expected=expected))
    compare(resign(encode(base, rows), f'generation-{algorithm}'), f'new-generations-{algorithm}', all_success=True)
    # Rotate/reverse raw pins; sorting must be native and preserve the full result.
    count = U64.unpack_from(pins)[0]
    items, at = [], 8
    for _ in range(count):
        size = U64.unpack_from(pins, at)[0]
        items.append(pins[at:at+8+size]); at += 8+size
    assert at == len(pins)
    for index, keys in enumerate((items[1:]+items[:1], list(reversed(items)))):
        compare(encode(base, [row], keys=U64.pack(count)+b''.join(keys)),
                f'pin-order-{algorithm}-{index}', all_success=True)
    bad_claim = row | {'claim': replace(row['claim'], 68, b'\xff')}
    bad_context = row | {'context': replace(row['context'], 4, bytes(64))}
    wrong = row | {'content': row['content'] + b'\x00'}
    damaged = row | {'wire': replace(row['wire'], len(row['wire'])-7, b'\xff'*7)}
    mixed = [row, bad_claim, bad_context, wrong, damaged, row, bad_claim, row, bad_context, wrong]
    for reads, byte_budget in ((3, 1 << 64-1), (99, 181), (99, 180), (4, 240)):
        compare(encode(base, mixed, reads=reads, byte_budget=byte_budget),
                f'mixed-sticky-{algorithm}-{reads}-{byte_budget}')
    compare(encode(base, [wrong, row]*14), f'three-signer-budget-{algorithm}')
    # Zero content budget must not override actual original constructor errors.
    duplicates = U64.pack(2) + items[0]*2
    for index, h in enumerate((header, replace(header, 80, bytes(32)),
                                replace(header, 112, bytes(32)),
                                replace(header, 144, bytes(4)))):
        compare(encode(base, [], header=h, keys=duplicates, reads=0, byte_budget=0),
                f'constructor-order-{algorithm}-{index}')

# Cross-field mutations, keeping the private transport structurally exact.
# Alter multiple fields in both expected and observed portions, including both
# halves of generation, expected-envelope numeric fields and signer arrays.
rng = random.Random(0x5911A773)
for algorithm, base in bases.items():
    row = decode(base)[2][0]
    rows = []
    for _ in range(150):
        mutated = dict(row)
        fields = rng.sample(('claim', 'context', 'expected', 'wire', 'content'), rng.randint(2, 4))
        for field in fields:
            raw = bytearray(mutated[field])
            choices = list(range(len(raw)))
            if field == 'expected':
                choices = list(range(8, 48)) + list(range(64, len(raw)))
            for _ in range(rng.randint(1, 4)):
                raw[rng.choice(choices)] ^= rng.randint(1, 255)
            mutated[field] = bytes(raw)
        rows.append(mutated)
    for at in range(0, len(rows), 30):
        compare(encode(base, rows[at:at+30]), f'cross-mutation-{algorithm}-{at}')

# A genuine signature at the exact whole-input bound exercises the complete
# content hash and actual successful publication, rather than only refusal.
empty = fixture(2, 4, 1, b'')
remaining = (2 << 20) - len(empty)
content = (bytes(range(256)) * ((remaining+255)//256))[:remaining]
large = fixture(2, 4, 1, content)
assert len(large) == 2 << 20
compare(large, 'exact-two-mib-positive', all_success=True)

after = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in SOURCES}
assert after == before, 'reviewed source changed during independent execution'
assert original_sources() == original_before, 'original source changed during review'
report = {'schema':'trnm.pq-content-independent-review.v1', 'result':'PASS' if not failed else 'FAIL',
          'script_sha256':sha(Path(__file__).read_bytes()), 'sources':before,
          'artifact_sha256':native_proof['artifact_sha256'], 'original':original_proof,
          'native_build':native_proof, 'batches':len(cases),
          'attempts':sum(row['attempts'] for row in cases), 'fixtures':fixtures,
          'cases':cases, 'failed':failed}
(HERE / 'proof.json').write_text(json.dumps(report, sort_keys=True, indent=2)+'\n')
print(json.dumps({'result':report['result'], 'batches':report['batches'], 'attempts':report['attempts'],
                  'artifact_sha256':report['artifact_sha256'], 'failed':len(failed)}, sort_keys=True), flush=True)
if failed: raise SystemExit(1)
