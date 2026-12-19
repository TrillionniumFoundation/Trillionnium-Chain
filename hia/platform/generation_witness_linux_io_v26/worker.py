"""Independent ordinary sockets exercising the actually emitted native provider."""
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import queue
import socket
import sys
import threading
import time

NREQ, NREP, GUARD = 3554, 3481, 16
U64 = ctypes.c_uint64
PTR = ctypes.c_void_p
FAIL = (1 << 64) - 1
SCENARIOS = ('bulk-blocking', 'bulk-nonblocking', 'fragmented-blocking',
             'fragmented-nonblocking', 'partial-eof', 'expired-before-write')


class NewResult(ctypes.Structure):
    _fields_ = [('status', U64), ('context', PTR)]


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def guarded(length, fill=0xA5):
    buf = (ctypes.c_ubyte * (length + 2 * GUARD))()
    ctypes.memset(ctypes.addressof(buf), 0x6B, ctypes.sizeof(buf))
    ctypes.memset(ctypes.addressof(buf) + GUARD, fill, length)
    return buf, PTR(ctypes.addressof(buf) + GUARD)


def body(buf, length):
    return bytes(buf)[GUARD:GUARD + length]


def guards(buf, length):
    raw = bytes(buf)
    need(raw[:GUARD] == raw[-GUARD:] == b'\x6b' * GUARD
         and len(raw) == length + 2 * GUARD, 'A native span crossed its caller guard')


def live_fds():
    found = set()
    for name in os.listdir('/proc/self/fd'):
        try:
            value = int(name)
            os.fstat(value)
            found.add(value)
        except (OSError, ValueError):
            pass
    return found


