def g33m_start(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) < 260:
        return g33m_fault(c, 1)
    if tr_read(r, 0) != 5153967175:
        return g33m_fault(c, 2)
    kind = tr_read(r, 140)
    count = length(r) - 260
    if kind == 2:
        if count < 104:
            return g33m_fault(c, 3)
        job_bytes = tr_read(r, 356)
        kept = job_bytes
        if kept > 512:
            kept = 512
        if count != 104 + kept:
            return g33m_fault(c, 4)
    else:
        if kind == 4:
            if not any_bits(count == 34, count == 66):
                return g33m_fault(c, 5)
        else:
            if kind != 5:
                return g33m_fault(c, 6)
            if count != 32:
                return g33m_fault(c, 7)
    fill(c, 0, 1048576, 0)
    cp_copy(r, 8, c, 1224, 32)
    cp_copy(r, 40, c, 1120, 100)
    cp_copy(r, 148, c, 1088, 32)
    cp_copy(r, 180, c, 1256, 80)
    cp_copy(r, 260, c, 700000, count)
    cp_put(c, 368, kind)
    cp_put(c, 392, count)
    if cp_get(c, 1256) > 1:
        return g33m_fault(c, 8)
    g33m_literal(c, 1, 8192)
    return g33m_issue(c, 1, 7, 15)


def g33m_after_begin(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 1)
    cp_put(c, 80, 0)
    return g33m_load(c, s)


def g33m_making(c: mutbuf, s: mutbuf) -> u32:
    cp_wout(s, 40, c, 3000, 8)
    cp_wout(s, 64, c, 3008, 32)
    if cp_get(c, 1256) == 1:
        code: u32 = g33m_fence_owned(c, s)
        if code == u32(1):
            return g33m_fail(c, 1, 38, 0)
        if code != u32(0):
            return g33m_fault(c, 9)
    cp_put(c, 8192, 4)
    cp_wcopy(c, 1088, 8200, 32)
    return g33m_issue(c, 20, 32, 40)


def g33m_after_lookup(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g33m_fold_failure(c, s)
    if cp_get(s, 599992) != 1:
        return g33m_fail(c, 1, 51, 0)
    cp_put(c, 8192, cp_get(s, 456))
    cp_put(c, 8200, 64 + (cp_get(s, 448) % 180) * 5800)
    cp_put(c, 8208, 5800)
    return g33m_issue(c, 45, 34, 24)


def g33m_job_equal(c: mutbuf) -> bool:
    n = cp_get(c, 700096)
    if n > 512:
        return False
    if n != cp_get(c, 600648):
        return False
    if not g33m_self_equal(c, 700000, 600473, 96):
        return False
    return g33m_self_equal(c, 700104, 600656, n)


def g33m_failure_equal(c: mutbuf) -> bool:
    wanted = 34
    if byte(c, 601297) == 1:
        wanted = 66
    if cp_get(c, 392) != wanted:
        return False
    return g33m_self_equal(c, 700000, 601264, wanted)


def g33m_after_record(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 5808:
        return g33m_fault(c, 10)
    cp_copy(r, 8, c, 600000, 5800)
    flags = byte(c, 600641)
    kind = cp_get(c, 368)
    if kind == 2:
        if (flags & 4) != 0:
            if not g33m_job_equal(c):
                return g33m_fail(c, 1, 12, 0)
            return g33m_replay(c, s)
        n = cp_get(c, 700096)
        if n > 512:
            return g33m_fail(c, 1, 35, 0)
        store_byte(c, 2048, 2)
        cp_wcopy(c, 1088, 2049, 32)
        cp_wcopy(c, 700000, 2081, 96)
        g33m_put32(c, 2177, n)
        cp_wcopy(c, 700104, 2181, n)
        cp_put(c, 376, 133 + n)
        return g33m_append(c, s)
    if kind == 4:
        if (flags & 16) != 0:
            if not g33m_failure_equal(c):
                return g33m_fail(c, 1, 9, 0)
            return g33m_replay(c, s)
        n = cp_get(c, 392)
        store_byte(c, 2048, 4)
        cp_wcopy(c, 1088, 2049, 32)
        cp_wcopy(c, 700000, 2081, n)
        cp_put(c, 376, 33 + n)
        return g33m_append(c, s)
    if kind == 5:
        if (flags & 32) != 0:
            return g33m_replay(c, s)
        store_byte(c, 2048, 5)
        cp_wcopy(c, 1088, 2049, 32)
        cp_wcopy(c, 700000, 2081, 32)
        cp_put(c, 376, 65)
        return g33m_append(c, s)
    return g33m_fault(c, 11)


def g33m_replay(c: mutbuf, s: mutbuf) -> u32:
    cp_wcopy(c, 3000, 2944, 40)
    g33m_capture_expected(c, s)
    cp_put(c, 80, 1)
    return g33m_load(c, s)


def g33m_append(c: mutbuf, s: mutbuf) -> u32:
    if cp_get(s, 40) == 18446744073709551615:
        return g33m_fail(c, 1, 1, 0)
    if cp_get(s, 40) >= cp_get(s, 56) * 12:
        return g33m_fail(c, 1, 17, 0)
    code: u32 = g33m_root_owned(c, s)
    if code != u32(0):
        return g33m_fault(c, 12)
    n = cp_get(c, 376)
    cp_put(c, 8192, 5)
    cp_put(c, 8200, cp_get(s, 40) + 1)
    cp_wcopy(c, 3264, 8208, 32)
    cp_put(c, 8240, n)
    cp_wcopy(c, 2048, 8248, n)
    return g33m_issue(c, 30, 32, 56 + n)


def g33m_after_apply(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g33m_fold_failure(c, s)
    cp_put(c, 8192, 2)
    return g33m_issue(c, 31, 32, 8)


def g33m_after_append_finish(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g33m_fold_failure(c, s)
    cp_wout(s, 40, c, 2944, 8)
    cp_wout(s, 64, c, 2952, 32)
    g33m_capture_expected(c, s)
    return g33m_insert(c, s)
