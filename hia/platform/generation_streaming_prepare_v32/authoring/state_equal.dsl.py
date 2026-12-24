def g32p_capture_expected(c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 4304, cp_get(s, 24))
    cp_put(c, 4312, cp_get(s, 32))
    cp_wout(s, 264, c, 4320, 184)
    cp_wout(s, 4096, c, 300000, cp_get(s, 24) * 64)
    return 0


def g32p_state_equal(c: mutbuf, s: mutbuf, after: u64) -> u32:
    if cp_get(s, 40) != cp_get(c, 2944):
        return g32p_fail(c, 1, 5, 0)
    if not g32p_equal(s, 64, c, 2952, 32):
        return g32p_fail(c, 1, 5, 0)
    if cp_get(s, 24) != cp_get(c, 4304):
        return g32p_fail(c, 1, 5, 0)
    if cp_get(s, 32) != cp_get(c, 4312):
        return g32p_fail(c, 1, 5, 0)
    if not g32p_equal(s, 264, c, 4320, 184):
        return g32p_fail(c, 1, 5, 0)
    cp_put(c, 4512, 0)
    cp_put(c, 4536, after)
    return g32p_state_record(c, s)


def g32p_state_record(c: mutbuf, s: mutbuf) -> u32:
    index = cp_get(c, 4512)
    count = cp_get(c, 4304)
    if index >= count:
        cp_put(c, 112, 1)
        if cp_get(c, 4536) == 1:
            return g32p_scan_open(c)
        return g32p_scan_next(c)
    original = index
    if not g32p_equal(c, 300000 + original * 64, s, 4096 + index * 64, 32):
        original = 0
        while original < count:
            if g32p_equal(c, 300000 + original * 64, s, 4096 + index * 64, 32):
                break
            original = original + 1
        if original == count:
            return g32p_fail(c, 1, 5, 0)
    if not g32p_equal(c, 300000 + original * 64, s, 4096 + index * 64, 64):
        return g32p_fail(c, 1, 5, 0)
    cp_put(c, 4520, original)
    cp_put(c, 8192, 23 + index // 180)
    cp_put(c, 8200, 64 + (index % 180) * 5800)
    cp_put(c, 8208, 5800)
    return g32p_issue(c, 117, 34, 24)


def g32p_state_current(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 5808:
        return g32p_fault(c, 56)
    cp_copy(r, 8, c, 230000, 5800)
    original = cp_get(c, 4520)
    cp_put(c, 8192, original // 180)
    cp_put(c, 8200, 64 + (original % 180) * 5800)
    cp_put(c, 8208, 5800)
    return g32p_issue(c, 118, 34, 24)


def g32p_state_original(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 5808:
        return g32p_fault(c, 57)
    i = 0
    while i < 5800:
        if byte(r, 8 + i) != byte(c, 230000 + i):
            return g32p_fail(c, 1, 5, 0)
        i = i + 1
    cp_put(c, 4512, cp_get(c, 4512) + 1)
    return g32p_state_record(c, s)
