"""Execute actual V20 constructor lifetimes in an isolated stdlib-only process."""
import ctypes as C
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys

P = C.c_void_p
U = C.c_uint64
PHYSICAL = C.CFUNCTYPE(U, P, U, P, U, P, U)
RELEASE = C.CFUNCTYPE(None, P)


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


class Result(C.Structure):
    _fields_ = [('status', U), ('owner', P)]


class View(C.Structure):
    _fields_ = [('data', P), ('size', U)]


class Descriptor(C.Structure):
    _fields_ = [('signing', P), ('physical', P), ('context', P),
                ('release', P), ('audit', P), ('audit_context', P)]


def function(library, name, arguments, result):
    value = getattr(library, name)
    value.argtypes = arguments
    value.restype = result
    return value


class Library:
    def __init__(self, path, expected, injected):
        self.path = Path(path)
        self.raw = self.path.read_bytes()
        need(hashlib.sha256(self.raw).hexdigest() == expected, 'Actual native image identity changed')
        self.fd = os.memfd_create('trnm-generation-v20-probe', os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC)
        with os.fdopen(os.dup(self.fd), 'wb') as stream:
            stream.write(self.raw)
        need(fcntl.fcntl(self.fd, getattr(fcntl, 'F_ADD_SEALS', 1033), 15) == 0
             and fcntl.fcntl(self.fd, getattr(fcntl, 'F_GET_SEALS', 1034)) == 15,
             'Actual image capture is not sealed')
        self.dll = C.CDLL('/proc/self/fd/' + str(self.fd), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        prefix = 'trnm_generation_recoverable_owner_v20_'
        self.new = function(self.dll, prefix + 'new', [P, U, P, P, P, P], Result)
        self.read = function(self.dll, prefix + 'read', [P, P, P, U], U)
        self.request = function(self.dll, prefix + 'request', [P, P, U, P, U], U)
        for name in ('is_quarantined', 'is_witness_unavailable', 'construction_error', 'close'):
            setattr(self, name, function(self.dll, prefix + name, [P], U))
        self.seed = function(self.dll, 'trnm_pq_seed_copy', [P, U], Result)
        self.identity = function(self.dll, 'trnm_pq_public_spki_from_seed', [P], Result)
        self.spki = function(self.dll, 'trnm_pq_identity_spki', [P], View)
        self.key_id = function(self.dll, 'trnm_pq_identity_key_id', [P], View)
        self.signing = function(self.dll, 'trnm_pq_signing_from_owned_seed', [P, P], Result)
        self.kind = function(self.dll, 'trnm_pq_kind', [P], U)
        self.drop = function(self.dll, 'trnm_pq_drop', [P], U)
        self.injected = injected
        if injected:
            self.control = function(self.dll, 'trnm_test_v20_control', [U, U, U], None)
            self.close_calls = function(self.dll, 'trnm_test_v20_close_calls', [], U)
        libc = C.CDLL(None)
        self.malloc = function(libc, 'malloc', [C.c_size_t], P)
        self.free = function(libc, 'free', [P], None)

    def public(self, byte):
        seed = self.seed(C.create_string_buffer(bytes([byte]) * 32), 32)
        need(seed.status == 0 and seed.owner and self.kind(seed.owner) == 1, 'Actual native seed creation failed')
        identity = self.identity(seed.owner)
        need(identity.status == 0 and identity.owner and self.kind(identity.owner) == 100,
             'Actual native identity derivation failed')
        spki, key_id = self.spki(identity.owner), self.key_id(identity.owner)
        need(spki.size == 1974 and spki.data and key_id.size == 32 and key_id.data, 'Native identity view differs')
        values = C.string_at(spki.data, spki.size), C.string_at(key_id.data, key_id.size)
        need(self.drop(identity.owner) == 0 and self.drop(seed.owner) == 0, 'Native identity release failed')
        return values

    def finish(self):
        need(self.path.read_bytes() == self.raw, 'Actual image changed during execution')
        need(not any(name == 'hepta' or name.startswith(('hepta.', 'hia.')) for name in sys.modules),
             'Host compiler/runtime module loaded in native probe')
        os.close(self.fd)


class Fixture:
    def __init__(self, library, identities, *, bad_gcn=False, bad_pin=False, bad_context=False, wrong_kind=False):
        self.library = library
        self.owner = None
        self.releases = 0
        self.effects = 0
        self.reentry = []
        self.errors = []
        witness, writer = identities
        context = bytes([7]) * 64
        generation = (1).to_bytes(8, 'big')
        canonical = b'TRNM/M12/full-generation-effect-witness/binding/v3\0' + generation + context + witness[0] + writer[0]
        binding = hashlib.sha512(canonical).digest()
        if bad_pin:
            binding = bytes([binding[0] ^ 1]) + binding[1:]
        path = b'/tmp/trnm-v20-constructor-fixture.sqlite'
        if bad_gcn:
            path = b'\0' + path[1:]
        cfg = bytes([1]) * 32 + bytes([2]) * 32 + bytes([3]) * 32 + (64).to_bytes(4, 'little')
        gcn = b'GCN1' + bytes([4]) * 32 + cfg + bytes(32) + len(path).to_bytes(4, 'little') + context + path
        gwb = b'GWB15V1\0' + bytes(8) + generation + context + (1974).to_bytes(8, 'little') * 2 + witness[0] + writer[0]
        raw = bytearray(b'GC18' + len(gcn).to_bytes(4, 'little') + len(gwb).to_bytes(4, 'little') + bytes(4) + gcn + gwb)
        if bad_context:
            raw[188] ^= 1
        self.input = C.create_string_buffer(bytes(raw) + bytes([0xa5]) * 32)
        self.input_size = len(raw)
        self.original = self.input.raw
        self.binding = C.create_string_buffer(binding)
        self.witness = C.create_string_buffer(witness[1])
        self.writer = C.create_string_buffer(writer[1])
        seed = library.seed(C.create_string_buffer(bytes([74]) * 32), 32)
        need(seed.status == 0 and seed.owner, 'Actual signing seed creation failed')
        signing = seed if wrong_kind else library.signing(seed.owner, self.writer)
        need(signing.status == 0 and signing.owner and library.kind(signing.owner) == (1 if wrong_kind else 2),
             'Actual owned signing value creation failed')
        self.signing = signing.owner
        self.context = library.malloc(32)
        need(self.context, 'Physical fixture allocation failed')
        self.context_bytes = b'v20 physical owner' + bytes(14)
        need(len(self.context_bytes) == 32, 'Fixture context extent')
        C.memmove(self.context, self.context_bytes, 32)
        self.physical = PHYSICAL(self._physical)
        self.release = RELEASE(self._release)
        self.descriptor = Descriptor(self.signing, C.cast(self.physical, P), self.context,
                                     C.cast(self.release, P), None, None)

    def _physical(self, *_):
        self.effects += 1
        return 0

    def _release(self, context):
        self.releases += 1
        if context != self.context or self.releases != 1:
            self.errors.append('Physical context released with wrong identity or more than once')
            return
        if C.string_at(context, 32) != self.context_bytes:
            self.errors.append('Physical context changed before destruction')
        if self.owner:
            query = C.create_string_buffer(bytes([0xa5]) * 64)
            request = C.create_string_buffer(bytes([0xa5]) * 200)
            output = C.create_string_buffer(bytes([0xa5]) * 6253)
            original = (query.raw, request.raw, output.raw)
            calls = [self.library.read(self.owner, query, output, 6221),
                     self.library.request(self.owner, request, 168, output, 72),
                     self.library.is_quarantined(self.owner),
                     self.library.is_witness_unavailable(self.owner),
                     self.library.construction_error(self.owner), self.library.close(self.owner)]
            self.reentry.extend(calls)
            if calls != [107] * 6 or original != (query.raw, request.raw, output.raw):
                self.errors.append('Destructor reentry changed ownership or caller buffers')
        self.library.free(context)

    def construct(self):
        answer = self.library.new(self.input, self.input_size, self.binding, self.witness, self.writer, C.byref(self.descriptor))
        need(self.input.raw == self.original, 'Constructor changed input or guard')
        need(not self.errors and self.effects == 0, 'Constructor invoked a physical effect or invalid release')
        self.owner = answer.owner
        return answer

    def verify(self, releases=1, reentrant=False):
        need(self.releases == releases and self.effects == 0 and not self.errors,
             'Physical ownership was leaked, used or released twice: ' + repr(self.errors))
        need(self.reentry == ([107] * 6 if reentrant else []), 'Unexpected destructor reentry result')


def production_cases(library, identities):
    rows = []
    owner = Fixture(library, identities)
    answer = owner.construct()
    need(answer.status == 0 and answer.owner, 'Actual ordinary native constructor failed')
    need(library.is_quarantined(answer.owner) == library.is_witness_unavailable(answer.owner)
         == library.construction_error(answer.owner) == 0, 'Ordinary native owner state differs')
    need(library.close(answer.owner) == 0, 'Actual ordinary native close failed')
    owner.verify(reentrant=True)
    rows.append({'case': 'normal', 'status': 0, 'physical_releases': 1, 'destructor_reentry': owner.reentry})
    for name, options, expected in (
        ('readback_rejected', {'bad_gcn': True}, 117),
        ('binding_before_readback', {'bad_gcn': True, 'bad_pin': True}, 114),
        ('context_before_binding', {'bad_context': True, 'bad_pin': True}, 123),
        ('wrong_live_key_kind', {'wrong_kind': True, 'bad_gcn': True}, 110),
    ):
        fixture = Fixture(library, identities, **options)
        result = fixture.construct()
        need(result.status == expected and not result.owner, 'Original rejection priority changed: ' + name)
        fixture.verify()
        rows.append({'case': name, 'status': expected, 'physical_releases': 1})
    retained = Fixture(library, identities)
    retained.descriptor.release = None
    result = retained.construct()
    need(result.status == 199 and not result.owner and library.kind(retained.signing) == 2,
         'Malformed descriptor consumed the caller signing value')
    retained.verify(releases=0)
    need(library.drop(retained.signing) == 0, 'Caller-retained native signing value could not close')
    retained.release(retained.context)
    retained.verify()
    rows.append({'case': 'descriptor_retains', 'status': 199, 'physical_releases_before_caller_close': 0,
                 'physical_releases_after_caller_close': 1})
    return rows


def check_cleanup_only(library, fixture):
    query = C.create_string_buffer(bytes([0xa5]) * 64)
    request = C.create_string_buffer(bytes([0xa5]) * 200)
    output = C.create_string_buffer(bytes([0xa5]) * 6253)
    before = (query.raw, request.raw, output.raw)
    statuses = [library.read(fixture.owner, query, output, 6221),
                library.request(fixture.owner, request, 168, output, 72),
                library.is_quarantined(fixture.owner), library.is_witness_unavailable(fixture.owner)]
    need(statuses == [119] * 4 and before == (query.raw, request.raw, output.raw),
         'Cleanup-only handle was activated or changed caller buffers')
    need(library.construction_error(fixture.owner) == 117, 'Original constructor error was lost')
    fixture.verify(releases=0)
    return statuses


def retained_cases(library, identities):
    rows = []
    for name, refusals, code, cleanup_error in (
        ('repeated_busy_then_release', 2, 107, 0),
        ('unexpected_retained_status', 1, 555, 0),
        ('consuming_close_error', 1, 107, 1),
    ):
        library.control(refusals, code, cleanup_error)
        fixture = Fixture(library, identities, bad_gcn=True)
        result = fixture.construct()
        need(result.status == 119 and result.owner and library.close_calls() == 1,
             'Constructor lost reachable ownership after a retained private close')
        refused = check_cleanup_only(library, fixture)
        close_statuses = []
        for _ in range(refusals - 1):
            close_statuses.append(library.close(fixture.owner))
            need(close_statuses[-1] == 107, 'Retained close did not retain the live owner')
            check_cleanup_only(library, fixture)
        final = library.close(fixture.owner)
        need(final == (118 if cleanup_error else 0) and library.close_calls() == refusals + 1,
             'Final close did not follow the consuming 0/118 contract')
        close_statuses.append(final)
        fixture.verify(reentrant=True)
        rows.append({'case': name, 'constructor_status': 119, 'constructor_error': 117,
                     'ordinary_api_statuses': refused, 'close_statuses': close_statuses,
                     'nested_close_calls': library.close_calls(), 'physical_releases': 1,
                     'destructor_reentry': fixture.reentry, 'caller_buffers_unchanged': True})
    library.control(0, 107, 1)
    fixture = Fixture(library, identities, bad_gcn=True)
    result = fixture.construct()
    need(result.status == 117 and not result.owner and library.close_calls() == 1,
         'A consumed nested close118 was incorrectly retained or changed the original rejection')
    fixture.verify()
    rows.append({'case': 'constructor_consumed_close_error', 'status': 117,
                 'nested_close_calls': 1, 'physical_releases': 1, 'retained_owner': False})
    return rows


def main():
    request = json.loads(sys.stdin.buffer.read())
    need(os.uname().sysname == 'Linux' and os.uname().machine == 'x86_64', 'Native Linux x86-64 required')
    library = Library(request['image'], request['sha256'], request['fault_injection'])
    identities = library.public(73), library.public(74)
    rows = retained_cases(library, identities) if library.injected else production_cases(library, identities)
    library.finish()
    result = {'schema': 'trnm.generation-recoverable-owner-probe.v20', 'status': 'PASS',
              'fault_injection': library.injected, 'cases': rows,
              'actual_native_pq_and_nested_owners': True, 'sealed_native_image': True,
              'image_sha256': request['sha256'], 'all_error_domains_qualified': False,
              'request_or_readback_service_qualified': False, 'whole_chain_native': False}
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
