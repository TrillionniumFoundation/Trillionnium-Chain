"""Private complete transition vectors; actual I/O has a separate Rust oracle."""
import struct


def frame(mode=0, phase=0, limit=234, progress=0, raw=0):
    return b'NIS1'+bytes([mode, phase, 0, 0])+struct.pack('<QQQ', limit, progress, raw & ((1 << 64)-1))


def plan(phase, status, progress, number=0, offset=0, count=0):
    return struct.pack('<6Q', phase, status, progress, number, offset, count)


def vectors():
    rows = []
    def add(name, request, expected=None, status=0, size=65):
        rows.append({'name': name, 'request': request, 'expected': expected, 'status': status, 'size': size})
    add('write_start', frame(), plan(1, 0, 0, 1, 0, 234))
    add('read_start', frame(1), plan(1, 0, 0, 0, 0, 234))
    add('sync_start', frame(2, limit=0), plan(2, 0, 0, 74))
    add('empty_write_still_syncs', frame(limit=0), plan(2, 0, 0, 74))
    add('empty_read_no_syscall', frame(1, limit=0), plan(3, 0, 0))
    add('short_write', frame(0, 1, 234, 17, 41), plan(1, 0, 58, 1, 58, 176))
    add('write_complete_then_sync', frame(0, 1, 234, 17, 217), plan(2, 0, 234, 74))
    add('writezero', frame(0, 1, 234, 17, 0), plan(3, 1 << 32, 17))
    add('read_short', frame(1, 1, 234, 17, 41), plan(1, 0, 58, 0, 58, 176))
    add('read_eof', frame(1, 1, 234, 17, 0), plan(3, 0, 17))
    add('read_exact_limit', frame(1, 1, 234, 17, 217), plan(3, 0, 234))
    add('write_sync_complete', frame(0, 2, 234, 234, 0), plan(3, 0, 234))
    add('sync_complete', frame(2, 2, 0, 0, 0), plan(3, 0, 0))
    for error in (1, 2, 4, 5, 9, 11, 13, 22, 28, 32, 122, 4095):
        for mode in (0, 1):
            expected = plan(1, 0, 17, 1-mode, 17, 217) if error == 4 else plan(3, error, 17)
            add(f'data_errno_{mode}_{error}', frame(mode, 1, 234, 17, -error), expected)
        expected = plan(2, 0, 234, 74) if error == 4 else plan(3, error, 234)
        add(f'sync_errno_{error}', frame(0, 2, 234, 234, -error), expected)
    high = (1 << 64)-1
    add('full_u64_start_math_only', frame(0, 0, high), plan(1, 0, 0, 1, 0, high))
    add('full_u64_remaining_math_only', frame(0, 1, high, high-10, 9), plan(1, 0, high-1, 1, high-1, 1))
    add('full_u64_complete_math_only', frame(0, 1, high, high-1, 1), plan(2, 0, high, 74))
    add('full_u64_eof_math_only', frame(1, 1, high, high-1, 0), plan(3, 0, high-1))
    add('full_u64_eintr_math_only', frame(1, 1, high, high-1, -4), plan(1, 0, high-1, 0, high-1, 1))
    malformed = [b'', frame()[:-1], frame()+b'\0', b'X'+frame()[1:],
                 frame(3), frame(0, 3), frame(2, limit=1), frame(progress=1), frame(raw=1),
                 frame(0, 1, 1, 2, 0), frame(0, 1, 1, 1, 0), frame(2, 1, 0),
                 frame(1, 2, 234, 234), frame(0, 2, 234, 233), frame(0, 2, 234, 234, 1),
                 frame(0, 1, 234, 17, 218), frame(0, 1, 234, 17, -4096),
                 frame(2, 2, 0, 0, -4096), frame(1, 1, 234, 17, 1 << 63)]
    for position in (6, 7):
        changed = bytearray(frame()); changed[position] = 1; malformed.append(bytes(changed))
    for index, request in enumerate(malformed):
        add(f'invalid_{index}', request, status=0xffffffff)
        add(f'invalid_before_capacity_{index}', request, status=0xffffffff, size=0)
    for size in (0, 1, 47):
        add(f'short_{size}', frame(), status=0xfffffffe, size=size)
    add('exact_capacity', frame(), plan(1, 0, 0, 1, 0, 234), size=48)
    for repeat in range(33):
        add(f'continued_eintr_{repeat}', frame(0, 1, 234, 17, -4), plan(1, 0, 17, 1, 17, 217))
    return rows
