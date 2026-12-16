def g32p_insert(c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 312, 0)
    cp_put(c, 8192, 2)
    n = g32p_literal(c, 11, 8200)
    return g32p_issue(c, 300, 1, n + 8)


def g32p_write_prepared(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 320, 1)
    return g32p_write_bind(c)


def g32p_write_bind(c: mutbuf) -> u32:
    kind = cp_get(c, 312)
    index = cp_get(c, 320)
    cp_put(c, 8192, 2)
    cp_put(c, 8200, index)
    if index == 1:
        cp_put(c, 8208, 2)
        cp_put(c, 8216, cp_get(c, 2944))
        return g32p_issue(c, 301, 2, 32)
    if kind == 0:
        cp_put(c, 8208, 3)
        if index == 2:
            cp_wcopy(c, 2048, 8216, 866)
            return g32p_issue(c, 301, 2, 890)
        if index == 3:
            cp_wcopy(c, 2952, 8216, 32)
            return g32p_issue(c, 301, 2, 56)
        return g32p_fault(c, 40)
    if kind == 1:
        if index == 2:
            cp_put(c, 8208, 3)
            cp_wcopy(c, 2952, 8216, 32)
            return g32p_issue(c, 301, 2, 56)
        if index == 3:
            cp_put(c, 8208, 2)
            cp_put(c, 8216, cp_get(c, 3000))
            return g32p_issue(c, 301, 2, 32)
        if index == 4:
            cp_put(c, 8208, 3)
            cp_wcopy(c, 3008, 8216, 32)
            return g32p_issue(c, 301, 2, 56)
    return g32p_fault(c, 41)


def g32p_write_bound(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    count = 3 + cp_get(c, 312)
    index = cp_get(c, 320)
    if index < count:
        cp_put(c, 320, index + 1)
        return g32p_write_bind(c)
    cp_put(c, 8192, 2)
    return g32p_issue(c, 302, 6, 8)


def g32p_write_executed(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 16:
        return g32p_fault(c, 42)
    if tr_read(r, 8) != 1:
        return g32p_fail(c, 1, 21, 0)
    cp_put(c, 8192, 2)
    return g32p_issue(c, 303, 8, 8)


def g32p_write_dropped(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if cp_get(c, 312) == 0:
        cp_put(c, 312, 1)
        cp_put(c, 8192, 2)
        n = g32p_literal(c, 12, 8200)
        return g32p_issue(c, 300, 1, n + 8)
    cp_put(c, 80, 1)
    return g32p_load(c, s)


def g32p_committed(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 56, 2)
    cp_put(c, 88, 0)
    cp_wcopy(c, 2944, 8192, 40)
    return g32p_issue(c, 43, 33, 40)


def g32p_commit_observed(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 80, 2)
    n = g32p_literal(c, 13, 8192)
    return g32p_issue(c, 41, 7, n)


def g32p_read_started(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 1)
    return g32p_load(c, s)


def g32p_read_committed(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 0)
    cp_wcopy(c, 1088, 4096, 32)
    cp_wcopy(c, 2944, 4128, 40)
    cp_put(c, 24, 72)
    cp_put(c, 0, 997)
    cp_put(c, 8, 0)
    cp_put(c, 16, 0)
    return 0


def g32p_fail(c: mutbuf, kind: u64, detail: u64, token: u64) -> u32:
    if cp_get(c, 32) == 0:
        cp_put(c, 32, kind)
        cp_put(c, 40, detail)
        cp_put(c, 48, token)
    return g32p_issue(c, 899, 13, 0)


def g32p_cleanup_started(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 8:
        return g32p_fault(c, 46)
    if tr_read(r, 0) != 0:
        return g32p_fault(c, 47)
    cp_put(c, 336, 0)
    cp_put(c, 8192, 0)
    return g32p_issue(c, 900, 8, 8)


def g32p_cleanup_dropped(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    index = cp_get(c, 336) + 1
    cp_put(c, 336, index)
    if index < 4:
        cp_put(c, 8192, index)
        return g32p_issue(c, 900, 8, 8)
    return g32p_issue(c, 901, 9, 0)


def g32p_cleanup_state(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 16:
        return g32p_fault(c, 43)
    if tr_read(r, 0) != 0:
        return g32p_fault(c, 44)
    auto = tr_read(r, 8)
    if auto > 1:
        return g32p_fault(c, 45)
    if all_bits(auto == 0, cp_get(c, 88) == 1):
        n = g32p_literal(c, 3, 8192)
        return g32p_issue(c, 902, 7, n)
    return g32p_publish_error(c)


def g32p_cleanup_rolled_back(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 0)
    return g32p_publish_error(c)


def g32p_publish_error(c: mutbuf) -> u32:
    fill(c, 4200, 64, 0)
    g32p_put32(c, 4200, 842220871)
    g32p_put32(c, 4204, 1)
    g32p_put32(c, 4208, cp_get(c, 32))
    g32p_put32(c, 4212, cp_get(c, 40))
    cp_put(c, 4216, cp_get(c, 48))
    g32p_put32(c, 4248, cp_get(c, 56))
    cp_put(c, 0, 998)
    cp_put(c, 8, 0)
    cp_put(c, 16, 0)
    return 1


def g32p_fold_failure(c: mutbuf, s: mutbuf) -> u32:
    if cp_get(s, 8) == 1:
        return g32p_fail(c, 1, cp_get(s, 16), 0)
    if cp_get(s, 8) == 4:
        cp_wout(s, 600808, c, 8192, 24)
        return g32p_issue(c, 44, 12, 24)
    return g32p_fault(c, 10000 + cp_get(s, 552))


def g32p_codec_factory(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    return g32p_fault(c, 48)


def g32p_get32(c: mutbuf, at: u64) -> u64:
    i = 0
    value = 0
    while i < 4:
        value = value | (byte(c, at + i) << (8 * i))
        i = i + 1
    return value


def g32p_put32(c: mutbuf, at: u64, value: u64) -> u64:
    i = 0
    while i < 4:
        store_byte(c, at + i, (value >> (8 * i)) & 255)
        i = i + 1
    return 0


def g32p_checkpoint(c: mutbuf, s: mutbuf, w: mutbuf) -> u32:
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
    if sequence != cp_get(c, 1264):
        return 1
    if not g32p_equal(c, 1272, w, 131168, 64):
        return 1
    return 0


def g32p_pack_root(c: mutbuf, s: mutbuf, frame: mutbuf) -> u32:
    fill(frame, 0, 986, 0)
    cp_wout(c, 1224, frame, 0, 32)
    cp_wout(s, 64, frame, 32, 32)
    count = cp_get(s, 40)
    cp_put(frame, 64, count + 1)
    cp_put(frame, 72, count)
    cp_put(frame, 80, count + 1)
    cp_wout(c, 2048, frame, 120, 866)
    return 0
