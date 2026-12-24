def g42s_start(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) < 268:
        return g42s_fault(c, 1)
    if tr_read(r, 0) != 5137257287:
        return g42s_fault(c, 2)
    if tr_read(r, 140) != 6:
        return g42s_fault(c, 3)
    n = tr_read(r, 260)
    kept = n
    if kept > 4096:
        kept = 4096
    if length(r) != 268 + kept:
        return g42s_fault(c, 4)
    fill(c, 0, 1048576, 0)
    cp_copy(r, 8, c, 1224, 32)
    cp_copy(r, 40, c, 1120, 100)
    cp_copy(r, 148, c, 1088, 32)
    cp_copy(r, 180, c, 1256, 80)
    cp_copy(r, 268, c, 700000, kept)
    cp_put(c, 392, n)
    if cp_get(c, 1256) > 1:
        return g42s_fault(c, 5)
    g42s_literal(c, 1, 8192)
    return g42s_issue(c, 1, 7, 15)


def g42s_after_record(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 5808:
        return g42s_fault(c, 10)
    cp_copy(r, 8, c, 600000, 5800)
    flags = byte(c, 600641)
    if (flags & 64) != 0:
        n = cp_get(c, 392)
        if n != cp_get(c, 601368):
            return g42s_fail(c, 1, 40, 0)
        if not g42s_self_equal(c, 700000, 601376, n):
            return g42s_fail(c, 1, 40, 0)
        cp_put(c, 384, 1)
        if (flags & 128) != 0:
            cp_put(c, 384, 2)
        return g42s_replay(c, s)
    if (flags & 8) == 0:
        return g42s_fail(c, 1, 39, 0)
    if (flags & 48) != 0:
        return g42s_fail(c, 1, 39, 0)
    cp_put(c, 384, 0)
    cp_wcopy(c, 600032, 512, 569)
    return g42s_issue(c, 21, 16, 0)


def g42s_after_deadline(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) < 24:
        return g42s_fault(c, 12)
    if tr_read(r, 8) != 3:
        return g42s_fail(c, 1, 26, 0)
    if length(r) != 24:
        return g42s_fault(c, 12)
    cp_put(c, 1672, tr_read(r, 16))
    if not g42s_self_equal(c, 1600, 545, 64):
        return g42s_fail(c, 1, 24, 0)
    if cp_get(c, 1672) != cp_get(c, 945):
        return g42s_fail(c, 1, 24, 0)
    if cp_get(c, 1664) == 0:
        return g42s_fail(c, 1, 24, 0)
    if cp_get(c, 1568) >= cp_get(c, 1672):
        return g42s_fail(c, 1, 24, 0)
    if cp_get(c, 1664) != cp_get(c, 600601):
        return g42s_fail(c, 1, 25, 0)
    cp_wcopy(c, 512, 8192, 569)
    cp_put(c, 8761, cp_get(c, 392))
    return g42s_issue(c, 29, 18, 577)


def g42s_after_wire(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 145:
        return g42s_fault(c, 13)
    if byte(r, 8) != 2:
        return g42s_fail(c, 1, 42, 0)
    cp_copy(r, 9, c, 1784, 96)
    if not g42s_self_equal(c, 1784, 513, 32):
        return g42s_fail(c, 1, 42, 0)
    if not g42s_self_equal(c, 1816, 1088, 32):
        return g42s_fail(c, 1, 42, 0)
    if not g42s_self_equal(c, 1848, 577, 32):
        return g42s_fail(c, 1, 42, 0)
    if tr_read(r, 137) != cp_get(c, 600601):
        return g42s_fail(c, 1, 42, 0)
    n = cp_get(c, 392)
    if any_bits(n == 0, n > 4096):
        if not g42s_self_equal(c, 1408, 1120, 96):
            return g42s_fail(c, 1, 22, 0)
        if byte(s, 264) == 1:
            if cp_get(c, 1576) <= cp_get(s, 440):
                if not g42s_equal(c, 1408, s, 272, 176):
                    return g42s_fail(c, 1, 43, 0)
        return g42s_fail(c, 1, 39, 0)
    store_byte(c, 720000, 6)
    cp_wcopy(c, 1088, 720001, 32)
    cp_wcopy(c, 1408, 720033, 176)
    cp_wcopy(c, 1344, 720209, 40)
    cp_copy(r, 105, c, 720249, 32)
    g42s_put32(c, 720281, n)
    cp_wcopy(c, 700000, 720285, n)
    cp_put(c, 376, 285 + n)
    return g42s_append(c, s)
