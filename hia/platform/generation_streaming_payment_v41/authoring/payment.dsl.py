def g41p_start(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 260:
        return g41p_fault(c, 1)
    if tr_read(r, 0) != 5120479303:
        return g41p_fault(c, 2)
    if tr_read(r, 140) != 7:
        return g41p_fault(c, 3)
    fill(c, 0, 1048576, 0)
    cp_copy(r, 8, c, 1224, 32)
    cp_copy(r, 40, c, 1120, 100)
    cp_copy(r, 148, c, 1088, 32)
    cp_copy(r, 180, c, 1256, 80)
    if cp_get(c, 1256) > 1:
        return g41p_fault(c, 4)
    g41p_literal(c, 1, 8192)
    return g41p_issue(c, 1, 7, 15)


def g41p_after_record(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 5808:
        return g41p_fault(c, 10)
    cp_copy(r, 8, c, 600000, 5800)
    flags = byte(c, 600641)
    if (flags & 128) != 0:
        return g41p_replay(c, s)
    if (flags & 64) == 0:
        return g41p_fail(c, 1, 41, 0)
    store_byte(c, 8192, 2)
    cp_wcopy(c, 600033, 8193, 32)
    cp_wcopy(c, 1088, 8225, 32)
    cp_wcopy(c, 600097, 8257, 32)
    cp_wcopy(c, 600609, 8289, 32)
    cp_put(c, 8321, cp_get(c, 600601))
    return g41p_issue(c, 46, 18, 137)


def g41p_after_payment(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 329:
        return g41p_fault(c, 11)
    store_byte(c, 2048, 7)
    cp_wcopy(c, 1088, 2049, 32)
    cp_copy(r, 8, c, 2081, 321)
    cp_put(c, 376, 354)
    return g41p_append(c, s)
