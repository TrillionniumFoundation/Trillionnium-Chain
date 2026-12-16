def f0(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    if length(r) != 224:
        return 100
    if wt25_read(r, 0) != 13887060336461399:
        return 100
    if length(s) < 192:
        return 102
    if wt25_read(r, 16) > 1:
        return 100
    if wt25_read(r, 24) > 1:
        return 100
    if wt25_read(r, 32) > 1:
        return 100
    if wt25_read(r, 40) > 1:
        return 100
    if wt25_read(r, 56) > 1:
        return 100
    if wt25_read(r, 48) > 4294967295:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 40) == 0:
        if wt25_read(r, 32) != 0:
            return wt25_publish(r, s, 107, 1)
        if wt25_read(r, 48) == 0:
            return wt25_publish(r, s, 107, 1)
        if wt25_read(r, 216) != 0:
            return wt25_publish(r, s, 107, 1)
        # Frozen inner owner retains local validation before availability.
        return wt25_publish(r, s, wt25_read(r, 48), 0)
    if wt25_read(r, 32) != 1:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 16) != 0:
        return wt25_publish(r, s, 107, 1)
    operation = wt25_read(r, 8)
    if operation < 1:
        return wt25_publish(r, s, 107, 1)
    if operation > 2:
        return wt25_publish(r, s, 107, 1)
    code = wt25_read(r, 64)
    if wt25_read(r, 216) != code:
        return wt25_publish(r, s, 107, 1)
    if code == 198:
        return wt25_authenticated(r, s)
    if code != 107:
        if code != 119:
            if code != 2301:
                if code != 2302:
                    if code != 2303:
                        return wt25_publish(r, s, 107, 1)
    # Only the actual inner transport failure114 with unavailable1 permits a
    # typed terminal code. Never replace a different native underlying failure.
    if wt25_read(r, 48) != 114:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 56) != 1:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 72) != 1:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 80) != operation - 1:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 88) != 0:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 136) != 0:
        return wt25_publish(r, s, 107, 1)
    return wt25_publish(r, s, code, 0)

def wt25_authenticated(r: readbuf, s: mutbuf) -> u32:
    if wt25_read(r, 72) != 0:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 80) != 0:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 88) != 5:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 96) != 0:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 104) != 0:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 112) != 3:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 120) != 3554:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 128) != 3481:
        return wt25_publish(r, s, 107, 1)
    if wt25_read(r, 136) != 3481:
        return wt25_publish(r, s, 107, 1)
    original = wt25_read(r, 48)
    if original == 0:
        if wt25_read(r, 56) != 0:
            return wt25_publish(r, s, 107, 1)
        return wt25_publish(r, s, 0, 0)
    if wt25_read(r, 56) != 1:
        return wt25_publish(r, s, 107, 1)
    if original != 107:
        if original != 111:
            if original < 115:
                return wt25_publish(r, s, 107, 1)
            if original > 121:
                return wt25_publish(r, s, 107, 1)
            if original == 120:
                return wt25_publish(r, s, 107, 1)
    # Complete transport does not bypass context/signature/checkpoint/deadline.
    return wt25_publish(r, s, original, 0)

def wt25_publish(r: readbuf, s: mutbuf, code: u64, fatal: u64) -> u32:
    unavailable = wt25_read(r, 16) | wt25_read(r, 56)
    fence = wt25_read(r, 24)
    if fatal == 1:
        unavailable = 1
    if wt25_read(r, 32) == 1:
        if code != 0:
            unavailable = 1
            if wt25_read(r, 8) == 2:
                fence = 1
    fill(s, 0, 192, 0)
    wt25_put(s, 0, code)
    wt25_put(s, 8, unavailable)
    wt25_put(s, 16, fence)
    wt25_put(s, 24, wt25_read(r, 48))
    wt25_put(s, 64, 255)
    if wt25_read(r, 40) == 1:
        i = 0
        while i < 80:
            store_byte(s, 32 + i, byte(r, 64 + i))
            i = i + 1
    if code == 0:
        i = 0
        while i < 72:
            store_byte(s, 112 + i, byte(r, 144 + i))
            i = i + 1
    wt25_put(s, 184, fatal)
    return u32(code)

def wt25_read(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(r, at + i) << (8 * i))
        i = i + 1
    return value

def wt25_put(s: mutbuf, at: u64, value: u64) -> u64:
    i = 0
    while i < 8:
        store_byte(s, at + i, value >> (8 * i))
        i = i + 1
    return 0
