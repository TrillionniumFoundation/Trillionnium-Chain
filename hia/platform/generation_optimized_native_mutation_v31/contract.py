"""V31 changes the linked signing authority; the V29 mutation ABI stays intact."""
from pathlib import Path

PROFILE = Path('hia/platform/generation_optimized_native_mutation_v31')
MUTATION_PROFILE = Path('hia/platform/generation_native_mutation_v29')
WITNESS_PROFILE = Path('hia/platform/generation_witness_optimized_native_stack_v30')
IMAGE_NAME = 'generation-optimized-native-mutation-v31.so'
BUILD_SCHEMA = 'trnm.generation-optimized-native-mutation-build.v31'
BUILD_STATUS = 'OPTIMIZED_NATIVE_MUTATION_EMITTED_NOT_EXECUTED'
QUALIFICATION_SCHEMA = 'trnm.generation-optimized-native-mutation-qualification.v31'
QUALIFICATION_STATUS = 'OPTIMIZED_NATIVE_MUTATION_DOMAIN_PASS'

V20_OBJECTS = ('v11-carrier.o', 'v11-step-private.o', 'v11-snapshot-private.o',
               'frame-private.o', 'cleanup-private.o', 'callback-private.o', 'carrier.o')
V21_ROLES = ('frame', 'fence', 'step', 'replay_commit', 'owner', 'snapshot', 'append')
MUTATION_OBJECTS = ('checkpoint-private.o', 'coordinator-private.o',
                    'checkpoint-carrier.o', 'mutation-carrier.o', 'factory-carrier.o')
TYPED_OBJECTS = ('v17-v16-carrier.o', 'v17-v16-step-private.o', 'v17-binding-private.o',
                 'v17-admission-private.o', 'v17-carrier.o', 'physical-private.o',
                 'terminal-private.o', 'carrier.o')
V30_OBJECTS = tuple('typed-' + name for name in TYPED_OBJECTS) + (
    'cached-owned.o', 'optimized-auth-private.o', 'cached-verify-private.o',
    'cached-profile-private.o', 'linux-io.o')
REMOVED_OBJECTS = tuple('v27-' + name for name in (
    tuple('typed-' + name for name in TYPED_OBJECTS) + (
        'cached-owned.o', 'cached-auth-private.o', 'cached-verify-private.o',
        'cached-profile-private.o', 'linux-io.o')))
RETAINED_OBJECTS = tuple('v20-' + name for name in V20_OBJECTS) + tuple(
    'v21-' + role + '-private.o' for role in V21_ROLES) + ('v21-carrier.o',) + MUTATION_OBJECTS
NATIVE_OBJECTS = tuple('v20-' + name for name in V20_OBJECTS) + tuple(
    'v30-' + name for name in V30_OBJECTS) + tuple(
    'v21-' + role + '-private.o' for role in V21_ROLES) + ('v21-carrier.o',) + MUTATION_OBJECTS
PROVIDER_OBJECTS = ('provider-sqlite.o', 'provider-witness.o', 'provider-provider.o')
LINK_FLAGS = '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions'
COMPILER_SHA = '87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'


def profile():
    from hia.platform.generation_witness_optimized_native_stack_v30.contract import authority_profile
    return {
        'schema': 'trnm.generation-optimized-native-mutation-profile.v31',
        'mutation_abi_version': 'v29',
        'mutation_program_version': 'v29',
        'witness_composition_version': 'v30',
        'signing_authority': authority_profile(),
        'observer_source': 'hia/tests/rust_generation_native_mutation_v29_reference.rs',
        'observer_wire_schemas_preserved': True,
        'mutation_program_bytes_changed': False,
        'stored_schema_changed': False,
        'signed_domain_changed': False,
        'original_exchange_budget_ns': 250_000_000,
        'native_object_count': 33,
        'provider_object_count': 3,
        'public_symbol_count': 62,
        'predecessor_qualification_inherited': False,
    }


def object_origin(name, retained_directory, witness_directory):
    """Return the sole admitted source object for a final-link position."""
    if name not in NATIVE_OBJECTS:
        raise ValueError('Unreviewed V31 native object: ' + name)
    if name.startswith('v30-'):
        return 'optimized_witness', Path(witness_directory) / name[4:]
    return 'retained_mutation', Path(retained_directory) / name
