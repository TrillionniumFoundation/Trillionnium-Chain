def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:
    if length(r) != 80:
        return 100
    if length(o) < 88:
        return 102
    status = cp_read(r, 0)
    count = 8
    if status == 0:
        count = 80
    cp_put(o, 0, count)
    cp_copy(r, 0, o, 8, count)
    return 0
