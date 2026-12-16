def f0(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    if length(s) != 8192:
        return 102
    if length(w) < 133120:
        return 102
    if gm22_get(s, 48) == 0:
        return gm22_open(r, s)
    if length(r) == 12:
        if gm22_read32(r, 0) == 843468103:
            return gm22_fence(s, u32(107))
    phase = gm22_get(s, 0)
    if phase == 0:
        return gm22_begin(r, s)
    if phase == 1:
        return gm22_before(r, s)
    if phase == 2:
        return gm22_current(r, s)
    if phase == 3:
        return gm22_action(r, s, w)
    if phase == 4:
        return gm22_after(r, s)
    if phase == 5:
        return gm22_advanced(r, s)
    if phase == 6:
        return gm22_final(r, s)
    return gm22_fence(s, u32(107))

def gm22_open(r: readbuf, s: mutbuf) -> u32:
    n = length(r)
    if n < 237:
        return gm22_finish(s, u32(100), 0)
    if n > 748:
        return gm22_finish(s, u32(100), 0)
    if gm22_read32(r, 0) != 827212615:
        return gm22_finish(s, u32(100), 0)
    path = gm22_read32(r, 168)
    if path == 0:
        return gm22_finish(s, u32(100), 0)
    if path > 512:
        return gm22_finish(s, u32(100), 0)
    if n != 236 + path:
        return gm22_finish(s, u32(100), 0)
    gm22_copy(r, 0, s, 512, n)
    gm22_put(s, 296, n)
    gm22_put(s, 48, 1)
    gm22_put(s, 56, 1)
    return gm22_checkpoint(s, 1)

def gm22_begin(r: readbuf, s: mutbuf) -> u32:
    if gm22_get(s, 40) != 0:
        return gm22_finish(s, u32(109), 0)
    if gm22_get(s, 48) != 2:
        return gm22_fence(s, u32(107))
    n = length(r)
    if n < 757:
        return gm22_finish(s, u32(100), 0)
    if n > 1268:
        return gm22_finish(s, u32(100), 0)
    fill(s, 64, 216, 0)
    fill(s, 384, 72, 0)
    gm22_copy(r, 0, s, 1280, n)
    gm22_put(s, 288, n)
    gm22_put(s, 304, 0)
    gm22_put(s, 312, 0)
    gm22_put(s, 56, 2)
    return gm22_checkpoint(s, 1)

def gm22_before(r: readbuf, s: mutbuf) -> u32:
    code: u32 = gm22_status(r)
    if code != u32(0):
        return gm22_fence(s, code)
    if not gm22_point_valid(r):
        return gm22_fence(s, u32(107))
    gm22_copy(r, 8, s, 64, 72)
    gm22_wrq(s, 1)
    return gm22_issue(s, 2, 2, 168)

def gm22_current(r: readbuf, s: mutbuf) -> u32:
    code: u32 = gm22_status(r)
    gm22_put(s, 312, u64(code))
    if code != u32(0):
        return gm22_fence(s, u32(110))
    if not gm22_equal(r, 8, s, 64, 72):
        return gm22_fence(s, u32(111))
    if gm22_get(s, 56) == 1:
        gm22_put(s, 48, 2)
        return gm22_finish(s, u32(0), 0)
    if gm22_get(s, 56) != 2:
        return gm22_fence(s, u32(107))
    frame: u32 = gm22_prepare_packet(s)
    if frame != u32(0):
        gm22_put(s, 304, u64(frame))
        return gm22_checkpoint(s, 4)
    return gm22_issue(s, 3, 3, gm22_get(s, 288) + 72)

def gm22_prepare_packet(s: mutbuf) -> u32:
    if gm22_get32(s, 1280) != 842092615:
        return 100
    if gm22_get32(s, 1284) != 1:
        return 100
    if gm22_get32(s, 1420) != 0:
        return 100
    path = gm22_get32(s, 2032)
    if path != gm22_get32(s, 680):
        return 123
    if gm22_get(s, 288) != 756 + path:
        return 100
    if not gm22_same(s, 1288, 516, 132):
        return 123
    if not gm22_same(s, 2036, 748, path):
        return 123
    n = gm22_get(s, 288)
    gm22_move(s, 1280, 2560, n)
    store_byte(s, 2562, 50)
    store_byte(s, 2563, 49)
    gm22_move(s, 64, 2560 + n, 72)
    return 0

def gm22_action(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    code: u32 = gm22_status(r)
    if code == u32(0):
        gm22_copy(r, 8, s, 384, 72)
        code = gm22_committed(r, s, w)
    gm22_put(s, 304, u64(code))
    return gm22_checkpoint(s, 4)

def gm22_committed(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    count = gm22_read(r, 40)
    if count == 18446744073709551615:
        return 122
    sequence = count + 1
    generation_recovery_checkpoint_prefix(w)
    gm22_wcopy(s, 684, w, 48, 64)
    i = 0
    while i < 8:
        store_byte(w, 119 - i, sequence >> (i * 8))
        i = i + 1
    gm22_copy(r, 48, w, 120, 32)
    code: u32 = sha512_arena(w, usize(152))
    if code != u32(64):
        return 103
    gm22_wcopy(w, 112, s, 208, 8)
    gm22_wcopy(w, 131168, s, 216, 64)
    return 0

def gm22_after(r: readbuf, s: mutbuf) -> u32:
    code: u32 = gm22_status(r)
    if code != u32(0):
        return gm22_fence(s, code)
    if not gm22_point_valid(r):
        return gm22_fence(s, u32(107))
    gm22_copy(r, 8, s, 136, 72)
    action = gm22_get(s, 304)
    if action != 0:
        if not gm22_same(s, 64, 136, 72):
            gm22_put(s, 40, 1)
        return gm22_finish(s, u32(action), 0)
    if not gm22_same(s, 208, 136, 72):
        return gm22_fence(s, u32(122))
    if gm22_same(s, 64, 136, 72):
        return gm22_finish(s, u32(0), 72)
    previous = gm22_big(s, 64)
    if previous == 18446744073709551615:
        return gm22_fence(s, u32(122))
    if gm22_big(s, 136) != previous + 1:
        return gm22_fence(s, u32(122))
    gm22_wrq(s, 2)
    return gm22_issue(s, 5, 2, 168)

def gm22_advanced(r: readbuf, s: mutbuf) -> u32:
    code: u32 = gm22_status(r)
    gm22_put(s, 312, u64(code))
    if code != u32(0):
        return gm22_fence(s, u32(110))
    if not gm22_equal(r, 8, s, 136, 72):
        return gm22_fence(s, u32(122))
    return gm22_checkpoint(s, 6)

def gm22_final(r: readbuf, s: mutbuf) -> u32:
    code: u32 = gm22_status(r)
    if code != u32(0):
        return gm22_fence(s, code)
    if not gm22_equal(r, 8, s, 136, 72):
        return gm22_fence(s, u32(122))
    return gm22_finish(s, u32(0), 72)

def gm22_checkpoint(s: mutbuf, phase: u64) -> u32:
    n = gm22_get(s, 296)
    gm22_move(s, 512, 2560, n)
    return gm22_issue(s, phase, 1, n)

def gm22_wrq(s: mutbuf, operation: u64) -> u64:
    fill(s, 2560, 168, 0)
    store_byte(s, 2560, 87)
    store_byte(s, 2561, 82)
    store_byte(s, 2562, 81)
    store_byte(s, 2563, 49)
    store_byte(s, 2564, operation)
    if operation == 2:
        gm22_move(s, 64, 2584, 72)
        gm22_move(s, 136, 2656, 72)
    return 0

def gm22_status(r: readbuf) -> u32:
    if length(r) != 80:
        return 107
    value = gm22_read(r, 0)
    if value > 4294967295:
        return 107
    return u32(value)

def gm22_point_valid(r: readbuf) -> bool:
    sequence = 0
    root = 0
    i = 0
    while i < 8:
        sequence = (sequence << 8) | byte(r, 8 + i)
        i = i + 1
    i = 16
    while i < 80:
        root = root | byte(r, i)
        i = i + 1
    if sequence == 0:
        return False
    return root != 0

def gm22_issue(s: mutbuf, phase: u64, action: u64, count: u64) -> u32:
    gm22_put(s, 0, phase)
    gm22_put(s, 8, action)
    gm22_put(s, 16, count)
    gm22_put(s, 24, 0)
    gm22_put(s, 32, 198)
    return 198

def gm22_finish(s: mutbuf, code: u32, count: u64) -> u32:
    gm22_put(s, 0, 0)
    gm22_put(s, 8, 0)
    gm22_put(s, 16, 0)
    gm22_put(s, 24, count)
    gm22_put(s, 32, u64(code))
    return code

def gm22_fence(s: mutbuf, code: u32) -> u32:
    gm22_put(s, 40, 1)
    return gm22_finish(s, code, 0)

def gm22_read(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(r, at + i) << (i * 8))
        i = i + 1
    return value

def gm22_read32(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 4:
        value = value | (byte(r, at + i) << (i * 8))
        i = i + 1
    return value

def gm22_get(s: mutbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(s, at + i) << (i * 8))
        i = i + 1
    return value

def gm22_get32(s: mutbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 4:
        value = value | (byte(s, at + i) << (i * 8))
        i = i + 1
    return value

def gm22_big(s: mutbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = (value << 8) | byte(s, at + i)
        i = i + 1
    return value

def gm22_put(s: mutbuf, at: u64, value: u64) -> u64:
    i = 0
    while i < 8:
        store_byte(s, at + i, value >> (i * 8))
        i = i + 1
    return 0

def gm22_copy(r: readbuf, at: u64, s: mutbuf, to: u64, n: u64) -> u64:
    i = 0
    while i < n:
        store_byte(s, to + i, byte(r, at + i))
        i = i + 1
    return 0

def gm22_wcopy(r: mutbuf, at: u64, s: mutbuf, to: u64, n: u64) -> u64:
    i = 0
    while i < n:
        store_byte(s, to + i, byte(r, at + i))
        i = i + 1
    return 0

def gm22_move(s: mutbuf, at: u64, to: u64, n: u64) -> u64:
    i = 0
    while i < n:
        store_byte(s, to + i, byte(s, at + i))
        i = i + 1
    return 0

def gm22_equal(r: readbuf, at: u64, s: mutbuf, to: u64, n: u64) -> bool:
    i = 0
    while i < n:
        if byte(r, at + i) != byte(s, to + i):
            return False
        i = i + 1
    return True

def gm22_same(s: mutbuf, at: u64, to: u64, n: u64) -> bool:
    i = 0
    while i < n:
        if byte(s, at + i) != byte(s, to + i):
            return False
        i = i + 1
    return True
