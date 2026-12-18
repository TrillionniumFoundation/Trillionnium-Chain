def g45c_start(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 148:
        return g45c_fault(c, 1)
    if tr_read(r, 0) != 5187584839:
        return g45c_fault(c, 2)
    if tr_read(r, 140) != 10:
        return g45c_fault(c, 3)
    fill(c, 0, 1048576, 0)
    cp_copy(r, 8, c, 1224, 32)
    cp_copy(r, 40, c, 1120, 100)
    n = g45c_literal(c, 13, 8192)
    return g45c_issue(c, 1, 7, n)


def g45c_after_begin(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 1)
    cp_put(c, 80, 0)
    return g45c_load(c, s)


def g45c_scan_initialized(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g45c_fold_failure(c, s)
    return g45c_scan_open(c)


def g45c_scan_applied(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g45c_fold_failure(c, s)
    return g45c_scan_next(c)


def g45c_scan_finished(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g45c_fold_failure(c, s)
    code: u32 = g45c_checkpoint_owned(c, s)
    if code != u32(0):
        return g45c_fault(c, 5)
    n = g45c_literal(c, 2, 8192)
    return g45c_issue(c, 40, 7, n)


def g45c_checkpoint(c: mutbuf, s: mutbuf, w: mutbuf) -> u32:
    count = cp_get(s, 40)
    if count == 18446744073709551615:
        return 199
    sequence = count + 1
    generation_recovery_checkpoint_prefix(w)
    cp_wout(c, 3200, w, 48, 64)
    i = 0
    while i < 8:
        store_byte(w, 119 - i, (sequence >> (8 * i)) & 255)
        i = i + 1
    cp_wout(s, 64, w, 120, 32)
    code: u32 = sha512_arena(w, usize(152))
    if code != u32(64):
        return 199
    cp_put(c, 3300, sequence)
    cp_wout(w, 131168, c, 3308, 64)
    return 0


def g45c_committed(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 0)
    cp_wcopy(c, 3300, 4096, 72)
    cp_put(c, 24, 72)
    cp_put(c, 0, 997)
    cp_put(c, 8, 0)
    cp_put(c, 16, 0)
    return 0
