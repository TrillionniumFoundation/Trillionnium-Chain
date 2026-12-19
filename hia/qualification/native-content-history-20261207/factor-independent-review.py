from pathlib import Path
import hashlib
import json
import random
import sys

ROOT = Path('/home/agent/trnm-hia-77729e81c62e/chain-hia')
sys.path.insert(0, str(ROOT))
from hia.tests.test_integer_factor_binding import IntegerFactorBinding, OUTPUT, WORK, COEFFICIENTS

case = IntegerFactorBinding()
IntegerFactorBinding.setUpClass()
try:
    rng = random.Random(0xFACC2026)
    raw = []
    for index in range(16):
        rank = 1 + index % 2
        parent = [rng.randint(-32000, 32000) for _ in range(COEFFICIENTS)]
        factors = [rng.randint(-7, 7) for _ in range(260 * rank)]
        raw.append(case.base(index % 3, rank, factors=factors, coefficients=parent,
                             round_number=rng.randrange(1 << 64)))
    factors = [32767, 32767] * 3 + [32767] * 257 + [-32767] * 257
    factors[-1] += 1
    raw.append(case.base(2, 2, factors=factors))
    valid, original = case.produced(raw)
    case.compare(valid, codes=[0] * len(valid))
    changed = []
    for index in range(240):
        frame = bytearray(valid[index % len(valid)])
        for _ in range(rng.randrange(1, 4)):
            position = rng.randrange(len(frame))
            frame[position] ^= rng.randrange(1, 256)
        changed.append(bytes(frame))
    case.compare(changed)
    malformed = [valid[0][:length] for length in (0, 1, 762, 7924, 8685)]
    malformed += [valid[-1] + b'\x00', valid[0] + b'\x00']
    case.compare(malformed)
    case.compare([valid[0]] * 4, expected=[(102, b'', b'')] * 4,
                 capacities=[(0, WORK), (OUTPUT - 1, WORK), (OUTPUT, 0), (OUTPUT, WORK - 1)])
    case.compare([valid[0]], codes=[0])
    print(json.dumps({'review': 'independent_integer_factor_binding', 'valid_sources': len(valid),
                      'random_mutations': len(changed), 'extra_refusals': len(malformed) + 4,
                      'native_calls': IntegerFactorBinding.proof['native_calls'],
                      'mismatch': False}, sort_keys=True))
finally:
    IntegerFactorBinding.tearDownClass()
    IntegerFactorBinding.doClassCleanups()
