def f0(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    if length(s) != 327680:
        return 102
    if length(w) != 1048576:
        return 102
    phase = cp_get(s, 300000)
    if phase == 0:
        return g12_start(r, s)
    if phase == 1:
        return g12_snapshot(r, s, w)
    if phase == 2:
        if length(r) < 8:
            return g12_finish(s, u32(107), 0)
        if length(r) > 1045240:
            return g12_finish(s, u32(107), 0)
        code: u32 = gp12_make(r, s, w)
        return g12_made(s, code)
    if phase == 3:
        return g12_appended(r, s)
    if phase == 4:
        return g12_replay_scan(r, s, w)
    if phase == 5:
        return g12_committed(r, s)
    if phase == 6:
        return g12_closed(r, s, w)
    return g12_finish(s, u32(107), 0)

def g12_start(r: readbuf, s: mutbuf) -> u32:
    n = length(r)
    if n < 757:
        return g12_finish(s, u32(100), 0)
    if n > 1268:
        return g12_finish(s, u32(100), 0)
    if gev2_read_u32(r, usize(0)) != 842092615:
        return g12_finish(s, u32(100), 0)
    if gev2_read_u32(r, usize(4)) != 1:
        return g12_finish(s, u32(100), 0)
    if gev2_read_u32(r, usize(140)) != 0:
        return g12_finish(s, u32(100), 0)
    path = gev2_read_u32(r, usize(752))
    if path == 0:
        return g12_finish(s, u32(100), 0)
    if path > 512:
        return g12_finish(s, u32(100), 0)
    if n != 756 + path:
        return g12_finish(s, u32(100), 0)
    i = 756
    while i < n:
        if byte(r, i) == 0:
            return g12_finish(s, u32(100), 0)
        i = i + 1
    cp_copy(r, 0, s, 300256, n)
    cp_copy(r, 8, s, 302080, 32)
    cp_copy(r, 756, s, 302112, path)
    cp_wcopy(s, 302080, 303104, 32 + path)
    cp_put(s, 300232, 32 + path)
    cp_put(s, 300048, 0)
    return g12_issue(s, 1, 1, 32 + path)

def g12_held(r: readbuf, s: mutbuf) -> bool:
    if length(r) != 1048576:
        return False
    if tr_read(r, 248) != 0:
        return False
    if tr_read(r, 0) != 24:
        return False
    if tr_read(r, 8) != 0:
        return False
    if tr_read(r, 16) != 0:
        return False
    if tr_read(r, 32) == 0:
        return False
    if tr_read(r, 40) != 0:
        return False
    if tr_read(r, 224) != 0:
        return False
    n = tr_read(r, 24)
    if n < 172:
        return False
    if n > 1044480:
        return False
    if not gpo_equal(r, 4096, s, 300264, 132):
        return False
    return True

def g12_snapshot(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    if not g12_held(r, s):
        return g12_finish(s, u32(100), 0)
    n = tr_read(r, 24)
    cp_put(s, 300064, n)
    cp_put(s, 300072, tr_read(r, 32))
    cp_copy(r, 4228, s, 300080, 40)
    cp_copy(r, 4096, w, 4096, n)
    return g12_make_initial(r, s, w, n)

def g12_make_pack(r: readbuf, s: mutbuf, frame: mutbuf, n: u64) -> u64:
    g12_write32(frame, 0, 808538183)
    g12_write32(frame, 4, 1)
    cp_wout(s, 300264, frame, 8, 744)
    cp_put(frame, 752, n)
    cp_copy(r, 4096, frame, 760, n)
    return n + 760

def g12_made(s: mutbuf, code: u32) -> u32:
    if code == u32(198):
        if cp_get(s, 24) != 0:
            return g12_finish(s, u32(107), 0)
        phase = cp_get(s, 0)
        action = cp_get(s, 8)
        n = cp_get(s, 16)
        if phase != action:
            return g12_finish(s, u32(107), 0)
        if action == 1:
            if n != 0:
                return g12_finish(s, u32(107), 0)
        else:
            if action == 2:
                if n != 33:
                    return g12_finish(s, u32(107), 0)
            else:
                if action != 3:
                    return g12_finish(s, u32(107), 0)
                if n != 601:
                    return g12_finish(s, u32(107), 0)
        calls = cp_get(s, 300048)
        if calls >= 3:
            return g12_finish(s, u32(107), 0)
        cp_put(s, 300048, calls + 1)
        cp_put(s, 300040, action)
        cp_wcopy(s, 270336, 303104, n)
        return g12_issue(s, 2, 2, n)
    if code != u32(0):
        return g12_finish(s, code, 0)
    if cp_get(s, 0) != 4:
        return g12_finish(s, u32(107), 0)
    if cp_get(s, 8) != 0:
        return g12_finish(s, u32(107), 0)
    if cp_get(s, 16) != 0:
        return g12_finish(s, u32(107), 0)
    if g12_read32(s, 274432) != 810373191:
        return g12_finish(s, u32(107), 0)
    if not gp10_self_equal(s, 274472, 300264, 32):
        return g12_finish(s, u32(107), 0)
    if not gp10_self_equal(s, 274504, 300080, 40):
        return g12_finish(s, u32(107), 0)
    mode = g12_read32(s, 274436)
    event = g12_read32(s, 274584)
    if mode == 0:
        if cp_get(s, 24) != 156:
            return g12_finish(s, u32(107), 0)
        if event != 0:
            return g12_finish(s, u32(107), 0)
        if not gp10_self_equal(s, 274544, 300080, 40):
            return g12_finish(s, u32(107), 0)
        return g12_repeat(s, 0, 4, 4)
    if mode != 1:
        return g12_finish(s, u32(107), 0)
    if cp_get(s, 24) != 1022:
        return g12_finish(s, u32(107), 0)
    if event != 866:
        return g12_finish(s, u32(107), 0)
    if cp_get(s, 274544) != cp_get(s, 300080) + 1:
        return g12_finish(s, u32(107), 0)
    path = g12_read32(s, 301008)
    g12_write32(s, 303104, 860835911)
    cp_wcopy(s, 300264, 303108, 132)
    g12_write32(s, 303240, 866)
    g12_write32(s, 303244, path)
    cp_wcopy(s, 274588, 303248, 866)
    cp_wcopy(s, 301012, 304114, path)
    return g12_issue(s, 3, 3, 1010 + path)

def g12_repeat(s: mutbuf, mode: u64, phase: u64, action: u64) -> u32:
    cp_put(s, 303104, 2401632815273953351)
    cp_put(s, 303112, mode)
    cp_wcopy(s, 300264, 303120, 132)
    cp_wcopy(s, 274544, 303252, 40)
    return g12_issue(s, phase, action, 188)

def g12_appended(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 65536:
        return g12_finish(s, u32(106), 0)
    code = tr_read(r, 248)
    if code != 0:
        if code > 4294967295:
            return g12_finish(s, u32(106), 0)
        return g12_finish(s, u32(code), 0)
    if tr_read(r, 0) != 6:
        return g12_finish(s, u32(106), 0)
    if tr_read(r, 24) != 40:
        return g12_finish(s, u32(106), 0)
    if not gpo_equal(r, 60000, s, 274544, 40):
        return g12_finish(s, u32(106), 0)
    return g12_publish(s)

def g12_replay_scan(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    if not g12_held(r, s):
        return g12_finish(s, u32(100), 0)
    n = cp_get(s, 300064)
    if tr_read(r, 24) != n:
        return g12_finish(s, u32(105), 0)
    if tr_read(r, 32) != cp_get(s, 300072):
        return g12_finish(s, u32(100), 0)
    if not gpo_equal(r, 4096, w, 4096, n):
        return g12_finish(s, u32(105), 0)
    cp_copy(r, 4228, s, 300120, 40)
    return g12_validate(r, s, w, n, False)

def g12_committed(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 1048576:
        return g12_finish(s, u32(106), 0)
    code = tr_read(r, 248)
    marker = tr_read(r, 3584)
    if code != 0:
        if marker >= 2:
            return g12_finish(s, u32(106), 0)
        if code > 4294967295:
            return g12_finish(s, u32(107), 0)
        return g12_finish(s, u32(code), 0)
    if not g12_held(r, s):
        return g12_finish(s, u32(106), 0)
    if marker != 3:
        return g12_finish(s, u32(106), 0)
    if tr_read(r, 32) != cp_get(s, 300072):
        return g12_finish(s, u32(106), 0)
    if tr_read(r, 24) != cp_get(s, 300064):
        return g12_finish(s, u32(106), 0)
    if not gpo_equal(r, 4228, s, 300080, 40):
        return g12_finish(s, u32(106), 0)
    return g12_repeat(s, 1, 6, 6)

def g12_closed(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    if length(r) != 1048576:
        return g12_finish(s, u32(106), 0)
    if tr_read(r, 248) != 0:
        return g12_finish(s, u32(106), 0)
    if tr_read(r, 0) != 23:
        return g12_finish(s, u32(106), 0)
    if tr_read(r, 8) != 3:
        return g12_finish(s, u32(106), 0)
    if tr_read(r, 32) != 0:
        return g12_finish(s, u32(106), 0)
    if tr_read(r, 40) != 0:
        return g12_finish(s, u32(106), 0)
    if tr_read(r, 224) != 1:
        return g12_finish(s, u32(106), 0)
    if tr_read(r, 3584) != 3:
        return g12_finish(s, u32(106), 0)
    n = tr_read(r, 24)
    old = cp_get(s, 300064)
    if n < old:
        return g12_finish(s, u32(106), 0)
    if n > 1044480:
        return g12_finish(s, u32(106), 0)
    if not gpo_equal(r, 4096, s, 300264, 132):
        return g12_finish(s, u32(106), 0)
    if old > 172:
        if not gpo_equal(r, 4268, w, 4268, old - 172):
            return g12_finish(s, u32(106), 0)
    if tr_read(r, 4228) < cp_get(s, 300080):
        return g12_finish(s, u32(106), 0)
    cp_copy(r, 4228, s, 300120, 40)
    return g12_validate(r, s, w, n, True)

def g12_readback_pack(r: readbuf, s: mutbuf, frame: mutbuf, n: u64) -> u64:
    g12_write32(frame, 0, 944853575)
    cp_wout(s, 300264, frame, 4, 132)
    cp_wout(s, 274440, frame, 136, 32)
    g12_write32(frame, 168, n)
    cp_copy(r, 4096, frame, 172, n)
    return n + 172

def g12_validated(p: readbuf, s: mutbuf, code: u32, after: bool) -> u32:
    refusal: u32 = u32(107)
    if after:
        refusal = u32(106)
    if code != u32(0):
        if after:
            return g12_finish(s, refusal, 0)
        return g12_finish(s, code, 0)
    if length(p) != 6221:
        return g12_finish(s, refusal, 0)
    if gev2_read_u32(p, usize(0)) != 943870535:
        return g12_finish(s, refusal, 0)
    body = gev2_read_u32(p, usize(4))
    if body < 608:
        return g12_finish(s, refusal, 0)
    if body > 6109:
        return g12_finish(s, refusal, 0)
    if not gpo_equal(p, 8, s, 300264, 32):
        return g12_finish(s, refusal, 0)
    if not gpo_equal(p, 40, s, 300120, 40):
        return g12_finish(s, refusal, 0)
    if not gpo_equal(p, 80, s, 274440, 32):
        return g12_finish(s, refusal, 0)
    if after:
        return g12_publish(s)
    cp_put(s, 303104, 2399648059312263239)
    cp_put(s, 303112, cp_get(s, 300072))
    cp_wcopy(s, 300080, 303120, 40)
    return g12_issue(s, 5, 5, 56)

def g12_publish(s: mutbuf) -> u32:
    cp_wcopy(s, 274440, 300160, 32)
    cp_wcopy(s, 274544, 300192, 40)
    return g12_finish(s, u32(0), 72)

def g12_issue(s: mutbuf, phase: u64, action: u64, n: u64) -> u32:
    cp_put(s, 300000, phase)
    cp_put(s, 300008, action)
    cp_put(s, 300016, n)
    cp_put(s, 300024, 0)
    cp_put(s, 300032, 0)
    return 198

def g12_finish(s: mutbuf, code: u32, n: u64) -> u32:
    cp_put(s, 300000, 7)
    cp_put(s, 300008, 0)
    cp_put(s, 300016, 0)
    cp_put(s, 300024, n)
    cp_put(s, 300032, u64(code))
    return code

def g12_read32(s: mutbuf, at: u64) -> u64:
    return cp_get(s, at) & 4294967295

def g12_clear(s: mutbuf) -> u64:
    i = 0
    n = length(s)
    while i < n:
        store_byte(s, i, 0)
        i = i + 1
    return 0
