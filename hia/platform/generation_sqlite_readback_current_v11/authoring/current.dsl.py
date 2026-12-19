def f0(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    if length(s) != 65536:
        return 102
    if length(w) < 133120:
        return 102
    if cp_get(s, 48) == 0:
        return gc11_init(r, s)
    if length(r) == 12:
        if gev2_read_u32(r, usize(0)) == 826622791:
            return gc11_fail(s, u32(107))
    phase = cp_get(s, 0)
    if phase == 0:
        return gc11_begin(r, s)
    if phase == 1:
        return gc11_snapshot(r, s, w)
    if phase == 2:
        return gc11_witness(r, s)
    if phase == 3:
        return gc11_snapshot(r, s, w)
    return gc11_fail(s, u32(107))

def gc11_init(r: readbuf, s: mutbuf) -> u32:
    n = length(r)
    if n < 237:
        return 100
    if n > 748:
        return 100
    if gev2_read_u32(r, usize(0)) != 827212615:
        return 100
    path = gev2_read_u32(r, usize(168))
    limit = gev2_read_u32(r, usize(132))
    if path == 0:
        return 100
    if path > 512:
        return 100
    if n != 236 + path:
        return 100
    if limit == 0:
        return 100
    if limit > 4096:
        return 100
    i = 136
    while i < 168:
        if byte(r, i) != 0:
            return 100
        i = i + 1
    i = 236
    while i < n:
        if byte(r, i) == 0:
            return 100
        i = i + 1
    cp_copy(r, 0, s, 512, n)
    cp_copy(r, 4, s, 4096, 32)
    cp_copy(r, 236, s, 4128, path)
    cp_put(s, 56, 32 + path)
    cp_put(s, 48, 1)
    return gc11_finish(s, u32(0), 0)

def gc11_begin(r: readbuf, s: mutbuf) -> u32:
    if cp_get(s, 40) != 0:
        return gc11_finish(s, u32(109), 0)
    if length(r) != 36:
        return gc11_finish(s, u32(100), 0)
    if gev2_read_u32(r, usize(0)) != 827409223:
        return gc11_finish(s, u32(100), 0)
    cp_copy(r, 4, s, 648, 32)
    fill(s, 64, 208, 0)
    fill(s, 8192, 6221, 0)
    cp_put(s, 0, 1)
    cp_put(s, 8, 1)
    cp_put(s, 16, cp_get(s, 56))
    cp_put(s, 24, 0)
    cp_put(s, 32, 198)
    return 198

def gc11_snapshot(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    if length(r) != 1048576:
        return gc11_fail(s, u32(100))
    status = tr_read(r, 248)
    if status != 0:
        if status == 102:
            return gc11_fail(s, u32(102))
        return gc11_fail(s, u32(107))
    if tr_read(r, 0) != 23:
        return gc11_fail(s, u32(100))
    if tr_read(r, 8) != 3:
        return gc11_fail(s, u32(100))
    n = tr_read(r, 24)
    if n < 172:
        return gc11_fail(s, u32(100))
    if n > 1044480:
        return gc11_fail(s, u32(100))
    return gc11_compute(r, s, w, n)

def gc11_pack(r: readbuf, s: mutbuf, frame: mutbuf, n: u64) -> u64:
    gc11_write32(frame, 0, 944853575)
    cp_wout(s, 516, frame, 4, 164)
    gc11_write32(frame, 168, n)
    cp_copy(r, 4096, frame, 172, n)
    return n + 172

def gc11_after_point(point: readbuf, s: mutbuf, code: u32) -> u32:
    if code != u32(0):
        return gc11_fail(s, code)
    if not gpo_equal(point, 72, s, 684, 64):
        return gc11_fail(s, u32(113))
    phase = cp_get(s, 0)
    if phase == 1:
        cp_copy(point, 0, s, 64, 72)
        cp_copy(point, 72, s, 208, 64)
        cp_put(s, 0, 2)
        cp_put(s, 8, 2)
        cp_put(s, 16, 0)
        cp_put(s, 24, 0)
        return 198
    if phase != 3:
        return gc11_fail(s, u32(107))
    cp_copy(point, 0, s, 136, 72)
    if not gpo_equal(point, 0, s, 64, 72):
        return gc11_fail(s, u32(112))
    return 200

def gc11_witness(r: readbuf, s: mutbuf) -> u32:
    n = length(r)
    if n < 8:
        return gc11_fail(s, u32(110))
    if tr_read(r, 0) != 0:
        return gc11_fail(s, u32(110))
    if n != 80:
        return gc11_fail(s, u32(110))
    if not gpo_equal(r, 8, s, 64, 72):
        return gc11_fail(s, u32(111))
    cp_put(s, 0, 3)
    cp_put(s, 8, 1)
    cp_put(s, 16, cp_get(s, 56))
    cp_put(s, 24, 0)
    return 198

def gc11_candidate(p: readbuf, s: mutbuf, code: u32) -> u32:
    if code == u32(198):
        return code
    if code != u32(0):
        return gc11_fail(s, code)
    if length(p) != 6221:
        return gc11_fail(s, u32(107))
    if gev2_read_u32(p, usize(0)) != 943870535:
        return gc11_fail(s, u32(107))
    body = gev2_read_u32(p, usize(4))
    if body < 608:
        return gc11_fail(s, u32(107))
    if body > 6109:
        return gc11_fail(s, u32(107))
    if not gpo_equal(p, 8, s, 516, 32):
        return gc11_fail(s, u32(107))
    if not gpo_equal(p, 80, s, 648, 32):
        return gc11_fail(s, u32(107))
    cp_copy(p, 0, s, 8192, body + 112)
    return gc11_finish(s, u32(0), body + 112)

def gc11_fail(s: mutbuf, code: u32) -> u32:
    phase = cp_get(s, 0)
    if phase == 1:
        cp_put(s, 40, 1)
    if phase == 2:
        cp_put(s, 40, 1)
    return gc11_finish(s, code, 0)

def gc11_finish(s: mutbuf, code: u32, n: u64) -> u32:
    cp_put(s, 0, 0)
    cp_put(s, 8, 0)
    cp_put(s, 16, 0)
    cp_put(s, 24, n)
    cp_put(s, 32, u64(code))
    return code

def gc11_clear(s: mutbuf) -> u64:
    fill(s, 0, length(s), 0)
    return 0

def gc11_checkpoint_publish(r: readbuf, o: mutbuf, w: mutbuf) -> u32:
    cp_wout(w, 131168, o, 72, 64)
    gc11_move_context(w)
    generation_recovery_checkpoint_prefix(w)
    cp_copy(r, 312, w, 120, 32)
    sequence = tr_read(r, 304) + 1
    at = 119
    while at >= 112:
        store_byte(w, at, sequence)
        sequence = sequence >> 8
        at = at - 1
    code: u32 = sha512_arena(w, usize(152))
    if code != u32(64):
        return 103
    cp_wout(w, 112, o, 0, 8)
    cp_wout(w, 131168, o, 8, 64)
    return 0
