def f0(r: readbuf, s: mutbuf, bank: mutbuf) -> u32:
    if length(s) != 1048576:
        return 199
    if length(bank) != 1048576:
        return 199
    if length(r) < 8:
        return g32_protocol(s, 1)
    phase = cp_get(s, 0)
    command = tr_read(r, 0)
    if phase == 0:
        return g32_initialize(r, s, command)
    if phase == 15:
        return 1
    if phase == 2:
        if command != 3:
            return g32_protocol(s, 2)
        if length(r) != 8:
            return g32_protocol(s, 3)
        return g32_borrow_bank(s, bank)
    if phase == 4:
        if command != 3:
            return g32_protocol(s, 18)
        if length(r) != 8:
            return g32_protocol(s, 19)
        return g32_read_bank(s, bank)
    if phase == 3:
        if command == 0:
            return g32_initialize(r, s, command)
        if command == 4:
            return g32_lookup(r, s)
        if command == 5:
            return g32_append(r, s)
        return g32_protocol(s, 20)
    if phase != 1:
        return g32_protocol(s, 4)
    if command == 1:
        return g32_row(r, s)
    if command == 2:
        return g32_finish(r, s)
    return g32_protocol(s, 5)


def g32_lookup(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 40:
        return g32_protocol(s, 21)
    fill(s, 599992, 656, 0)
    cp_copy(r, 8, s, 600000, 32)
    count = cp_get(s, 24)
    i = 0
    while i < count:
        if g32_equal(s, 600000, 4096 + i * 64, 32):
            cp_put(s, 448, i)
            cp_put(s, 456, cp_get(s, 584) + i // 180)
            cp_put(s, 0, 4)
            return 198
        i = i + 1
    return 0


def g32_read_bank(s: mutbuf, bank: mutbuf) -> u32:
    if cp_get(bank, 0) != 14444009543:
        return g32_protocol(s, 22)
    if cp_get(bank, 8) != cp_get(s, 456):
        return g32_protocol(s, 23)
    base = 64 + (cp_get(s, 448) % 180) * 5800
    cp_wout(bank, base, s, 600000, 648)
    cp_put(s, 599992, 1)
    cp_put(s, 0, 3)
    return 0


def g32_append(r: readbuf, s: mutbuf) -> u32:
    if length(r) < 56:
        return g32_protocol(s, 24)
    seen = cp_get(s, 40)
    if seen == 18446744073709551615:
        return g32_invalid(s, 1)
    if seen >= cp_get(s, 56) * 12:
        return g32_invalid(s, 17)
    cp_put(s, 48, seen + 1)
    cp_copy(r, 16, s, 96, 32)
    cp_put(s, 0, 1)
    return g32_row(r, s)


def g32_invalid(s: mutbuf, code: u64) -> u32:
    cp_put(s, 0, 15)
    cp_put(s, 8, 1)
    cp_put(s, 16, code)
    return 1


def g32_protocol(s: mutbuf, diagnostic: u64) -> u32:
    cp_put(s, 0, 15)
    cp_put(s, 552, diagnostic)
    return 199


def g32_equal(s: mutbuf, a: u64, b: u64, n: u64) -> bool:
    i = 0
    while i < n:
        if byte(s, a + i) != byte(s, b + i):
            return False
        i = i + 1
    return True


def g32_put32(s: mutbuf, at: u64, value: u64) -> u64:
    i = 0
    while i < 4:
        store_byte(s, at + i, (value >> (8 * i)) & 255)
        i = i + 1
    return 0


def g32_initialize(r: readbuf, s: mutbuf, command: u64) -> u32:
    if command != 0:
        return g32_protocol(s, 6)
    if length(r) != 188:
        return g32_protocol(s, 7)
    bank_base = tr_read(r, 180)
    if not any_bits(bank_base == 0, bank_base == 23):
        return g32_protocol(s, 25)
    maximum = gev2_read_u32(r, usize(136))
    if maximum < 1:
        return g32_invalid(s, 37)
    if maximum > 4096:
        return g32_invalid(s, 37)
    count = tr_read(r, 140)
    if count > maximum * 12:
        return g32_invalid(s, 46)
    fill(s, 0, 1048576, 0)
    cp_copy(r, 8, s, 128, 32)
    cp_copy(r, 40, s, 160, 100)
    cp_copy(r, 148, s, 96, 32)
    cp_put(s, 48, count)
    cp_put(s, 56, maximum)
    cp_put(s, 584, bank_base)
    cp_put(s, 0, 1)
    return 0


def g32_row(r: readbuf, s: mutbuf) -> u32:
    if length(r) < 56:
        return g32_protocol(s, 8)
    n = tr_read(r, 48)
    if n > 16384:
        return g32_invalid(s, 7)
    if length(r) != n + 56:
        return g32_protocol(s, 9)
    seen = cp_get(s, 40)
    count = cp_get(s, 48)
    if seen >= count:
        return g32_invalid(s, 20)
    if tr_read(r, 8) != seen + 1:
        return g32_invalid(s, 20)
    cp_copy(r, 8, s, 528384, 48 + n)
    cp_put(s, 464, n)
    selected = cp_get(s, 24)
    tag = 255
    if n > 0:
        tag = byte(r, 56)
    if tag != 0:
        if n >= 33:
            i = 0
            while i < selected:
                if g32_equal(s, 528433, 4096 + i * 64, 32):
                    selected = i
                    break
                i = i + 1
    if selected > 4096:
        return g32_protocol(s, 10)
    cp_put(s, 448, selected)
    cp_put(s, 456, cp_get(s, 584) + selected // 180)
    cp_put(s, 0, 2)
    return 198


def g32_borrow_bank(s: mutbuf, bank: mutbuf) -> u32:
    expected = cp_get(s, 456)
    if expected >= 46:
        return g32_protocol(s, 11)
    magic = cp_get(bank, 0)
    if magic == 0:
        fill(bank, 0, 1048576, 0)
        cp_put(bank, 0, 14444009543)
        cp_put(bank, 8, expected)
    if cp_get(bank, 0) != 14444009543:
        return g32_protocol(s, 12)
    if cp_get(bank, 8) != expected:
        return g32_protocol(s, 13)
    return g32_apply_owned(s, bank)


def g32_projection(s: mutbuf, bank: mutbuf, p: mutbuf) -> u32:
    fill(p, 0, length(p), 0)
    records = cp_get(s, 24)
    operations = cp_get(s, 32)
    selected = cp_get(s, 448)
    n = cp_get(s, 464)
    g32_put32(p, 0, 843338311)
    g32_put32(p, 4, n)
    g32_put32(p, 8, records)
    g32_put32(p, 12, operations)
    g32_put32(p, 16, cp_get(s, 56))
    cp_wout(s, 160, p, 20, 96)
    cp_wout(s, 264, p, 116, 1)
    cp_wout(s, 272, p, 117, 176)
    cp_wout(s, 528432, p, 935, n)
    if selected < records:
        base = 64 + (selected % 180) * 5800
        cp_wout(bank, base, p, 294, 32)
        cp_wout(bank, base + 32, p, 326, 569)
        cp_wout(bank, base + 601, p, 927, 8)
        cp_wout(bank, base + 609, p, 895, 32)
        cp_wout(bank, base + 641, p, 293, 1)
    else:
        if n >= 33:
            cp_wout(s, 528433, p, 294, 32)
    at = 935 + n
    cp_wout(s, 4096, p, at, records * 64)
    at = at + records * 64
    cp_wout(s, 266240, p, at, operations * 32)
    return 0


def g32_retain(s: mutbuf, bank: mutbuf, q: mutbuf) -> u32:
    selected = cp_get(s, 448)
    base = 64 + (selected % 180) * 5800
    tag = byte(q, 4)
    if tag == 0:
        if selected != cp_get(s, 24):
            return g32_protocol(s, 14)
        if selected >= cp_get(s, 56):
            return g32_protocol(s, 15)
        fill(bank, base, 5800, 0)
        cp_wout(q, 12, bank, base, 32)
        cp_wout(s, 528649, bank, base + 32, 569)
        cp_wout(s, 529282, bank, base + 601, 8)
        store_byte(bank, base + 641, 1)
        cp_wout(q, 12, s, 4096 + selected * 64, 32)
        cp_wcopy(s, 528650, 4096 + selected * 64 + 32, 32)
        cp_put(s, 24, selected + 1)
        cp_wout(q, 108, s, 272, 176)
        store_byte(s, 264, 1)
    else:
        if any_bits(tag == 1, tag == 6):
            used = cp_get(s, 32)
            if used >= 8192:
                return g32_protocol(s, 16)
            cp_wout(q, 221, s, 266240 + used * 32, 32)
            cp_put(s, 32, used + 1)
            if tag == 6:
                cp_wout(q, 221, bank, base + 609, 32)
        store_byte(bank, base + 641, byte(q, 44))
        if tag == 2:
            n = cp_get(s, 464) - 133
            cp_put(bank, base + 648, n)
            cp_wout(s, 528565, bank, base + 656, n)
        if tag == 3:
            cp_wout(s, 528681, bank, base + 1168, 32)
            cp_wout(s, 528955, bank, base + 1200, 64)
        if tag == 4:
            n = cp_get(s, 464) - 33
            cp_wout(s, 528465, bank, base + 1264, n)
        if tag == 5:
            cp_wout(s, 528465, bank, base + 1336, 32)
        if tag == 6:
            n = cp_get(s, 464) - 285
            cp_put(bank, base + 1368, n)
            cp_wout(s, 528717, bank, base + 1376, n)
        if tag == 7:
            cp_wout(s, 528465, bank, base + 5472, 321)
        local: bool = any_bits(tag == 2, any_bits(tag == 4, tag == 5))
        if not local:
            cp_wout(q, 45, s, 272, 176)
            store_byte(s, 264, 1)
    cp_wcopy(s, 528392, 64, 32)
    cp_put(s, 40, cp_get(s, 40) + 1)
    cp_put(s, 0, 1)
    return 0


def g32_finish(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 8:
        return g32_protocol(s, 17)
    if cp_get(s, 40) != cp_get(s, 48):
        return g32_invalid(s, 15)
    if not g32_equal(s, 64, 96, 32):
        return g32_invalid(s, 15)
    cp_put(s, 0, 3)
    return 0
