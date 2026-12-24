def f0(r: readbuf, s: mutbuf, w: mutbuf) -> u32:
    n = length(r)
    if n < 829:
        return 100
    if n > 1340:
        return 100
    if length(s) < 1472:
        return 102
    if g21_frame_le32(r, 0) != 825380935:
        return 100
    if g21_frame_le32(r, 4) != 1:
        return 100
    if g21_frame_le32(r, 140) != 0:
        return 100
    path = g21_frame_le32(r, 752)
    if path == 0:
        return 100
    if path > 512:
        return 100
    if n != path + 828:
        return 100
    old_n = n - 72
    i = 756
    while i < old_n:
        if byte(r, i) == 0:
            return 100
        i = i + 1
    seq = 0
    i = 0
    while i < 8:
        seq = (seq << 8) | byte(r, old_n + i)
        i = i + 1
    if seq == 0:
        return 100
    if seq > 9223372036854775807:
        return 100
    root = 0
    i = old_n + 8
    while i < n:
        root = root | byte(r, i)
        i = i + 1
    if root == 0:
        return 100
    fill(s, 0, 1472, 0)
    g21_frame_copy(r, old_n, s, 0, 72)
    g21_frame_copy(r, 8, s, 72, 132)
    g21_frame_copy(r, 0, s, 204, old_n)
    store_byte(s, 206, 49)
    store_byte(s, 207, 50)
    return 0

def g21_frame_le32(r: readbuf, at: u64) -> u64:
    i = 0
    value = 0
    while i < 4:
        value = value | (byte(r, at + i) << (i * 8))
        i = i + 1
    return value

def g21_frame_copy(r: readbuf, at: u64, s: mutbuf, to: u64, n: u64) -> u64:
    i = 0
    while i < n:
        store_byte(s, to + i, byte(r, at + i))
        i = i + 1
    return 0
