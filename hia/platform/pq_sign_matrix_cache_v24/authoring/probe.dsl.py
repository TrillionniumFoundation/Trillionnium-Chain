def f0(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    if length(r) < 8:
        return 100
    if length(r) > 1048576:
        return 100
    if length(s) < 98304:
        return 102
    if length(w) < 131360:
        return 102
    operation = pr24_read(r, 0)
    if operation > 6:
        return 100
    if operation == 0:
        if length(r) != 96:
            return 100
    if operation == 6:
        if length(r) != 96:
            return 100
    if operation == 4:
        if length(r) != 8:
            return 100
    if operation == 5:
        if length(r) != 8:
            return 100
    fill(w, 131328, 32, 0)
    if operation == 6:
        return pa_seed(r, s, w, 2)
    if operation == 0:
        copied = md_copy(r, 8, s, 3008, 32)
        return pa_seed(r, s, w, 0)
    if operation == 1:
        return pa_sign(r, s, w, 8, length(r) - 8)
    if operation == 2:
        fill(w, 0, 131328, 0)
        copied = mk_copy_between(s, 3072, w, 53248, 4032)
        code = ms_sign_loaded(r, w, 65, 0, 8, length(r) - 8, 0, 0)
        if code == 0:
            copied = mk_copy_between(w, 98304, s, 8216, 3309)
        return u32(code)
    if operation == 3:
        fill(w, 0, 32768, 0)
        code = mo_self_verify(s, r, w, 65, 8, length(r) - 8)
        fill(w, 0, 131328, 0)
        return u32(code)
    if operation == 4:
        fill(w, 0, 131328, 0)
        copied = mk_copy_between(s, 64, w, 53248, 32)
        row = 0
        while row < 6:
            column = 0
            while column < 5:
                code = pr24_sample(w, 53248, row, column)
                if code != 0:
                    return u32(code)
                column = column + 1
            row = row + 1
        return 0
    fill(w, 0, 131328, 0)
    copied = mk_copy_between(s, 3072, w, 53248, 4032)
    code = ms_decode_secret(w, 53376, 4096, 5, 4, 4)
    if code != 0:
        return u32(code)
    code = ms_decode_secret(w, 54016, 12288, 6, 4, 4)
    if code != 0:
        return u32(code)
    return u32(ms_decode_secret(w, 54784, 20480, 6, 4096, 13))

def pr24_attempt(w: mutbuf, nonce: u64, rows: u64, columns: u64, beta: u64, challenge: u64, tau: u64, omega: u64) -> u64:
    count = pr24_load(w, 131328)
    pr24_put(w, 131328, count + 1)
    pr24_put(w, 131344, nonce)
    code = ms_attempt(w, nonce, rows, columns, beta, challenge, tau, omega)
    if code == 1:
        rejected = pr24_load(w, 131336)
        pr24_put(w, 131336, rejected + 1)
    return code

def pr24_sample(w: mutbuf, rho: u64, row: u64, column: u64) -> u64:
    count = pr24_load(w, 131352)
    pr24_put(w, 131352, count + 1)
    return mk_sample_a(w, rho, row, column)

def pr24_read(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(r, at + i) << (i * 8))
        i = i + 1
    return value

def pr24_load(r: mutbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(r, at + i) << (i * 8))
        i = i + 1
    return value

def pr24_put(w: mutbuf, at: u64, value: u64) -> u64:
    i = 0
    while i < 8:
        store_byte(w, at + i, (value >> (i * 8)) & 255)
        i = i + 1
    return 0
