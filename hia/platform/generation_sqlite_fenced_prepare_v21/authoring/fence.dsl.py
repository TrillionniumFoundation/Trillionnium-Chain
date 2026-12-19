def f0(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    if length(r) != 1048576:
        return 100
    if length(s) != 204:
        return 102
    if length(w) != 1048576:
        return 102
    if g21_le64(r, 248) != 0:
        return 100
    if g21_le64(r, 0) != 24:
        return 100
    if g21_le64(r, 8) != 0:
        return 100
    if g21_le64(r, 16) != 0:
        return 100
    if g21_le64(r, 32) == 0:
        return 100
    if g21_le64(r, 40) != 0:
        return 100
    if g21_le64(r, 224) != 0:
        return 100
    n = g21_le64(r, 24)
    if n < 172:
        return 100
    if n > 1044480:
        return 100
    i = 0
    while i < 132:
        if byte(r, 4096 + i) != byte(s, 72 + i):
            return 121
        i = i + 1
    count = g21_le64(r, 4228)
    if count >= 9223372036854775807:
        return 121
    return g21_owned_hash(r, s, w, count + 1)

def g21_le64(r: readbuf, at: u64) -> u64:
    i = 0
    value = 0
    while i < 8:
        value = value | (byte(r, at + i) << (i * 8))
        i = i + 1
    return value

def g21_pack_context(r: readbuf, s: mutbuf) -> u64:
    i = 0
    while i < 100:
        store_byte(s, i, byte(r, 4128 + i))
        i = i + 1
    i = 0
    while i < 32:
        store_byte(s, 100 + i, byte(r, 4096 + i))
        i = i + 1
    return 0

def g21_digest(r: readbuf, c: readbuf, s: mutbuf, w: mutbuf, seq: u64) -> u32:
    code: u32 = generation_recovery_hash_context(c, w)
    if code != u32(64):
        return 103
    i = 0
    while i < 64:
        store_byte(w, 48 + i, byte(w, 131168 + i))
        i = i + 1
    generation_recovery_checkpoint_prefix(w)
    i = 0
    while i < 8:
        store_byte(w, 119 - i, seq >> (i * 8))
        i = i + 1
    i = 0
    while i < 32:
        store_byte(w, 120 + i, byte(r, 4236 + i))
        i = i + 1
    code = sha512_arena(w, usize(152))
    if code != u32(64):
        return 103
    i = 0
    while i < 72:
        at = 112 + i
        if i >= 8:
            at = 131160 + i
        if byte(w, at) != byte(s, i):
            return 121
        i = i + 1
    return 0

def g21_erase(s: mutbuf) -> u64:
    fill(s, 0, length(s), 0)
    return 0
