def g43r_start(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 260:
        return g43r_fault(c, 1)
    if tr_read(r, 0) != 5154034247:
        return g43r_fault(c, 2)
    if tr_read(r, 140) != 8:
        return g43r_fault(c, 3)
    fill(c, 0, 1048576, 0)
    cp_copy(r, 8, c, 1224, 32)
    cp_copy(r, 40, c, 1120, 100)
    cp_copy(r, 148, c, 1088, 32)
    cp_copy(r, 180, c, 1256, 80)
    if cp_get(c, 1256) > 1:
        return g43r_fault(c, 4)
    n = g43r_literal(c, 13, 8192)
    return g43r_issue(c, 1, 7, n)


def g43r_after_begin(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 1)
    cp_put(c, 80, 0)
    return g43r_load(c, s)


def g43r_scan_initialized(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g43r_fold_failure(c, s)
    return g43r_scan_open(c)


def g43r_scan_applied(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g43r_fold_failure(c, s)
    return g43r_scan_next(c)


def g43r_scan_finished(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g43r_fold_failure(c, s)
    if cp_get(c, 1256) == 1:
        code: u32 = g43r_fence_owned(c, s)
        if code == u32(1):
            return g43r_fail(c, 1, 38, 0)
        if code != u32(0):
            return g43r_fault(c, 5)
    if cp_get(c, 384) == 0:
        cp_wout(s, 40, c, 2944, 8)
        cp_wout(s, 64, c, 2952, 32)
        n = g43r_literal(c, 2, 8192)
        return g43r_issue(c, 40, 7, n)
    cp_wout(s, 40, c, 3000, 8)
    cp_wout(s, 64, c, 3008, 32)
    n = g43r_literal(c, 2, 8192)
    return g43r_issue(c, 42, 7, n)


def g43r_first_committed(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 0)
    cp_put(c, 8192, 4)
    cp_wcopy(c, 1088, 8200, 32)
    return g43r_issue(c, 20, 32, 40)


def g43r_after_record(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 5808:
        return g43r_fault(c, 10)
    cp_copy(r, 8, c, 600000, 5800)
    if (byte(c, 600641) & 128) == 0:
        return g43r_fail(c, 1, 34, 0)
    cp_wcopy(c, 605648, 8192, 129)
    cp_put(c, 8321, cp_get(c, 600601))
    return g43r_issue(c, 46, 18, 137)


def g43r_after_payment(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 329:
        return g43r_fault(c, 11)
    cp_copy(r, 8, c, 700000, 321)
    if not g43r_self_equal(c, 700000, 1120, 96):
        return g43r_fail(c, 1, 22, 0)
    if byte(s, 264) == 1:
        if cp_get(c, 700168) <= cp_get(s, 440):
            if not g43r_equal(c, 700000, s, 272, 176):
                return g43r_fail(c, 1, 43, 0)
    if byte(c, 700176) != 2:
        return g43r_fail(c, 1, 3, 0)
    if not g43r_self_equal(c, 700177, 600033, 32):
        return g43r_fail(c, 1, 3, 0)
    if not g43r_self_equal(c, 700209, 1088, 32):
        return g43r_fail(c, 1, 3, 0)
    if not g43r_self_equal(c, 700241, 600097, 32):
        return g43r_fail(c, 1, 3, 0)
    amount = cp_get(c, 600601)
    if any_bits(cp_get(c, 700305) != amount, cp_get(c, 700313) != amount):
        return g43r_fail(c, 1, 3, 0)
    if not g43r_self_equal(c, 700273, 605745, 32):
        return g43r_fail(c, 1, 33, 0)
    cp_put(c, 384, 1)
    n = g43r_literal(c, 13, 8192)
    return g43r_issue(c, 41, 7, n)


def g43r_second_committed(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 0)
    if not g43r_self_equal(c, 2944, 3000, 40):
        return g43r_fail(c, 1, 32, 0)
    cp_wcopy(c, 700000, 4096, 321)
    cp_put(c, 24, 321)
    cp_put(c, 0, 997)
    cp_put(c, 8, 0)
    cp_put(c, 16, 0)
    return 0
