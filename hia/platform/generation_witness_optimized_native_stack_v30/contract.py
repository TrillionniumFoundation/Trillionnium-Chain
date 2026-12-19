"""Explicit optimized authority identity; the frozen V24 owned carrier is separate."""
from hia.platform.generation_witness_optimized_native_stack_v30.binding import ROOT, identity, need

AUTH_SOURCE = 'hia/platform/pq_sign_optimized_v28/auth.hepta'
AUTH_IDENTITY = {'bytes': 458954,
    'sha256': '01f68e2248d7323e7656000e3750ce631ef145f0f985864aaff4a95d0ddacb51'}
AUTH_COUNTS = {'functions': 127, 'blocks': 1408, 'operations': 7596,
               'max_blocks_per_function': 114}
COMPILER_LIMITS = {'functions': 128, 'blocks': 1536, 'operations': 8192,
                   'blocks_per_function': 256}


def unit_stem(role):
    need(role in ('auth', 'verify', 'profile'), 'Unreviewed PQ unit role')
    return 'optimized-auth' if role == 'auth' else 'cached-' + role


def authority_profile(program=None):
    need(identity(ROOT / AUTH_SOURCE) == AUTH_IDENTITY, 'The explicit V28 authority bytes changed')
    if program is not None:
        functions = program['functions']
        counts = {'functions': len(functions),
                  'blocks': sum(len(fn['blocks']) for fn in functions),
                  'operations': sum(len(block['ops']) for fn in functions for block in fn['blocks']),
                  'max_blocks_per_function': max(len(fn['blocks']) for fn in functions)}
        need(counts == AUTH_COUNTS, 'The complete optimized authority Core differs')
    return {'schema': 'trnm.witness-optimized-signing-authority.v30',
            'authority_version': 'v28', 'source': AUTH_SOURCE, 'source_identity': dict(AUTH_IDENTITY),
            'core_counts': dict(AUTH_COUNTS), 'unchanged_compiler_limits': dict(COMPILER_LIMITS),
            'owned_cache_carrier_version': 'v24', 'random_algorithm_changed': False,
            'rejection_order_changed': False, 'original_exchange_budget_ns': 250_000_000,
            'host_crypto_callback': False, 'whole_witness_deadline_qualified': False}
