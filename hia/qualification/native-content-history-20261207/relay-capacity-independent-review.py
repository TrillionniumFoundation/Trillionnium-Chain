"""Independent full-map identity probes against the original private Relay maps."""
import json
import unittest
from hia.tests import test_relay_auth_history as m

T = next(value for value in vars(m).values() if isinstance(value, type)
         and issubclass(value, unittest.TestCase) and value.__module__ == m.__name__)
T.setUpClass()
case = T('test_real_100000_full_key_capacity_fixture_is_separate_from_history_entry')
try:
    key = T.public_key
    indices = (0, 1, 9, 10, 9999, 50000, 99999)
    inputs, expected = [], []
    for chain in (m.CHAIN, '容量-\x00链'):
        for kind in (1, 2):
            rows, statuses = [], []
            for index in indices:
                changes = dict(chain=chain, session='capacity-session', sender='capacity-sender')
                if kind == 1:
                    changes.update(task=f'capacity-task-{index}', nonce=f'probe-{index}')
                    status, last, present = 31, 1, 0
                else:
                    changes.update(task='capacity-task', nonce=f'capacity-nonce-{index}')
                    status, last, present = 33, 0, 1
                rows.append((m.frame(key, **changes), 1000, 1000))
                statuses.append((status, last, present))
            changes = dict(chain=chain, session='capacity-session', sender='capacity-sender')
            if kind == 1:
                changes.update(task='capacity-task-100000', nonce='absent')
            else:
                changes.update(task='capacity-task', nonce='capacity-nonce-100000')
            rows.append((m.frame(key, **changes), 1000, 1000))
            statuses.append((34, 0, 0))
            inputs.append(b'RLCF0001' + m.U64.pack(kind) + m.U64.pack(100000)
                          + m.history(key, rows, chain=chain))
            expected.append(statuses)
    observations = case.compare(inputs, capacity=True)
    for actual, wanted in zip(observations, expected, strict=True):
        case.assertEqual([(row[0], row[5], row[6]) for row in actual], wanted)
        case.assertTrue(all(row[1:3] == (0, 0) for row in actual))
    print(json.dumps({'independent_full_map_batches':len(inputs), 'queried_keys_per_batch':len(indices)+1,
                      'native_calls':len(inputs)*2, 'native_full_records':len(inputs)*2*100000,
                      'original_full_records':len(inputs)*100000, 'mismatches':0,
                      'unicode_and_interior_nul_chain':True},sort_keys=True),flush=True)
finally:
    T.tearDownClass()
    T.doClassCleanups()
