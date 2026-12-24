def g32p_nonzero(c: mutbuf, at: u64, n: u64) -> bool:
    i = 0
    while i < n:
        if byte(c, at + i) != 0:
            return True
        i = i + 1
    return False


def g32p_equal(a: mutbuf, x: u64, b: mutbuf, y: u64, n: u64) -> bool:
    i = 0
    while i < n:
        if byte(a, x + i) != byte(b, y + i):
            return False
        i = i + 1
    return True


def g32p_self_equal(c: mutbuf, x: u64, y: u64, n: u64) -> bool:
    i = 0
    while i < n:
        if byte(c, x + i) != byte(c, y + i):
            return False
        i = i + 1
    return True


def g32p_statement(c: mutbuf) -> bool:
    if byte(c, 512) != 0:
        return False
    if cp_get(c, 929) >= cp_get(c, 937):
        return False
    if cp_get(c, 945) == 0:
        return False
    if not g32p_nonzero(c, 897, 32):
        return False
    if not g32p_nonzero(c, 865, 32):
        return False
    if not g32p_nonzero(c, 985, 32):
        return False
    if not g32p_nonzero(c, 1017, 32):
        return False
    return g32p_nonzero(c, 1049, 32)


def g32p_deadline(c: mutbuf) -> u64:
    if not g32p_self_equal(c, 897, 1344, 32):
        return 4
    now = cp_get(c, 1376)
    if now < cp_get(c, 929):
        return 30
    if now >= cp_get(c, 937):
        return 30
    return 0


def g32p_issue(c: mutbuf, pc: u64, action: u64, size: u64) -> u32:
    cp_put(c, 0, pc)
    cp_put(c, 8, action)
    cp_put(c, 16, size)
    return 198


def g32p_fault(c: mutbuf, detail: u64) -> u32:
    cp_put(c, 64, detail)
    cp_put(c, 0, 999)
    return 199


