def g44b_start(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 260:
        return g44b_fault(c, 1)
    if tr_read(r, 0) != 5170811207:
        return g44b_fault(c, 2)
    if tr_read(r, 140) != 9:
        return g44b_fault(c, 3)
    fill(c, 0, 1048576, 0)
    cp_copy(r, 8, c, 1224, 32)
    cp_copy(r, 40, c, 1120, 100)
    cp_copy(r, 148, c, 1088, 32)
    cp_copy(r, 180, c, 1256, 80)
    if cp_get(c, 1256) > 1:
        return g44b_fault(c, 4)
    n = g44b_literal(c, 13, 8192)
    return g44b_issue(c, 1, 7, n)


def g44b_after_begin(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 1)
    cp_put(c, 80, 0)
    return g44b_load(c, s)


def g44b_scan_initialized(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g44b_fold_failure(c, s)
    return g44b_scan_open(c)


def g44b_scan_applied(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g44b_fold_failure(c, s)
    return g44b_scan_next(c)


def g44b_scan_finished(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g44b_fold_failure(c, s)
    if cp_get(c, 1256) == 1:
        code: u32 = g44b_fence_owned(c, s)
        if code == u32(1):
            return g44b_fail(c, 1, 38, 0)
        if code != u32(0):
            return g44b_fault(c, 5)
    n = g44b_literal(c, 2, 8192)
    return g44b_issue(c, 40, 7, n)


def g44b_committed(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 0)
    cp_put(c, 8192, 4)
    cp_wcopy(c, 1088, 8200, 32)
    return g44b_issue(c, 20, 32, 40)


def g44b_after_record(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 5808:
        return g44b_fault(c, 10)
    cp_copy(r, 8, c, 600000, 5800)
    if not g44b_self_equal(c, 600000, 1088, 32):
        return g44b_fault(c, 11)
    flags = byte(c, 600641)
    if (flags & 1) != 1:
        return g44b_fault(c, 12)
    fill(c, 4096, 6221, 0)
    g44b_put32(c, 4096, 875840071)
    cp_wcopy(c, 1224, 4104, 32)
    cp_wout(s, 40, c, 4136, 8)
    cp_wout(s, 64, c, 4144, 32)
    cp_wcopy(c, 1088, 4176, 32)
    cp_wcopy(c, 600032, 4208, 569)
    position = 4777
    if (flags & 2) != 0:
        store_byte(c, position, 1)
    position = position + 1
    if (flags & 4) != 0:
        n = cp_get(c, 600648)
        if n > 512:
            return g44b_fault(c, 13)
        store_byte(c, position, 1)
        cp_wcopy(c, 600473, position + 1, 96)
        g44b_put32(c, position + 97, n)
        cp_wcopy(c, 600656, position + 101, n)
        position = position + 101 + n
    else:
        position = position + 1
    if (flags & 8) != 0:
        store_byte(c, position, 1)
        cp_wcopy(c, 601168, position + 1, 32)
        cp_wcopy(c, 600161, position + 33, 160)
        position = position + 193
        n = g44b_literal(c, 28, position + 4)
        g44b_put32(c, position, n)
        position = position + 4 + n
        n = g44b_literal(c, 29, position + 4)
        g44b_put32(c, position, n)
        position = position + 4 + n
        cp_wcopy(c, 600353, position, 32)
        cp_wcopy(c, 601200, position + 32, 32)
        cp_wcopy(c, 601232, position + 64, 32)
        position = position + 96
    else:
        position = position + 1
    if (flags & 16) != 0:
        measured = byte(c, 601297)
        if measured > 1:
            return g44b_fault(c, 14)
        n = 34 + measured * 32
        store_byte(c, position, 1)
        cp_wcopy(c, 601264, position + 1, n)
        position = position + 1 + n
    else:
        position = position + 1
    if (flags & 32) != 0:
        store_byte(c, position, 1)
        cp_wcopy(c, 601336, position + 1, 32)
        position = position + 33
    else:
        position = position + 1
    if (flags & 64) != 0:
        n = cp_get(c, 601368)
        if n > 4096:
            return g44b_fault(c, 15)
        store_byte(c, position, 1)
        cp_wcopy(c, 600609, position + 1, 32)
        g44b_put32(c, position + 33, n)
        cp_wcopy(c, 601376, position + 37, n)
        position = position + 37 + n
    else:
        position = position + 1
    if (flags & 128) != 0:
        store_byte(c, position, 1)
        cp_wcopy(c, 605472, position + 1, 321)
        position = position + 322
    else:
        position = position + 1
    charge = 600569
    if (flags & 8) != 0:
        charge = 601232
    else:
        if (flags & 16) != 0:
            if byte(c, 601297) == 1:
                charge = 601298
    cp_wcopy(c, charge, position, 32)
    position = position + 32
    n = position - 4208
    if any_bits(n < 608, n > 6109):
        return g44b_fault(c, 16)
    g44b_put32(c, 4100, n)
    cp_put(c, 24, n + 112)
    cp_put(c, 0, 997)
    cp_put(c, 8, 0)
    cp_put(c, 16, 0)
    return 0
