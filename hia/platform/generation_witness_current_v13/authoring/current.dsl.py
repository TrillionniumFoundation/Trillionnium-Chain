def f0(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    if length(s) != 16384:
        return 102
    if length(w) != 4096:
        return 102
    if cp_get(s, 48) == 0:
        return wc13_init(r, s)
    if length(r) == 12:
        if wc13_u32(r, 0) == 0x31454357:
            flag = cp_read(r, 4)
            if flag == 4:
                if cp_get(s, 0) == 6:
                    cp_put(s, 80, 1)
            return wc13_fail(s, u32(107))
    phase = cp_get(s, 0)
    if phase == 0:
        return wc13_begin(r, s)
    if phase == 1:
        return wc13_clock(r, s, phase)
    if phase == 2:
        return wc13_clock(r, s, phase)
    if phase == 3:
        return wc13_random(r, s)
    if phase == 4:
        return wc13_signed(r, s)
    if phase == 5:
        return wc13_clock(r, s, phase)
    if phase == 6:
        return wc13_transport(r, s)
    if phase == 7:
        return wc13_verified(r, s)
    if phase == 8:
        return wc13_clock(r, s, phase)
    return wc13_fail(s, u32(107))

def wc13_init(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 132:
        return 100
    if wc13_u32(r, 0) != 0x314e4357:
        return 100
    if cp_equal_read(r, 68, 100, 32) != 1:
        return 110
    fill(s, 0, 16384, 0)
    cp_copy(r, 4, s, 128, 64)
    cp_put(s, 48, 1)
    return wc13_finish(s, u32(0), 0)

def wc13_begin(r: readbuf, s: mutbuf) -> u32:
    if cp_get(s, 40) != 0:
        return wc13_finish(s, u32(109), 0)
    if length(r) != 4:
        return wc13_finish(s, u32(100), 0)
    if wc13_u32(r, 0) != 0x31524357:
        return wc13_finish(s, u32(100), 0)
    fill(s, 328, 16056, 0)
    cp_put(s, 64, 0)
    cp_put(s, 72, 0)
    cp_put(s, 80, 0)
    return wc13_pending(s, 1, 1, 0)

def wc13_clock(r: readbuf, s: mutbuf, phase: u64) -> u32:
    if length(r) != 8:
        return wc13_fail(s, u32(111))
    now = cp_read(r, 0)
    cp_put(s, 72, now)
    if phase == 1:
        if now > 18446744073459551615:
            return wc13_fail(s, u32(111))
        cp_put(s, 64, now + 250000000)
        return wc13_pending(s, 2, 1, 0)
    if now >= cp_get(s, 64):
        return wc13_fail(s, u32(119))
    if phase == 2:
        return wc13_pending(s, 3, 2, 0)
    if phase == 5:
        cp_put(s, 8192, cp_get(s, 64))
        cp_wcopy(s, 1024, 8200, 3554)
        return wc13_pending(s, 6, 4, 3562)
    if phase == 8:
        cp_wcopy(s, 328, 256, 72)
        cp_put(s, 56, 1)
        return wc13_finish(s, u32(0), 72)
    return wc13_fail(s, u32(107))

def wc13_random(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 32:
        return wc13_fail(s, u32(112))
    any_byte = 0
    i = 0
    while i < 32:
        any_byte = any_byte | byte(r, i)
        i = i + 1
    if any_byte == 0:
        return wc13_fail(s, u32(112))
    cp_copy(r, 0, s, 400, 32)
    fill(s, 1024, 3554, 0)
    store_byte(s, 1024, 80)
    store_byte(s, 1025, 87)
    store_byte(s, 1026, 82)
    store_byte(s, 1027, 49)
    store_byte(s, 1028, 1)
    cp_wcopy(s, 128, 1029, 64)
    cp_wcopy(s, 400, 1237, 32)
    wc13_request_domain(s)
    cp_wcopy(s, 1024, 8236, 245)
    return wc13_pending(s, 4, 3, 289)

def wc13_signed(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 3309:
        return wc13_fail(s, u32(113))
    cp_copy(r, 0, s, 1269, 3309)
    return wc13_pending(s, 5, 1, 0)

def wc13_transport(r: readbuf, s: mutbuf) -> u32:
    cp_put(s, 80, 1)
    if length(r) == 0:
        return wc13_fail(s, u32(114))
    if length(r) != 3481:
        return wc13_fail(s, u32(115))
    if wc13_u32(r, 0) != 0x31535750:
        return wc13_fail(s, u32(115))
    if cp_equal(r, 4, s, 128, 64) != 1:
        return wc13_fail(s, u32(115))
    if cp_equal(r, 140, s, 400, 32) != 1:
        return wc13_fail(s, u32(115))
    cp_copy(r, 0, s, 4608, 3481)
    wc13_reply_domain(s)
    cp_wcopy(s, 4608, 8234, 172)
    cp_wcopy(s, 4780, 8406, 3309)
    return wc13_pending(s, 7, 5, 3523)

def wc13_verified(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 8:
        return wc13_fail(s, u32(116))
    if cp_read(r, 0) != 0:
        return wc13_fail(s, u32(116))
    if byte(s, 4676) > 127:
        return wc13_fail(s, u32(117))
    any_byte = 0
    i = 4676
    while i < 4684:
        any_byte = any_byte | byte(s, i)
        i = i + 1
    if any_byte == 0:
        return wc13_fail(s, u32(117))
    any_byte = 0
    i = 4684
    while i < 4748:
        any_byte = any_byte | byte(s, i)
        i = i + 1
    if any_byte == 0:
        return wc13_fail(s, u32(117))
    if cp_get(s, 56) != 0:
        order = cp_compare(s, 4676, 256, 8)
        if order == 0:
            return wc13_fail(s, u32(118))
        if order == 1:
            if cp_compare(s, 4676, 256, 72) != 1:
                return wc13_fail(s, u32(118))
    cp_wcopy(s, 4676, 328, 72)
    return wc13_pending(s, 8, 1, 0)

def wc13_pending(s: mutbuf, phase: u64, action: u64, n: u64) -> u32:
    cp_put(s, 0, phase)
    cp_put(s, 8, action)
    cp_put(s, 16, n)
    cp_put(s, 24, 0)
    cp_put(s, 32, 198)
    return 198

def wc13_fail(s: mutbuf, code: u32) -> u32:
    if cp_get(s, 80) != 0:
        cp_put(s, 40, 1)
    return wc13_finish(s, code, 0)

def wc13_finish(s: mutbuf, code: u32, n: u64) -> u32:
    cp_put(s, 0, 0)
    cp_put(s, 8, 0)
    cp_put(s, 16, 0)
    cp_put(s, 24, n)
    cp_put(s, 32, u64(code))
    return code

def wc13_u32(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 4:
        value = value | (byte(r, at + i) << (8 * i))
        i = i + 1
    return value