def g32p_start(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 789:
        return g32p_fault(c, 1)
    if tr_read(r, 0) != 5137191751:
        return g32p_fault(c, 2)
    fill(c, 0, 1048576, 0)
    cp_copy(r, 8, c, 1224, 32)
    cp_copy(r, 40, c, 1120, 100)
    cp_copy(r, 140, c, 512, 569)
    cp_copy(r, 709, c, 1256, 80)
    if cp_get(c, 1256) > 1:
        return g32p_fault(c, 3)
    if not g32p_statement(c):
        return g32p_fail(c, 1, 44, 0)
    code: u32 = g32p_identity_owned(c)
    if code != u32(0):
        return g32p_fault(c, 4)
    g32p_literal(c, 1, 8192)
    return g32p_issue(c, 1, 7, 15)


def g32p_after_begin(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 1)
    cp_put(c, 80, 0)
    return g32p_load(c, s)


def g32p_making(c: mutbuf, s: mutbuf) -> u32:
    cp_wout(s, 40, c, 3000, 8)
    cp_wout(s, 64, c, 3008, 32)
    if cp_get(c, 1256) == 1:
        code: u32 = g32p_fence_owned(c, s)
        if code == u32(1):
            return g32p_fail(c, 1, 38, 0)
        if code != u32(0):
            return g32p_fault(c, 5)
    cp_put(c, 8192, 4)
    cp_wcopy(c, 1088, 8200, 32)
    return g32p_issue(c, 20, 32, 40)


def g32p_after_lookup(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g32p_fold_failure(c, s)
    if cp_get(s, 599992) == 1:
        if not g32p_equal(c, 512, s, 600032, 569):
            return g32p_fail(c, 1, 45, 0)
        cp_put(c, 120, 0)
        return g32p_claim(c)
    cp_put(c, 120, 1)
    return g32p_issue(c, 21, 16, 0)


def g32p_after_clock(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 48:
        return g32p_fault(c, 6)
    cp_copy(r, 8, c, 1344, 40)
    reason = g32p_deadline(c)
    if reason != 0:
        return g32p_fail(c, 1, reason, 0)
    store_byte(c, 8192, 2)
    cp_wcopy(c, 513, 8193, 32)
    return g32p_issue(c, 22, 17, 33)


def g32p_after_funding(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 225:
        return g32p_fault(c, 7)
    cp_copy(r, 8, c, 1408, 176)
    cp_copy(r, 184, c, 1680, 33)
    if byte(c, 1680) != 2:
        return g32p_fail(c, 1, 27, 0)
    if not g32p_self_equal(c, 1681, 513, 32):
        return g32p_fail(c, 1, 27, 0)
    present = tr_read(r, 217)
    if present == 0:
        return g32p_fail(c, 1, 29, 0)
    if present != 1:
        return g32p_fault(c, 8)
    return g32p_field(c, 23, 20)


def g32p_field(c: mutbuf, pc: u64, name: u64) -> u32:
    n = g32p_literal(c, name, 8192)
    return g32p_issue(c, pc, 20, n)


def g32p_after_status(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) < 24:
        return g32p_fault(c, 9)
    kind = tr_read(r, 8)
    n = tr_read(r, 16)
    receipt: bool = False
    reserved: bool = False
    if kind == 2:
        if n == 7:
            receipt = g32p_read_literal(r, 24, 26)
        if n == 8:
            reserved = g32p_read_literal(r, 24, 27)
    if not any_bits(receipt, reserved):
        return g32p_fail(c, 1, 28, 0)
    if receipt:
        cp_put(c, 1760, 1)
    else:
        cp_put(c, 1760, 0)
    return g32p_field(c, 24, 21)


def g32p_hex(r: readbuf, c: mutbuf, into: u64) -> bool:
    if length(r) != 88:
        return False
    if tr_read(r, 8) != 2:
        return False
    if tr_read(r, 16) != 64:
        return False
    i = 0
    value = 0
    while i < 64:
        ch = byte(r, 24 + i)
        if all_bits(ch >= 48, ch <= 57):
            nibble = ch - 48
        else:
            if not all_bits(ch >= 97, ch <= 102):
                return False
            nibble = ch - 87
        value = (value << 4) | nibble
        if i % 2 == 1:
            store_byte(c, into + i // 2, value & 255)
        i = i + 1
    return True


def g32p_after_output(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if cp_get(c, 1760) == 1:
        if not g32p_hex(r, c, 1776):
            return g32p_fail(c, 1, 26, 0)
        if not g32p_self_equal(c, 1776, 1088, 32):
            return g32p_fail(c, 1, 23, 0)
    else:
        if length(r) < 24:
            return g32p_fault(c, 10)
        if tr_read(r, 8) != 1:
            return g32p_fail(c, 1, 23, 0)
    return g32p_field(c, 25, 22)


def g32p_after_owner(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if not g32p_hex(r, c, 1600):
        return g32p_fail(c, 1, 26, 0)
    return g32p_field(c, 26, 23)


def g32p_after_provider(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if not g32p_hex(r, c, 1632):
        return g32p_fail(c, 1, 26, 0)
    return g32p_field(c, 27, 24)


def g32p_after_remaining(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) < 24:
        return g32p_fault(c, 11)
    if tr_read(r, 8) != 3:
        return g32p_fail(c, 1, 26, 0)
    if length(r) != 24:
        return g32p_fault(c, 11)
    cp_put(c, 1664, tr_read(r, 16))
    return g32p_field(c, 28, 25)


def g32p_after_deadline(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) < 24:
        return g32p_fault(c, 12)
    if tr_read(r, 8) != 3:
        return g32p_fail(c, 1, 26, 0)
    if length(r) != 24:
        return g32p_fault(c, 12)
    cp_put(c, 1672, tr_read(r, 16))
    if not g32p_self_equal(c, 1600, 545, 64):
        return g32p_fail(c, 1, 24, 0)
    if cp_get(c, 1672) != cp_get(c, 945):
        return g32p_fail(c, 1, 24, 0)
    if cp_get(c, 1664) == 0:
        return g32p_fail(c, 1, 24, 0)
    if cp_get(c, 1568) >= cp_get(c, 1672):
        return g32p_fail(c, 1, 24, 0)
    if not g32p_self_equal(c, 1408, 1120, 96):
        return g32p_fail(c, 1, 22, 0)
    if byte(s, 264) == 1:
        if cp_get(c, 1576) <= cp_get(s, 440):
            if not g32p_equal(c, 1408, s, 272, 176):
                return g32p_fail(c, 1, 43, 0)
    count = cp_get(s, 24)
    if count >= cp_get(s, 56):
        return g32p_fail(c, 1, 49, 0)
    i = 0
    while i < count:
        if g32p_equal(c, 513, s, 4128 + i * 64, 32):
            return g32p_fail(c, 1, 49, 0)
        if g32p_equal(c, 1088, s, 4096 + i * 64, 32):
            return g32p_fail(c, 1, 49, 0)
        i = i + 1
    store_byte(c, 2048, 0)
    cp_wcopy(c, 1408, 2049, 176)
    cp_wcopy(c, 1344, 2225, 40)
    cp_wcopy(c, 512, 2265, 569)
    cp_wcopy(c, 1600, 2834, 80)
    return g32p_claim(c)


def g32p_claim(c: mutbuf) -> u32:
    cp_wcopy(c, 512, 8192, 569)
    cp_wcopy(c, 1224, 8761, 32)
    return g32p_issue(c, 29, 18, 601)


def g32p_after_claim(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 8:
        return g32p_fault(c, 13)
    if cp_get(c, 120) == 0:
        cp_wcopy(c, 3000, 2944, 40)
        g32p_capture_expected(c, s)
        cp_put(c, 80, 1)
        return g32p_load(c, s)
    if cp_get(s, 40) == 18446744073709551615:
        return g32p_fail(c, 1, 1, 0)
    if cp_get(s, 40) >= cp_get(s, 56) * 12:
        return g32p_fail(c, 1, 17, 0)
    code: u32 = g32p_root_owned(c, s)
    if code != u32(0):
        return g32p_fault(c, 14)
    cp_put(c, 8192, 5)
    cp_put(c, 8200, cp_get(s, 40) + 1)
    cp_wcopy(c, 3264, 8208, 32)
    cp_put(c, 8240, 866)
    cp_wcopy(c, 2048, 8248, 866)
    return g32p_issue(c, 30, 32, 922)


def g32p_after_apply(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g32p_fold_failure(c, s)
    cp_put(c, 8192, 2)
    return g32p_issue(c, 31, 32, 8)


def g32p_after_append_finish(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g32p_fold_failure(c, s)
    cp_wout(s, 40, c, 2944, 8)
    cp_wout(s, 64, c, 2952, 32)
    g32p_capture_expected(c, s)
    return g32p_insert(c, s)
