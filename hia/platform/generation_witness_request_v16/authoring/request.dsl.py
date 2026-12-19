def f0(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    if length(s) != 16384:
        return 102
    if length(w) != 4096:
        return 102
    if cp_get(s, 48) == 0:
        return wr16_init(r, s)
    if length(r) == 12:
        if wr16_u32(r, 0) == 0x31454357:
            flag = cp_read(r, 4)
            if flag == 4:
                if cp_get(s, 0) == 6:
                    cp_put(s, 80, 1)
            return wr16_fail(s, u32(107))
    phase = cp_get(s, 0)
    if phase == 0:
        return wr16_begin(r, s)
    if phase == 1:
        return wr16_clock(r, s, phase)
    if phase == 2:
        return wr16_clock(r, s, phase)
    if phase == 3:
        return wr16_random(r, s)
    if phase == 4:
        return wr16_signed(r, s)
    if phase == 5:
        return wr16_clock(r, s, phase)
    if phase == 6:
        return wr16_transport(r, s)
    if phase == 7:
        return wr16_verified(r, s)
    if phase == 8:
        return wr16_clock(r, s, phase)
    return wr16_fail(s, u32(107))

def wr16_init(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 132:
        return 100
    if wr16_u32(r, 0) != 0x314e4357:
        return 100
    if cp_equal_read(r, 68, 100, 32) != 1:
        return 110
    fill(s, 0, 16384, 0)
    cp_copy(r, 4, s, 128, 64)
    cp_put(s, 48, 1)
    return wr16_finish(s, u32(0), 0)

def wr16_begin(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 168:
        return wr16_finish(s, u32(100), 0)
    if wr16_u32(r, 0) != 0x31515257:
        return wr16_finish(s, u32(100), 0)
    operation = wr16_u32(r, 4)
    if operation != 1:
        if operation != 2:
            return wr16_finish(s, u32(100), 0)
    inherited = cp_read(r, 8)
    if inherited > 1:
        return wr16_finish(s, u32(100), 0)
    if inherited == 0:
        if cp_read(r, 16) != 0:
            return wr16_finish(s, u32(100), 0)
    if operation == 1:
        any_byte = 0
        i = 24
        while i < 168:
            any_byte = any_byte | byte(r, i)
            i = i + 1
        if any_byte != 0:
            return wr16_finish(s, u32(100), 0)
    if operation == 2:
        if wr16_valid_point(r, 24) != 1:
            return wr16_finish(s, u32(117), 0)
        if wr16_valid_point(r, 96) != 1:
            return wr16_finish(s, u32(117), 0)
        previous_sequence = wr16_be64(r, 24)
        next_sequence = wr16_be64(r, 96)
        if previous_sequence + 1 != next_sequence:
            return wr16_finish(s, u32(120), 0)
        if cp_get(s, 56) != 0:
            known_sequence = wr16_known_sequence(s)
            if next_sequence <= known_sequence:
                if cp_equal(r, 96, s, 256, 72) != 1:
                    return wr16_finish(s, u32(118), 0)
            if previous_sequence == known_sequence:
                if cp_equal(r, 24, s, 256, 72) != 1:
                    return wr16_finish(s, u32(118), 0)
    if cp_get(s, 40) != 0:
        return wr16_finish(s, u32(109), 0)
    fill(s, 328, 16056, 0)
    cp_put(s, 432, operation)
    cp_put(s, 440, inherited)
    cp_put(s, 448, cp_read(r, 16))
    cp_copy(r, 24, s, 456, 144)
    cp_put(s, 64, 0)
    cp_put(s, 72, 0)
    cp_put(s, 80, 0)
    return wr16_pending(s, 1, 1, 0)

def wr16_clock(r: readbuf, s: mutbuf, phase: u64) -> u32:
    if length(r) != 8:
        return wr16_fail(s, u32(111))
    now = cp_read(r, 0)
    cp_put(s, 72, now)
    if phase == 1:
        if now > 18446744073459551615:
            return wr16_fail(s, u32(111))
        cp_put(s, 64, now + 250000000)
        if cp_get(s, 440) == 1:
            if cp_get(s, 448) < cp_get(s, 64):
                cp_put(s, 64, cp_get(s, 448))
        return wr16_pending(s, 2, 1, 0)
    if now >= cp_get(s, 64):
        return wr16_fail(s, u32(119))
    if phase == 2:
        return wr16_pending(s, 3, 2, 0)
    if phase == 5:
        cp_put(s, 8192, cp_get(s, 64))
        cp_wcopy(s, 1024, 8200, 3554)
        return wr16_pending(s, 6, 4, 3562)
    if phase == 8:
        cp_wcopy(s, 328, 256, 72)
        cp_put(s, 56, 1)
        if cp_get(s, 432) == 2:
            return wr16_fail(s, u32(121))
        return wr16_finish(s, u32(0), 72)
    return wr16_fail(s, u32(107))

def wr16_random(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 32:
        return wr16_fail(s, u32(112))
    any_byte = 0
    i = 0
    while i < 32:
        any_byte = any_byte | byte(r, i)
        i = i + 1
    if any_byte == 0:
        return wr16_fail(s, u32(112))
    cp_copy(r, 0, s, 400, 32)
    fill(s, 1024, 3554, 0)
    store_byte(s, 1024, 80)
    store_byte(s, 1025, 87)
    store_byte(s, 1026, 82)
    store_byte(s, 1027, 49)
    store_byte(s, 1028, cp_get(s, 432))
    cp_wcopy(s, 128, 1029, 64)
    cp_wcopy(s, 456, 1093, 144)
    cp_wcopy(s, 400, 1237, 32)
    wr16_request_domain(s)
    cp_wcopy(s, 1024, 8236, 245)
    return wr16_pending(s, 4, 3, 289)

def wr16_signed(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 3309:
        return wr16_fail(s, u32(113))
    cp_copy(r, 0, s, 1269, 3309)
    return wr16_pending(s, 5, 1, 0)

def wr16_transport(r: readbuf, s: mutbuf) -> u32:
    cp_put(s, 80, 1)
    if length(r) == 0:
        return wr16_fail(s, u32(114))
    if length(r) != 3481:
        return wr16_fail(s, u32(115))
    if wr16_u32(r, 0) != 0x31535750:
        return wr16_fail(s, u32(115))
    if cp_equal(r, 4, s, 128, 64) != 1:
        return wr16_fail(s, u32(115))
    if cp_equal(r, 140, s, 400, 32) != 1:
        return wr16_fail(s, u32(115))
    cp_copy(r, 0, s, 4608, 3481)
    wr16_reply_domain(s)
    cp_wcopy(s, 4608, 8234, 172)
    cp_wcopy(s, 4780, 8406, 3309)
    return wr16_pending(s, 7, 5, 3523)

def wr16_verified(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 8:
        return wr16_fail(s, u32(116))
    if cp_read(r, 0) != 0:
        return wr16_fail(s, u32(116))
    if byte(s, 4676) > 127:
        return wr16_fail(s, u32(117))
    any_byte = 0
    i = 4676
    while i < 4684:
        any_byte = any_byte | byte(s, i)
        i = i + 1
    if any_byte == 0:
        return wr16_fail(s, u32(117))
    any_byte = 0
    i = 4684
    while i < 4748:
        any_byte = any_byte | byte(s, i)
        i = i + 1
    if any_byte == 0:
        return wr16_fail(s, u32(117))
    if cp_get(s, 56) != 0:
        order = cp_compare(s, 4676, 256, 8)
        if order == 0:
            return wr16_fail(s, u32(118))
        if order == 1:
            if cp_compare(s, 4676, 256, 72) != 1:
                return wr16_fail(s, u32(118))
    cp_wcopy(s, 4676, 328, 72)
    if cp_get(s, 432) == 2:
        if cp_compare(s, 328, 528, 72) == 1:
            cp_wcopy(s, 328, 256, 72)
            cp_put(s, 56, 1)
            return wr16_finish(s, u32(0), 72)
    return wr16_pending(s, 8, 1, 0)

def wr16_valid_point(r: readbuf, at: u64) -> u64:
    sequence = wr16_be64(r, at)
    if sequence == 0:
        return 0
    if sequence > 9223372036854775807:
        return 0
    any_byte = 0
    i = 0
    while i < 64:
        any_byte = any_byte | byte(r, at + 8 + i)
        i = i + 1
    if any_byte == 0:
        return 0
    return 1

def wr16_be64(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = (value << 8) | byte(r, at + i)
        i = i + 1
    return value

def wr16_known_sequence(s: mutbuf) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = (value << 8) | byte(s, 256 + i)
        i = i + 1
    return value

def wr16_pending(s: mutbuf, phase: u64, action: u64, n: u64) -> u32:
    cp_put(s, 0, phase)
    cp_put(s, 8, action)
    cp_put(s, 16, n)
    cp_put(s, 24, 0)
    cp_put(s, 32, 198)
    return 198

def wr16_fail(s: mutbuf, code: u32) -> u32:
    if cp_get(s, 80) != 0:
        cp_put(s, 40, 1)
    return wr16_finish(s, code, 0)

def wr16_finish(s: mutbuf, code: u32, n: u64) -> u32:
    cp_put(s, 0, 0)
    cp_put(s, 8, 0)
    cp_put(s, 16, 0)
    cp_put(s, 24, n)
    cp_put(s, 32, u64(code))
    return code

def wr16_u32(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 4:
        value = value | (byte(r, at + i) << (8 * i))
        i = i + 1
    return value
