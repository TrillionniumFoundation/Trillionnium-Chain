def f0(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    if length(s) != 1048576:
        return 102
    if length(w) < 1328:
        return 102
    phase = cp_get(s, 0)
    marker = cp_get(s, 3584)
    if phase == 24:
        if marker != 0:
            return 100
        return g12c_start(r, s)
    if length(r) != 24:
        return 100
    if cp_get(s, 24) != 0:
        return 100
    if cp_get(s, 32) != cp_get(s, 3592):
        return 100
    if phase == 20:
        if marker != 1:
            return 100
        if not gso_status(r, usize(24), 0):
            return 100
        if tr_read(r, 8) == 0:
            return 100
        if tr_read(r, 16) != 6:
            return 100
        code: u32 = gso_commit_prep(r, s)
        if code != u32(198):
            return code
        if cp_get(s, 0) != 21:
            return 100
        if cp_get(s, 8) != 7:
            return 100
        if cp_get(s, 16) != 8:
            return 100
        cp_put(s, 3584, 2)
        return 198
    if marker != 2:
        return 100
    if phase == 21:
        if not gso_status(r, usize(24), 101):
            return 100
        if tr_read(r, 8) != 0:
            return 100
        if tr_read(r, 16) != 0:
            return 100
        return gso_commit_step(r, s)
    if phase == 22:
        if not gso_status(r, usize(24), 0):
            return 100
        if tr_read(r, 8) != 0:
            return 100
        if tr_read(r, 16) != 0:
            return 100
        code = gso_commit_end(r, s)
        return g12c_retain(s, code)
    return 100

def g12c_start(r: readbuf, s: mutbuf) -> u32:
    if length(r) != 56:
        return 100
    if tr_read(r, 0) != 2399648059312263239:
        return 100
    if cp_get(s, 8) != 0:
        return 100
    if cp_get(s, 16) != 0:
        return 100
    db = cp_get(s, 32)
    if db == 0:
        return 100
    if tr_read(r, 8) != db:
        return 100
    if cp_get(s, 40) != 0:
        return 100
    if cp_get(s, 216) != 1:
        return 100
    if cp_get(s, 224) != 0:
        return 100
    n = cp_get(s, 24)
    if n < 172:
        return 100
    if n > 1044480:
        return 100
    if cp_get(s, 56) != n:
        return 100
    if not gso_same(r, s, usize(16), usize(4228), usize(40)):
        return 100
    cp_put(s, 3592, db)
    cp_put(s, 3600, n)
    cp_put(s, 3584, 1)
    cp_put(s, 24, 0)
    return gso_prepare_commit(s)

def g12c_retain(s: mutbuf, code: u32) -> u32:
    if code != u32(198):
        return code
    if cp_get(s, 0) != 23:
        return 100
    if cp_get(s, 8) != 3:
        return 100
    if cp_get(s, 16) != 8:
        return 100
    db = cp_get(s, 3592)
    if cp_get(s, 32) != db:
        return 100
    if cp_get(s, 256) != db:
        return 100
    if cp_get(s, 40) == 0:
        return 100
    n = cp_get(s, 3600)
    if cp_get(s, 56) != n:
        return 100
    cp_put(s, 0, 24)
    cp_put(s, 8, 0)
    cp_put(s, 16, 0)
    cp_put(s, 24, n)
    cp_put(s, 40, 0)
    cp_put(s, 3584, 3)
    return 0
