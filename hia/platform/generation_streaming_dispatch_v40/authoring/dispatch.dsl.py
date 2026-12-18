def g40d_start(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 260:
        return g40d_fault(c, 1)
    if tr_read(r, 0) != 5103699015:
        return g40d_fault(c, 2)
    if tr_read(r, 140) != 1:
        return g40d_fault(c, 3)
    fill(c, 0, 1048576, 0)
    cp_copy(r, 8, c, 1224, 32)
    cp_copy(r, 40, c, 1120, 100)
    cp_copy(r, 148, c, 1088, 32)
    cp_copy(r, 180, c, 1256, 80)
    if cp_get(c, 1256) > 1:
        return g40d_fault(c, 4)
    g40d_literal(c, 1, 8192)
    return g40d_issue(c, 1, 7, 15)


def g40d_after_record(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 5808:
        return g40d_fault(c, 10)
    cp_copy(r, 8, c, 600000, 5800)
    flags = byte(c, 600641)
    if (flags & 56) != 0:
        cp_put(c, 384, 2)
        return g40d_replay(c, s)
    if (flags & 2) != 0:
        cp_put(c, 384, 1)
        return g40d_replay(c, s)
    cp_put(c, 384, 0)
    cp_wcopy(c, 600032, 512, 569)
    return g40d_issue(c, 21, 16, 0)


def g40d_after_deadline(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) < 24:
        return g40d_fault(c, 12)
    if tr_read(r, 8) != 3:
        return g40d_fail(c, 1, 26, 0)
    if length(r) != 24:
        return g40d_fault(c, 12)
    cp_put(c, 1672, tr_read(r, 16))
    if not g40d_self_equal(c, 1600, 545, 64):
        return g40d_fail(c, 1, 24, 0)
    if cp_get(c, 1672) != cp_get(c, 945):
        return g40d_fail(c, 1, 24, 0)
    if cp_get(c, 1664) == 0:
        return g40d_fail(c, 1, 24, 0)
    if cp_get(c, 1568) >= cp_get(c, 1672):
        return g40d_fail(c, 1, 24, 0)
    if cp_get(c, 1664) != cp_get(c, 600601):
        return g40d_fail(c, 1, 25, 0)
    cp_wcopy(c, 512, 8192, 569)
    cp_wcopy(c, 1224, 8761, 32)
    return g40d_issue(c, 29, 18, 601)


def g40d_after_claim(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 8:
        return g40d_fault(c, 13)
    store_byte(c, 2048, 1)
    cp_wcopy(c, 1088, 2049, 32)
    cp_wcopy(c, 1408, 2081, 176)
    cp_wcopy(c, 1344, 2257, 40)
    cp_put(c, 376, 249)
    return g40d_append(c, s)