def sealed_image(path, expected):
    raw = Path(path).read_bytes()
    need(sha(raw) == expected, 'Native worker image identity mismatch')
    fd = os.memfd_create('trnm-linux-io-v26-execution',
                        os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    try:
        offset = 0
        while offset < len(raw):
            count = os.write(fd, raw[offset:])
            need(count > 0, 'Could not populate sealed native image')
            offset += count
        fcntl.fcntl(fd, fcntl.F_ADD_SEALS, 15)
        need(fcntl.fcntl(fd, fcntl.F_GET_SEALS) == 15, 'Native image seals missing')
        lib = ctypes.CDLL('/proc/self/fd/' + str(fd),
                          mode=os.RTLD_NOW | os.RTLD_LOCAL)
        return lib, fd, len(raw)
    except BaseException:
        os.close(fd)
        raise


def configure(lib):
    prefix = 'trnm_witness_linux_io_v26_'
    new = getattr(lib, prefix + 'new')
    new.argtypes, new.restype = [ctypes.c_int64], NewResult
    local = getattr(lib, prefix + 'local')
    local.argtypes, local.restype = [PTR, U64, PTR, U64, PTR, U64], U64
    transport = getattr(lib, prefix + 'transport')
    transport.argtypes = [PTR, PTR, U64, U64, PTR, U64, PTR]
    transport.restype = None
    close = getattr(lib, prefix + 'close')
    close.argtypes, close.restype = [PTR], U64
    release = getattr(lib, prefix + 'release')
    release.argtypes, release.restype = [PTR], None
    return new, local, transport, close, release


def execute(payload):
    need(not sys.flags.optimize and sys.flags.isolated,
         'Worker requires ordinary isolated Python')
    need(os.uname().sysname == 'Linux' and os.uname().machine == 'x86_64',
         'Actual Linux x86-64 host required')
    scenario = payload['scenario']
    need(scenario in SCENARIOS, 'Unknown ordinary socket scenario')
    lib, image_fd, image_bytes = sealed_image(payload['image'], payload['sha256'])
    new, local, transport, close, release = configure(lib)
    count_before = live_fds()
    invalid = new(-1)
    need(invalid.status == 22 and not invalid.context,
         'Negative fd constructor did not preserve failure ownership')
    need(live_fds() == count_before, 'Rejected constructor retained a descriptor')
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as wrong:
        count_before = live_fds()
        invalid = new(wrong.fileno())
        need(invalid.status == 95 and not invalid.context,
             'Non-stream socket accepted by the stream provider')
        need(live_fds() == count_before,
             'Non-stream constructor failed to close its duplicate')
        need(wrong.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) == socket.SOCK_DGRAM,
             'Rejected constructor consumed the caller socket')

    client, server = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    server.settimeout(4.0)
    if scenario.endswith('nonblocking'):
        client.setblocking(False)
    alias = os.dup(client.fileno())
    caller_flags = fcntl.fcntl(alias, fcntl.F_GETFL)
    count_before = live_fds()
    epoch_before = time.monotonic_ns()
    owned = new(client.fileno())
    epoch_after = time.monotonic_ns()
    need(owned.status == 0 and owned.context, 'Live stream constructor failed')
    owned_fds = live_fds() - count_before
    need(len(owned_fds) == 1, 'Constructor did not own exactly one fd duplicate')
    owned_fd = next(iter(owned_fds))
    need(fcntl.fcntl(owned_fd, fcntl.F_GETFD) & fcntl.FD_CLOEXEC,
         'Owned descriptor is not close-on-exec')
    client.close()
    context = PTR(owned.context)
    report = {'schema': 'trnm.witness-linux-io-execution.v26',
              'scenario': scenario, 'status': 'FAIL',
              'image_sha256': payload['sha256'], 'image_bytes': image_bytes,
              'actual_native_execution': True, 'sealed_memfd': True,
              'host_physical_callback': False, 'runtime_c_carrier': False,
              'owned_authentication_qualified': False, 'whole_chain_native': False}
    peer = queue.Queue()
    thread = None
    try:
        clocks = []
        for _ in range(2):
            out, ptr = guarded(8)
            before = time.monotonic_ns()
            length = local(context, 1, None, 0, ptr, 8)
            after = time.monotonic_ns()
            guards(out, 8)
            value = int.from_bytes(body(out, 8), 'little')
            need(length == 8 and max(0, before - epoch_after) <= value
                 <= after - epoch_before, 'Local clock is not the actual monotonic epoch')
            clocks.append(value)
        need(clocks[1] >= clocks[0], 'Native local clock went backward')
        entropy_hashes = []
        for _ in range(2):
            out, ptr = guarded(32)
            length = local(context, 2, None, 0, ptr, 32)
            guards(out, 32)
            need(length == 32, 'Native kernel entropy did not return 32 bytes')
            entropy_hashes.append(sha(body(out, 32)))
        need(entropy_hashes[0] != entropy_hashes[1], 'Repeated entropy identity')
        for action, capacity in ((1, 7), (2, 31), (99, 32)):
            out, ptr = guarded(32)
            original = bytes(out)
            need(local(context, action, None, 0, ptr, capacity) == FAIL
                 and bytes(out) == original, 'Local input failure changed output')

        request = hashlib.shake_256(b'trnm-v26-public-request-v1').digest(NREQ)
        reply = hashlib.shake_256(b'trnm-v26-public-reply-v1').digest(NREP)
        request_buf, request_ptr = guarded(NREQ)
        ctypes.memmove(request_ptr, request, NREQ)
        reply_buf, reply_ptr = guarded(NREP)
        result_buf, result_ptr = guarded(48)
        fragmented = scenario.startswith('fragmented')

        def ordinary_peer():
            try:
                if scenario == 'expired-before-write':
                    peer.put({'request': b'', 'reply_sent': 0})
                    return
                received = bytearray()
                while len(received) < NREQ:
                    chunk = server.recv(min(73 if fragmented else NREQ,
                                            NREQ - len(received)))
                    need(chunk, 'Server received early request EOF')
                    received.extend(chunk)
                if scenario == 'partial-eof':
                    server.sendall(reply[:143])
                    server.shutdown(socket.SHUT_WR)
                    sent = 143
                elif fragmented:
                    sent = 0
                    while sent < NREP:
                        stop = min(sent + 113, NREP)
                        server.sendall(reply[sent:stop])
                        sent = stop
                        time.sleep(0.0002)
                else:
                    server.sendall(reply)
                    sent = NREP
                peer.put({'request': bytes(received), 'reply_sent': sent})
            except BaseException as error:
                peer.put({'error': repr(error)})

        thread = threading.Thread(target=ordinary_peer, daemon=True)
        thread.start()
        clock_buf, clock_ptr = guarded(8)
        need(local(context, 1, None, 0, clock_ptr, 8) == 8,
             'Could not obtain the immutable-epoch transport deadline')
        until = (0 if scenario == 'expired-before-write' else
                 int.from_bytes(body(clock_buf, 8), 'little') + 2_000_000_000)
        before = time.monotonic_ns()
        transport(context, request_ptr, NREQ, until,
                  reply_ptr, NREP, result_ptr)
        after = time.monotonic_ns()
        for buf, length in ((request_buf, NREQ), (reply_buf, NREP), (result_buf, 48)):
            guards(buf, length)
        need(body(request_buf, NREQ) == request, 'Transport changed its borrowed request')
        raw = body(result_buf, 48)
        values = [int.from_bytes(raw[i:i+8], 'little') for i in range(0, 48, 8)]
        descriptor = dict(zip(('kind', 'phase', 'errno_value', 'sent_bytes',
                               'received_bytes', 'observed_ns'), values))
        need(max(0, before - epoch_after) <= descriptor['observed_ns']
             <= after - epoch_before, 'Descriptor is not stamped by the actual clock')
        thread.join(timeout=4.5)
        need(not thread.is_alive(), 'Ordinary peer did not finish')
        peer_result = peer.get_nowait()
        need('error' not in peer_result, 'Ordinary peer failure: ' + str(peer_result.get('error')))
        if scenario == 'expired-before-write':
            need(values[:5] == [1, 1, 0, 0, 0],
                 'Expired request did not retain a zero-progress write deadline')
            need(body(reply_buf, NREP) == b'\xa5' * NREP,
                 'Expired-before-write changed the reply')
            server.setblocking(False)
            try:
                observed = server.recv(1)
            except BlockingIOError:
                observed = None
            need(observed is None, 'Expired-before-write performed physical output')
            server.settimeout(4.0)
        else:
            need(peer_result['request'] == request, 'Server observed different request bytes')
            if scenario == 'partial-eof':
                need(values[:5] == [2, 2, 0, NREQ, 143],
                     'Ordinary partial EOF lost physical progress')
                need(body(reply_buf, NREP) == reply[:143] + b'\xa5' * (NREP-143),
                     'Partial EOF modified bytes outside its actual reply prefix')
            else:
                need(values[:5] == [0, 3, 0, NREQ, NREP],
                     'Complete ordinary exchange returned a different descriptor')
                need(body(reply_buf, NREP) == reply,
                     'Complete ordinary exchange returned different physical bytes')
        need(fcntl.fcntl(alias, fcntl.F_GETFL) == caller_flags,
             'Provider changed shared socket status flags')
        os.close(alias)
        alias = None
        close_status = int(close(context))
        context = None
        need(close_status == 0, 'Exclusive native close did not succeed')
        need(owned_fd not in live_fds(), 'Native close retained its owned fd')
        need(server.recv(1) == b'', 'Peer did not observe EOF after native ownership release')
        forbidden = sorted(name for name in sys.modules
                           if name == 'hepta' or name.startswith('hepta.')
                           or name == 'hia' or name.startswith('hia.'))
        need(not forbidden, 'An interpreter/compiler module reached the native worker')
        report.update(status='PASS', descriptor=descriptor,
            elapsed_ns=after-before, deadline_ns=until, clock_samples=clocks,
            entropy_sha256=entropy_hashes, request_sha256=sha(request),
            actual_reply_sha256=sha(body(reply_buf, descriptor['received_bytes'])),
            caller_status_flags=caller_flags, caller_flags_unchanged=True,
            constructor_retains_caller_fd=True, owned_fd_cloexec=True,
            caller_closed_before_transport=True, owned_fd_consumed=True,
            peer_eof_after_close=True, close_status=close_status,
            guards_unchanged=True, compiler_modules_in_worker=forbidden)
        return report
    finally:
        if context:
            close(context)
        if alias is not None:
            os.close(alias)
        client.close()
        server.close()
        os.close(image_fd)


if __name__ == '__main__':
    print(json.dumps(execute(json.load(sys.stdin)), sort_keys=True))
