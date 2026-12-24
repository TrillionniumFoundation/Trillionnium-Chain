# V39 candidate: native verification call order and evidence binding.
# No Python function in this file is a production implementation.
# It is structured-HIA authoring input and has not been compiled or executed.

def g39v_start(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 396:
        return g39v_fault(c, 1)
    if tr_read(r, 0) != 5254633031:
        return g39v_fault(c, 2)
    if tr_read(r, 140) != 1:
        return g39v_fault(c, 3)
    fill(c, 0, 1048576, 0)
    cp_copy(r, 8, c, 1224, 32)
    cp_copy(r, 40, c, 1120, 100)
    cp_copy(r, 148, c, 1088, 32)
    cp_copy(r, 180, c, 1256, 80)
    cp_copy(r, 260, c, 720000, 80)
    cp_copy(r, 340, c, 710000, 56)
    if any_bits(cp_get(c, 1256) > 1, cp_get(c, 720000) > 1):
        return g39v_fault(c, 4)
    cp_put(c, 368, 0)
    n = g39v_literal(c, 13, 8192)
    return g39v_issue(c, 1, 7, n)


def g39v_after_begin(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 1)
    cp_put(c, 80, 0)
    return g39v_load(c, s)


def g39v_making(c: mutbuf, s: mutbuf) -> u32:
    cp_wout(s, 40, c, 3000, 8)
    cp_wout(s, 64, c, 3008, 32)
    if cp_get(c, 1256) == 1:
        code: u32 = g39v_fence_owned(c, s)
        if code == u32(1):
            return g39v_fail(c, 1, 38, 0)
        if code != u32(0):
            return g39v_fault(c, 5)
    if cp_get(c, 368) == 0:
        n = g39v_literal(c, 2, 8192)
        return g39v_issue(c, 46, 7, n)
    return g39v_lookup(c)


def g39v_initial_read_committed(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 0)
    return g39v_lookup(c)


def g39v_lookup(c: mutbuf) -> u32:
    cp_put(c, 8192, 4)
    cp_wcopy(c, 1088, 8200, 32)
    return g39v_issue(c, 20, 32, 40)


def g39v_after_lookup(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g39v_fold_failure(c, s)
    if cp_get(s, 599992) != 1:
        return g39v_fail(c, 1, 51, 0)
    cp_put(c, 8192, cp_get(s, 456))
    cp_put(c, 8200, 64 + (cp_get(s, 448) % 180) * 5800)
    cp_put(c, 8208, 5800)
    return g39v_issue(c, 45, 34, 24)


def g39v_after_record(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 5808:
        return g39v_fault(c, 6)
    if cp_get(c, 368) == 1:
        cp_copy(r, 8, c, 606000, 5800)
        return g39v_current_record(c, s)
    cp_copy(r, 8, c, 600000, 5800)
    cp_wcopy(c, 600032, 512, 569)
    if (byte(c, 600641) & 48) != 0:
        return g39v_fail(c, 1, 54, 0)
    return g39v_hash_start(c, 0)


def g39v_hash_start(c: mutbuf, purpose: u64) -> u32:
    selector = purpose
    if selector > 1:
        selector = 2
    cp_put(c, 710056, purpose)
    cp_put(c, 710064, 0)
    cp_put(c, 710072, cp_get(c, 710000 + selector * 8))
    cp_put(c, 710080, selector)
    code: u32 = g39v_hash_init_owned(c)
    if code != u32(0):
        return g39v_fault(c, 70)
    return g39v_issue(c, 51, 38, 0)


def g39v_hash_continue(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    return g39v_hash_more(c)


def g39v_hash_ready(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    return g39v_hash_finished(c)


def g39v_hash_more(c: mutbuf) -> u32:
    offset = cp_get(c, 710064)
    total = cp_get(c, 710072)
    if offset > total:
        return g39v_fault(c, 71)
    if offset == total:
        code: u32 = g39v_hash_final_owned(c)
        if code != u32(0):
            return g39v_fault(c, 72)
        return g39v_issue(c, 52, 38, 0)
    count = total - offset
    if count > 65536:
        count = 65536
    cp_put(c, 710088, count)
    cp_put(c, 8192, cp_get(c, 710080))
    cp_put(c, 8200, offset)
    cp_put(c, 8208, count)
    return g39v_issue(c, 50, 35, 24)


def g39v_after_evidence_page(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    count = cp_get(c, 710088)
    if length(r) != 24 + count:
        return g39v_fault(c, 73)
    if tr_read(r, 8) != cp_get(c, 710072):
        return g39v_fault(c, 74)
    if tr_read(r, 16) != count:
        return g39v_fault(c, 75)
    code: u32 = g39v_hash_update_owned(r, c)
    if code != u32(0):
        return g39v_fault(c, 76)
    cp_put(c, 710064, cp_get(c, 710064) + count)
    return g39v_hash_more(c)


def g39v_hash_finished(c: mutbuf) -> u32:
    purpose = cp_get(c, 710056)
    if purpose == 0:
        if not g39v_self_equal(c, 710096, 641, 32):
            return g39v_fail(c, 1, 8, 0)
        if cp_get(c, 710008) != 64:
            return g39v_fail(c, 1, 8, 0)
        return g39v_hash_start(c, 1)
    if purpose == 1:
        if not g39v_self_equal(c, 710096, 673, 32):
            return g39v_fail(c, 1, 8, 0)
        if cp_get(c, 710016) > cp_get(c, 1073):
            return g39v_fail(c, 1, 8, 0)
        if not g39v_nonzero(c, 710024, 32):
            return g39v_fail(c, 1, 8, 0)
        if (byte(c, 600641) & 8) != 0:
            return g39v_hash_start(c, 2)
        if (byte(c, 600641) & 4) == 0:
            return g39v_fail(c, 1, 13, 0)
        return g39v_issue(c, 60, 16, 0)
    if purpose == 2:
        if not g39v_self_equal(c, 710096, 601168, 32):
            return g39v_fail(c, 1, 53, 0)
        if not g39v_self_equal(c, 710024, 601200, 32):
            return g39v_fail(c, 1, 53, 0)
        return g39v_fast_replay(c)
    if purpose == 3:
        if not g39v_self_equal(c, 710096, 650000, 32):
            return g39v_fail(c, 1, 36, 0)
        if cp_get(c, 650296) != cp_get(c, 710016):
            return g39v_fail(c, 1, 36, 0)
        if not g39v_self_equal(c, 710024, 650240, 32):
            return g39v_fail(c, 1, 36, 0)
        cp_wcopy(c, 720000, 1256, 80)
        cp_put(c, 368, 1)
        n = g39v_literal(c, 1, 8192)
        return g39v_issue(c, 61, 7, n)
    return g39v_fault(c, 77)


def g39v_fast_replay(c: mutbuf) -> u32:
    cp_wcopy(c, 1088, 4096, 32)
    cp_wcopy(c, 3000, 4128, 40)
    cp_put(c, 4168, 0)
    cp_put(c, 24, 80)
    cp_put(c, 0, 997)
    cp_put(c, 8, 0)
    cp_put(c, 16, 0)
    return 0


def g39v_preverifier_clock(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 48:
        return g39v_fault(c, 78)
    cp_copy(r, 8, c, 1344, 40)
    reason = g39v_deadline(c)
    if reason != 0:
        return g39v_fail(c, 1, reason, 0)
    job_bytes = cp_get(c, 600648)
    if any_bits(job_bytes == 0, job_bytes > 512):
        return g39v_fault(c, 79)
    cp_wcopy(c, 512, 8192, 569)
    cp_wcopy(c, 953, 8761, 96)
    cp_put(c, 8857, job_bytes)
    cp_wcopy(c, 600656, 8865, job_bytes)
    return g39v_issue(c, 62, 36, 673 + job_bytes)


def g39v_after_verifier(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 312:
        return g39v_fault(c, 80)
    cp_copy(r, 8, c, 650000, 304)
    return g39v_hash_start(c, 3)


def g39v_write_started(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    cp_put(c, 88, 1)
    cp_put(c, 80, 0)
    return g39v_load(c, s)


def g39v_current_record(c: mutbuf, s: mutbuf) -> u32:
    if not g39v_self_equal(c, 600032, 606032, 569):
        return g39v_fail(c, 1, 55, 0)
    if (byte(c, 606641) & 4) == 0:
        return g39v_fail(c, 1, 55, 0)
    job_bytes = cp_get(c, 600648)
    if cp_get(c, 606648) != job_bytes:
        return g39v_fail(c, 1, 55, 0)
    if not g39v_self_equal(c, 600656, 606656, job_bytes):
        return g39v_fail(c, 1, 55, 0)
    if (byte(c, 606641) & 8) != 0:
        return g39v_verdict_replay(c, s)
    cp_wcopy(c, 606065, 700000, 64)
    cp_put(c, 700064, cp_get(c, 606601))
    cp_put(c, 700072, cp_get(c, 606465))
    return g39v_issue(c, 21, 16, 0)


def g39v_verdict_replay(c: mutbuf, s: mutbuf) -> u32:
    if not g39v_self_equal(c, 650000, 607168, 32):
        return g39v_fail(c, 1, 53, 0)
    if not g39v_self_equal(c, 650032, 641, 160):
        return g39v_fail(c, 1, 53, 0)
    if not g39v_self_equal(c, 650208, 833, 32):
        return g39v_fail(c, 1, 53, 0)
    if not g39v_self_equal(c, 650240, 607200, 64):
        return g39v_fail(c, 1, 53, 0)
    cp_put(c, 384, 53)
    cp_put(c, 392, 0)
    return g39v_verdict_strings(c)


def g39v_after_deadline(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) < 24:
        return g39v_fault(c, 12)
    if tr_read(r, 8) != 3:
        return g39v_fail(c, 1, 26, 0)
    if length(r) != 24:
        return g39v_fault(c, 12)
    cp_put(c, 1672, tr_read(r, 16))
    if not g39v_self_equal(c, 1600, 545, 64):
        return g39v_fail(c, 1, 24, 0)
    if cp_get(c, 1672) != cp_get(c, 945):
        return g39v_fail(c, 1, 24, 0)
    if cp_get(c, 1664) == 0:
        return g39v_fail(c, 1, 24, 0)
    if cp_get(c, 1568) >= cp_get(c, 1672):
        return g39v_fail(c, 1, 24, 0)
    if not g39v_self_equal(c, 1600, 700000, 80):
        return g39v_fail(c, 1, 25, 0)
    return g39v_apply_guards(c, s)


def g39v_apply_guards(c: mutbuf, s: mutbuf) -> u32:
    if not g39v_self_equal(c, 1408, 1120, 96):
        return g39v_fail(c, 1, 22, 0)
    if byte(s, 264) == 1:
        if cp_get(c, 1576) <= cp_get(s, 440):
            if not g39v_equal(c, 1408, s, 272, 176):
                return g39v_fail(c, 1, 43, 0)
    if (byte(c, 606641) & 1) == 0:
        return g39v_fail(c, 1, 51, 0)
    reason = g39v_deadline(c)
    if reason != 0:
        return g39v_fail(c, 1, reason, 0)
    if (byte(c, 606641) & 62) != 6:
        return g39v_fail(c, 1, 54, 0)
    if cp_get(c, 1568) >= cp_get(c, 945):
        return g39v_fail(c, 1, 54, 0)
    if not g39v_self_equal(c, 650032, 641, 160):
        return g39v_fail(c, 1, 11, 0)
    if not g39v_self_equal(c, 650208, 833, 32):
        return g39v_fail(c, 1, 11, 0)
    if not g39v_nonzero(c, 650240, 32):
        return g39v_fail(c, 1, 11, 0)
    index = 0
    while index < 4:
        if cp_get(c, 650272 + index * 8) > cp_get(c, 1049 + index * 8):
            return g39v_fail(c, 1, 11, 0)
        index = index + 1
    cp_put(c, 384, 11)
    cp_put(c, 392, 1)
    return g39v_verdict_strings(c)


def g39v_verdict_strings(c: mutbuf) -> u32:
    if any_bits(cp_get(c, 650192) != 37, cp_get(c, 650200) != 5):
        return g39v_fail(c, 1, cp_get(c, 384), 0)
    cp_put(c, 8192, 0)
    cp_put(c, 8200, 0)
    cp_put(c, 8208, 37)
    return g39v_issue(c, 63, 37, 24)


def g39v_after_profile(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 61:
        return g39v_fault(c, 81)
    if any_bits(tr_read(r, 8) != 37, tr_read(r, 16) != 37):
        return g39v_fault(c, 82)
    g39v_literal(c, 28, 901000)
    index = 0
    while index < 37:
        if byte(r, 24 + index) != byte(c, 901000 + index):
            return g39v_fail(c, 1, cp_get(c, 384), 0)
        index = index + 1
    cp_copy(r, 24, c, 651000, 37)
    cp_put(c, 8192, 1)
    cp_put(c, 8200, 0)
    cp_put(c, 8208, 5)
    return g39v_issue(c, 64, 37, 24)


def g39v_after_sdk(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if length(r) != 29:
        return g39v_fault(c, 83)
    if any_bits(tr_read(r, 8) != 5, tr_read(r, 16) != 5):
        return g39v_fault(c, 84)
    g39v_literal(c, 29, 901000)
    index = 0
    while index < 5:
        if byte(r, 24 + index) != byte(c, 901000 + index):
            return g39v_fail(c, 1, cp_get(c, 384), 0)
        index = index + 1
    cp_copy(r, 24, c, 651037, 5)
    if cp_get(c, 392) == 0:
        return g39v_replay(c, s)
    return g39v_make_event(c, s)


def g39v_make_event(c: mutbuf, s: mutbuf) -> u32:
    store_byte(c, 2048, 3)
    cp_wcopy(c, 1088, 2049, 32)
    cp_wcopy(c, 1408, 2081, 176)
    cp_wcopy(c, 1344, 2257, 40)
    cp_wcopy(c, 650000, 2297, 192)
    g39v_put32(c, 2489, 37)
    cp_wcopy(c, 651000, 2493, 37)
    g39v_put32(c, 2530, 5)
    cp_wcopy(c, 651037, 2534, 5)
    cp_wcopy(c, 650208, 2539, 96)
    cp_put(c, 376, 587)
    return g39v_append(c, s)


def g39v_replay(c: mutbuf, s: mutbuf) -> u32:
    cp_wcopy(c, 3000, 2944, 40)
    g39v_capture_expected(c, s)
    cp_put(c, 80, 1)
    return g39v_load(c, s)


def g39v_append(c: mutbuf, s: mutbuf) -> u32:
    if cp_get(s, 40) == 18446744073709551615:
        return g39v_fail(c, 1, 1, 0)
    if cp_get(s, 40) >= cp_get(s, 56) * 12:
        return g39v_fail(c, 1, 17, 0)
    code: u32 = g39v_root_owned(c, s)
    if code != u32(0):
        return g39v_fault(c, 14)
    cp_put(c, 8192, 5)
    cp_put(c, 8200, cp_get(s, 40) + 1)
    cp_wcopy(c, 3264, 8208, 32)
    cp_put(c, 8240, 587)
    cp_wcopy(c, 2048, 8248, 587)
    return g39v_issue(c, 30, 32, 643)


def g39v_after_apply(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g39v_fold_failure(c, s)
    cp_put(c, 8192, 2)
    return g39v_issue(c, 31, 32, 8)


def g39v_after_append_finish(r: readbuf, c: mutbuf, s: mutbuf) -> u32:
    if tr_read(r, 0) != 0:
        return g39v_fold_failure(c, s)
    cp_wout(s, 40, c, 2944, 8)
    cp_wout(s, 64, c, 2952, 32)
    g39v_capture_expected(c, s)
    return g39v_insert(c, s)
