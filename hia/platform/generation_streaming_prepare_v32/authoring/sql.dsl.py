def g32p_query(c: mutbuf, sql: u64, required: u64, count: u64, next_pc: u64, binding: u64, kind0: u64, kind1: u64, kind2: u64) -> u32:
    cp_put(c, 128, next_pc)
    cp_put(c, 136, binding)
    cp_put(c, 152, required)
    cp_put(c, 160, count)
    cp_put(c, 168, 0)
    cp_put(c, 176, 0)
    cp_put(c, 400, kind0)
    cp_put(c, 408, kind1)
    cp_put(c, 416, kind2)
    fill(c, 65536, 98304, 0)
    cp_put(c, 8192, 0)
    n = g32p_literal(c, sql, 8200)
    return g32p_issue(c, 100, 1, n + 8)


def g32p_query_prepared(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    binding = cp_get(c, 136)
    cp_put(c, 8192, 0)
    if binding != 0:
        cp_put(c, 8200, 1)
        cp_put(c, 8208, 4)
        n = g32p_literal(c, binding, 8216)
        return g32p_issue(c, 101, 2, n + 24)
    return g32p_issue(c, 102, 3, 8)


def g32p_query_bound(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 8192, 0)
    return g32p_issue(c, 102, 3, 8)


def g32p_query_started(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 8192, 0)
    action = 4
    if cp_get(c, 152) == 1:
        action = 11
    return g32p_issue(c, 103, action, 8)


def g32p_query_stepped(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 16:
        return g32p_fault(c, 20)
    have = tr_read(r, 8)
    if have > 1:
        return g32p_fault(c, 21)
    cp_put(c, 176, have)
    if have == 0:
        if cp_get(c, 152) == 1:
            return g32p_fault(c, 22)
        return g32p_query_drop(c)
    return g32p_query_column(c)


def g32p_query_column(c: mutbuf) -> u32:
    index = cp_get(c, 168)
    if index == cp_get(c, 160):
        return g32p_query_drop(c)
    if index >= 3:
        return g32p_fault(c, 23)
    kind = cp_get(c, 400 + index * 8)
    return g32p_column(c, 0, index, kind, 65536 + index * 32768, 16384, 1)


def g32p_query_drop(c: mutbuf) -> u32:
    cp_put(c, 8192, 0)
    return g32p_issue(c, 104, 8, 8)


def g32p_query_dropped(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    return g32p_load_continue(c, s)


def g32p_column(c: mutbuf, slot: u64, index: u64, kind: u64, target: u64, maximum: u64, continuation: u64) -> u32:
    cp_put(c, 216, continuation)
    cp_put(c, 248, target)
    cp_put(c, 264, maximum)
    cp_put(c, 8192, slot)
    cp_put(c, 8200, index)
    cp_put(c, 8208, kind)
    return g32p_issue(c, 201, 5, 24)


def g32p_column_meta(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 24:
        return g32p_fault(c, 24)
    present = tr_read(r, 8)
    n = tr_read(r, 16)
    if present > 1:
        return g32p_fault(c, 25)
    target = cp_get(c, 248)
    cp_put(c, target, present)
    cp_put(c, target + 8, n)
    if present == 0:
        if n != 0:
            return g32p_fault(c, 26)
        return g32p_column_done(c, s)
    if n == 0:
        return g32p_column_done(c, s)
    if n > cp_get(c, 264):
        return g32p_column_done(c, s)
    cp_put(c, 8192, 0)
    cp_put(c, 8200, n)
    return g32p_issue(c, 202, 10, 16)


def g32p_column_bytes(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) < 24:
        return g32p_fault(c, 27)
    target = cp_get(c, 248)
    n = cp_get(c, target + 8)
    if tr_read(r, 8) != n:
        return g32p_fault(c, 28)
    if tr_read(r, 16) != n:
        return g32p_fault(c, 29)
    if length(r) != n + 24:
        return g32p_fault(c, 30)
    cp_copy(r, 24, c, target + 16, n)
    return g32p_column_done(c, s)


def g32p_column_done(c: mutbuf, s: mutbuf) -> u32:
    continuation = cp_get(c, 216)
    if continuation == 1:
        cp_put(c, 168, cp_get(c, 168) + 1)
        return g32p_query_column(c)
    if continuation == 2:
        return g32p_row_sequence(c, s)
    if continuation == 3:
        return g32p_row_payload(c, s)
    if continuation == 4:
        return g32p_row_root(c, s)
    return g32p_fault(c, 31)


def g32p_load(c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 112, 0)
    return g32p_query(c, 4, 1, 1, 1, 0, 1, 0, 0)


def g32p_load_continue(c: mutbuf, s: mutbuf) -> u32:
    continuation = cp_get(c, 128)
    if continuation == 1:
        cp_put(c, 96, cp_get(c, 65552))
        return g32p_query(c, 5, 1, 1, 2, 0, 1, 0, 0)
    if continuation == 2:
        if any_bits(cp_get(c, 96) != 1347307314, cp_get(c, 65552) != 2):
            return g32p_fail(c, 1, 10, 0)
        return g32p_query(c, 6, 0, 1, 3, 15, 4, 0, 0)
    if continuation == 3:
        if cp_get(c, 176) == 0:
            return g32p_fail(c, 1, 48, 0)
        if not g32p_column_literal(c, 65536, 16):
            return g32p_fail(c, 1, 48, 0)
        return g32p_query(c, 6, 0, 1, 4, 17, 4, 0, 0)
    if continuation == 4:
        if cp_get(c, 176) == 0:
            return g32p_fail(c, 1, 48, 0)
        if not g32p_column_literal(c, 65536, 18):
            return g32p_fail(c, 1, 48, 0)
        return g32p_query(c, 7, 1, 1, 5, 0, 2, 0, 0)
    if continuation == 5:
        if cp_get(c, 65552) != 2:
            return g32p_fail(c, 1, 48, 0)
        return g32p_query(c, 8, 1, 1, 6, 0, 5, 0, 0)
    if continuation == 6:
        if any_bits(cp_get(c, 65536) != 1, cp_get(c, 65544) != 32):
            return g32p_fail(c, 1, 16, 0)
        if not g32p_self_equal(c, 65552, 1224, 32):
            return g32p_fail(c, 1, 16, 0)
        return g32p_query(c, 9, 1, 3, 7, 0, 5, 2, 5)
    if continuation == 7:
        if cp_get(c, 131072) == 0:
            return g32p_fail(c, 1, 19, 0)
        if any_bits(cp_get(c, 65536) != 1, cp_get(c, 65544) != 100):
            return g32p_fail(c, 1, 46, 0)
        if not g32p_self_equal(c, 65552, 1120, 100):
            return g32p_fail(c, 1, 46, 0)
        count = cp_get(c, 98320)
        maximum = g32p_get32(c, 1216)
        if count > maximum * 12:
            return g32p_fail(c, 1, 46, 0)
        if cp_get(c, 131080) != 32:
            return g32p_fault(c, 32)
        cp_put(c, 8192, 0)
        cp_wcopy(c, 1224, 8200, 32)
        cp_wcopy(c, 1120, 8232, 100)
        cp_put(c, 8332, count)
        cp_wcopy(c, 131088, 8340, 32)
        if cp_get(c, 80) == 0:
            cp_put(c, 8372, 0)
        else:
            cp_put(c, 8372, 23)
        return g32p_issue(c, 110, 32, 188)
    return g32p_fault(c, 33)


def g32p_scan_initialized(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g32p_fold_failure(c, s)
    if all_bits(cp_get(c, 80) != 0, cp_get(c, 2944) == 0):
        return g32p_state_equal(c, s, 1)
    return g32p_scan_open(c)


def g32p_scan_open(c: mutbuf) -> u32:
    cp_put(c, 8192, 1)
    n = g32p_literal(c, 10, 8200)
    return g32p_issue(c, 111, 1, n + 8)


def g32p_scan_prepared(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 8192, 1)
    return g32p_issue(c, 112, 3, 8)


def g32p_scan_next(c: mutbuf) -> u32:
    cp_put(c, 8192, 1)
    return g32p_issue(c, 113, 4, 8)


def g32p_scan_started(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    return g32p_scan_next(c)


def g32p_scan_stepped(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 16:
        return g32p_fault(c, 34)
    have = tr_read(r, 8)
    if have == 0:
        cp_put(c, 8192, 1)
        return g32p_issue(c, 115, 8, 8)
    if have != 1:
        return g32p_fault(c, 35)
    if cp_get(s, 40) >= cp_get(s, 48):
        return g32p_fail(c, 1, 20, 0)
    return g32p_column(c, 1, 0, 2, 65536, 8, 2)


def g32p_row_sequence(c: mutbuf, s: mutbuf) -> u32:
    if cp_get(c, 65552) != cp_get(s, 40) + 1:
        return g32p_fail(c, 1, 20, 0)
    cp_put(c, 3600, cp_get(c, 65552))
    return g32p_column(c, 1, 1, 5, 65536, 16384, 3)


def g32p_row_payload(c: mutbuf, s: mutbuf) -> u32:
    if cp_get(c, 65536) == 0:
        return g32p_fail(c, 1, 7, 0)
    n = cp_get(c, 65544)
    if n > 16384:
        return g32p_fault(c, 36)
    cp_put(c, 3608, n)
    cp_wcopy(c, 65552, 196608, n)
    return g32p_column(c, 1, 2, 5, 65536, 32, 4)


def g32p_row_root(c: mutbuf, s: mutbuf) -> u32:
    if cp_get(c, 65536) == 0:
        return g32p_fail(c, 1, 19, 0)
    if cp_get(c, 65544) != 32:
        return g32p_fault(c, 37)
    n = cp_get(c, 3608)
    cp_put(c, 8192, 1)
    cp_put(c, 8200, cp_get(c, 3600))
    cp_wcopy(c, 65552, 8208, 32)
    cp_put(c, 8240, n)
    cp_wcopy(c, 196608, 8248, n)
    return g32p_issue(c, 114, 32, 56 + n)


def g32p_scan_applied(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g32p_fold_failure(c, s)
    if cp_get(c, 80) != 0:
        if cp_get(s, 40) == cp_get(c, 2944):
            return g32p_state_equal(c, s, 0)
    return g32p_scan_next(c)


def g32p_scan_dropped(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 8192, 2)
    return g32p_issue(c, 116, 32, 8)


def g32p_scan_finished(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g32p_fold_failure(c, s)
    mode = cp_get(c, 80)
    if mode == 0:
        return g32p_making(c, s)
    if cp_get(c, 112) != 1:
        return g32p_fail(c, 1, 15, 0)
    g32p_literal(c, 2, 8192)
    if mode == 1:
        cp_put(c, 56, 1)
        return g32p_issue(c, 40, 7, 6)
    if mode == 2:
        return g32p_issue(c, 42, 7, 6)
    return g32p_fault(c, 38)
