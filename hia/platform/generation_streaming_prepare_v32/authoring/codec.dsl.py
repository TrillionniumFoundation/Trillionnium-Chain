def g32c_put(s: mutbuf, at: u64, value: u64) -> u64:
    i = 0
    while i < 8:
        store_byte(s, at + i, (value >> (8 * i)) & 255)
        i = i + 1
    return 0


def g32c_word(s: mutbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (u64(byte(s, at + i)) << (8 * i))
        i = i + 1
    return value


def g32c_u32(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 4:
        value = value | (u64(byte(r, at + i)) << (8 * i))
        i = i + 1
    return value


def g32c_fail(s: mutbuf, selector: u64, arg0: u64, arg1: u64, cursor: u64) -> u32:
    g32c_put(s, 8, selector)
    g32c_put(s, 16, arg0)
    g32c_put(s, 24, arg1)
    g32c_put(s, 32, cursor)
    return 1


def g32c_skip(r: readbuf, s: mutbuf, cursor: u64, amount: u64) -> u64:
    if cursor > length(r):
        g32c_fail(s, 1, 0, 0, cursor)
        return cursor
    if amount > length(r) - cursor:
        g32c_fail(s, 1, 0, 0, cursor)
        return cursor
    return cursor + amount


def g32c_enum(r: readbuf, s: mutbuf, cursor: u64, variants: u64) -> u64:
    next_cursor = g32c_skip(r, s, cursor, 1)
    if g32c_word(s, 8) != 0:
        return cursor
    tag = u64(byte(r, cursor))
    if tag >= variants:
        g32c_fail(s, 3, tag, 0, cursor)
    return next_cursor


def g32c_utf8(r: readbuf, s: mutbuf, start: u64, size: u64) -> u32:
    i = 0
    while i < size:
        lead = u64(byte(r, start + i))
        if lead < 128:
            i = i + 1
            continue
        width = 0
        if all_bits(lead >= 194, lead <= 223):
            width = 2
        if all_bits(lead >= 224, lead <= 239):
            width = 3
        if all_bits(lead >= 240, lead <= 244):
            width = 4
        if width == 0:
            return g32c_fail(s, 5, i, 1, start + i)
        if i + 1 >= size:
            return g32c_fail(s, 6, i, 0, start + i)
        second = u64(byte(r, start + i + 1))
        if any_bits(second < 128, second > 191):
            return g32c_fail(s, 5, i, 1, start + i)
        if all_bits(lead == 224, second < 160):
            return g32c_fail(s, 5, i, 1, start + i)
        if all_bits(lead == 237, second >= 160):
            return g32c_fail(s, 5, i, 1, start + i)
        if all_bits(lead == 240, second < 144):
            return g32c_fail(s, 5, i, 1, start + i)
        if all_bits(lead == 244, second > 143):
            return g32c_fail(s, 5, i, 1, start + i)
        if width == 2:
            i = i + 2
            continue
        if i + 2 >= size:
            return g32c_fail(s, 6, i, 0, start + i)
        third = u64(byte(r, start + i + 2))
        if any_bits(third < 128, third > 191):
            return g32c_fail(s, 5, i, 2, start + i)
        if width == 3:
            i = i + 3
            continue
        if i + 3 >= size:
            return g32c_fail(s, 6, i, 0, start + i)
        fourth = u64(byte(r, start + i + 3))
        if any_bits(fourth < 128, fourth > 191):
            return g32c_fail(s, 5, i, 3, start + i)
        i = i + 4
    return 0


def g32c_sequence(r: readbuf, s: mutbuf, cursor: u64, text: bool) -> u64:
    start = g32c_skip(r, s, cursor, 4)
    if g32c_word(s, 8) != 0:
        return cursor
    size = g32c_u32(r, cursor)
    end = g32c_skip(r, s, start, size)
    if g32c_word(s, 8) != 0:
        return start
    if text:
        g32c_utf8(r, s, start, size)
    return end


def g32c_validate(r: readbuf, s: mutbuf) -> u32:
    if length(s) != 64:
        return 199
    i = 0
    while i < 64:
        store_byte(s, i, 0)
        i = i + 1
    store_byte(s, 0, 71)
    store_byte(s, 1, 67)
    store_byte(s, 2, 51)
    store_byte(s, 3, 50)
    store_byte(s, 4, 1)
    g32c_put(s, 40, length(r))
    cursor = g32c_enum(r, s, 0, 8)
    if g32c_word(s, 8) != 0:
        return 1
    tag = u64(byte(r, 0))
    if tag == 0:
        cursor = g32c_skip(r, s, cursor, 216)
        if g32c_word(s, 8) != 0:
            return 1
        cursor = g32c_enum(r, s, cursor, 1)
        if g32c_word(s, 8) != 0:
            return 1
        cursor = g32c_skip(r, s, cursor, 648)
    if tag == 1:
        cursor = g32c_skip(r, s, cursor, 248)
    if tag == 2:
        cursor = g32c_skip(r, s, cursor, 128)
        if g32c_word(s, 8) != 0:
            return 1
        cursor = g32c_sequence(r, s, cursor, True)
    if tag == 3:
        cursor = g32c_skip(r, s, cursor, 440)
        if g32c_word(s, 8) != 0:
            return 1
        cursor = g32c_sequence(r, s, cursor, True)
        if g32c_word(s, 8) != 0:
            return 1
        cursor = g32c_sequence(r, s, cursor, True)
        if g32c_word(s, 8) != 0:
            return 1
        cursor = g32c_skip(r, s, cursor, 96)
    if tag == 4:
        cursor = g32c_skip(r, s, cursor, 32)
        if g32c_word(s, 8) != 0:
            return 1
        cursor = g32c_enum(r, s, cursor, 4)
        if g32c_word(s, 8) != 0:
            return 1
        cursor = g32c_skip(r, s, cursor, 32)
        if g32c_word(s, 8) != 0:
            return 1
        next_cursor = g32c_skip(r, s, cursor, 1)
        if g32c_word(s, 8) != 0:
            return 1
        flag = u64(byte(r, cursor))
        if flag > 1:
            return g32c_fail(s, 4, flag, 0, cursor)
        cursor = next_cursor
        if flag == 1:
            cursor = g32c_skip(r, s, cursor, 32)
    if tag == 5:
        cursor = g32c_skip(r, s, cursor, 64)
    if tag == 6:
        cursor = g32c_skip(r, s, cursor, 280)
        if g32c_word(s, 8) != 0:
            return 1
        cursor = g32c_sequence(r, s, cursor, False)
    if tag == 7:
        cursor = g32c_skip(r, s, cursor, 208)
        if g32c_word(s, 8) != 0:
            return 1
        cursor = g32c_enum(r, s, cursor, 4)
        if g32c_word(s, 8) != 0:
            return 1
        cursor = g32c_skip(r, s, cursor, 144)
    if g32c_word(s, 8) != 0:
        return 1
    if cursor != length(r):
        return g32c_fail(s, 2, 0, 0, cursor)
    g32c_put(s, 32, cursor)
    return 0
