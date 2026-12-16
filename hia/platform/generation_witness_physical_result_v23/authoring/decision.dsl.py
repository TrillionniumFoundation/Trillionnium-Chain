def f0(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    n = length(r)
    if n < 96:
        return 100
    if n > 3577:
        return 100
    if wr23_read(r, 0) != 13887051746398295:
        return 100
    operation = wr23_read(r, 8)
    prior = wr23_read(r, 16)
    entered = wr23_read(r, 24)
    if operation < 1:
        return 100
    if operation > 2:
        return 100
    if prior > 1:
        return 100
    if entered > 1:
        return 100
    payload = wr23_read(r, 88)
    if payload > 3481:
        return 100
    if n != 96 + payload:
        return 100
    if length(s) < 80:
        return 102
    # The original request refuses an unavailable owner before any effect.
    # Local checkpoint precedence remains in the request owner, before this unit.
    if prior == 1:
        return wr23_publish(r, s, 109, 0, 0)
    if entered == 0:
        return wr23_before(r, s)
    return wr23_after(r, s)

def wr23_before(r: readbuf, s: mutbuf) -> u32:
    kind = wr23_read(r, 48)
    phase = wr23_read(r, 56)
    errno = wr23_read(r, 64)
    sent = wr23_read(r, 72)
    received = wr23_read(r, 80)
    until = wr23_read(r, 32)
    now = wr23_read(r, 40)
    payload = wr23_read(r, 88)
    if kind != 255:
        return wr23_publish(r, s, 107, 0, 0)
    if phase != 0:
        return wr23_publish(r, s, 107, 0, 0)
    if errno != 0:
        return wr23_publish(r, s, 107, 0, 0)
    if sent != 0:
        return wr23_publish(r, s, 107, 0, 0)
    if received != 0:
        return wr23_publish(r, s, 107, 0, 0)
    if payload != 0:
        return wr23_publish(r, s, 107, 0, 0)
    if now >= until:
        return wr23_publish(r, s, 119, 0, 0)
    return wr23_publish(r, s, 198, 4, 0)

def wr23_after(r: readbuf, s: mutbuf) -> u32:
    kind = wr23_read(r, 48)
    phase = wr23_read(r, 56)
    errno = wr23_read(r, 64)
    sent = wr23_read(r, 72)
    received = wr23_read(r, 80)
    until = wr23_read(r, 32)
    now = wr23_read(r, 40)
    payload = wr23_read(r, 88)
    if sent > 3554:
        return wr23_publish(r, s, 107, 0, 0)
    if received > 3481:
        return wr23_publish(r, s, 107, 0, 0)
    if payload != received:
        return wr23_publish(r, s, 107, 0, 0)
    # A complete receipt proceeds to authentication even after its deadline.
    # Only that later owner may apply Current versus matching-CAS semantics.
    if kind == 0:
        if phase != 3:
            return wr23_publish(r, s, 107, 0, 0)
        if errno != 0:
            return wr23_publish(r, s, 107, 0, 0)
        if sent != 3554:
            return wr23_publish(r, s, 107, 0, 0)
        if received != 3481:
            return wr23_publish(r, s, 107, 0, 0)
        return wr23_publish(r, s, 198, 5, 3481)
    return wr23_terminal(r, s)

def wr23_terminal(r: readbuf, s: mutbuf) -> u32:
    kind = wr23_read(r, 48)
    phase = wr23_read(r, 56)
    errno = wr23_read(r, 64)
    sent = wr23_read(r, 72)
    received = wr23_read(r, 80)
    until = wr23_read(r, 32)
    now = wr23_read(r, 40)
    # Terminal read results are possible only before the buffer is complete.
    # Original read_until skips the final deadline check for a complete receipt.
    if phase == 1:
        if received != 0:
            return wr23_publish(r, s, 107, 0, 0)
    elif phase == 2:
        if sent != 3554:
            return wr23_publish(r, s, 107, 0, 0)
        if received >= 3481:
            return wr23_publish(r, s, 107, 0, 0)
    else:
        return wr23_publish(r, s, 107, 0, 0)
    if kind == 1:
        if errno != 0:
            return wr23_publish(r, s, 107, 0, 0)
        if now < until:
            return wr23_publish(r, s, 107, 0, 0)
        # A deadline may follow the last successful write. This differs from
        # EOF, write-zero and terminal errno, whose branches return immediately.
        return wr23_publish(r, s, 119, 0, 0)
    if kind == 2:
        if phase != 2:
            return wr23_publish(r, s, 107, 0, 0)
        if errno != 0:
            return wr23_publish(r, s, 107, 0, 0)
        return wr23_publish(r, s, 2301, 0, 0)
    if kind == 3:
        if phase != 1:
            return wr23_publish(r, s, 107, 0, 0)
        if errno != 0:
            return wr23_publish(r, s, 107, 0, 0)
        if sent >= 3554:
            return wr23_publish(r, s, 107, 0, 0)
        return wr23_publish(r, s, 2302, 0, 0)
    if kind == 4:
        if errno == 0:
            return wr23_publish(r, s, 107, 0, 0)
        if errno > 2147483647:
            return wr23_publish(r, s, 107, 0, 0)
        # Linux EINTR and EAGAIN/EWOULDBLOCK are wakeup/retry conditions in the
        # original connected transport, never terminal reported OS failures.
        if errno == 4:
            return wr23_publish(r, s, 107, 0, 0)
        if errno == 11:
            return wr23_publish(r, s, 107, 0, 0)
        if phase == 1:
            if sent >= 3554:
                return wr23_publish(r, s, 107, 0, 0)
        return wr23_publish(r, s, 2303, 0, 0)
    return wr23_publish(r, s, 107, 0, 0)

def wr23_publish(r: readbuf, s: mutbuf, code: u64, action: u64, payload: u64) -> u32:
    if length(s) < 80 + payload:
        return 102
    prior = wr23_read(r, 16)
    entered = wr23_read(r, 24)
    unavailable = prior
    fence = 0
    if prior == 0:
        if entered == 1:
            if action == 0:
                unavailable = 1
                if wr23_read(r, 8) == 2:
                    fence = 1
    fill(s, 0, 80, 0)
    wr23_write(s, 0, code)
    wr23_write(s, 8, unavailable)
    wr23_write(s, 16, fence)
    wr23_write(s, 24, action)
    wr23_write(s, 32, 255)
    if prior == 0:
        if entered == 1:
            wr23_write(s, 32, wr23_read(r, 48))
            wr23_write(s, 40, wr23_read(r, 64))
            wr23_write(s, 48, wr23_read(r, 56))
            wr23_write(s, 56, wr23_read(r, 72))
            wr23_write(s, 64, wr23_read(r, 80))
    wr23_write(s, 72, payload)
    i = 0
    while i < payload:
        store_byte(s, 80 + i, byte(r, 96 + i))
        i = i + 1
    return u32(code)

def wr23_read(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(r, at + i) << (i * 8))
        i = i + 1
    return value

def wr23_write(s: mutbuf, at: u64, value: u64) -> u64:
    i = 0
    while i < 8:
        store_byte(s, at + i, (value >> (i * 8)) & 255)
        i = i + 1
    return 0
