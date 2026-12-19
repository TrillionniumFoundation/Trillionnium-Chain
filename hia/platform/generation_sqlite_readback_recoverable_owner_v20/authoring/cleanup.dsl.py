def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:
    if length(r) != 8:
        return 100
    if length(o) != 16:
        return 102
    code = 0
    i = 0
    while i < 8:
        code = code | (byte(r, i) << (8 * i))
        i = i + 1
    fill(o, 0, 16, 0)
    if code == 0:
        return 0
    if code == 118:
        return 0
    store_byte(o, 0, 119)
    store_byte(o, 8, 1)
    return 0
