def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:
    if length(r) < 9:
        return 100
    if length(r) > 18446744073709551607:
        return 102
    if length(o) < length(r) + 8:
        return 102
    nodes = (length(r) - 4) // 5 + 1
    if nodes > (18446744073709551615 - 256) // 104 - 1:
        return 103
    needed = 256 + (nodes + 1) * 104
    if length(w) < needed:
        return 103
    fill(w, 0, 256, 0)
    ev_p(w, 8, nodes)
    ev_p(w, 16, 256)
    ev_p(w, 24, 256 + (nodes + 1) * 96)
    if ev_parse(r, w, 0, 0, length(r)) != 1:
        return 100
    ev_normalize(r, w, 0)
    encoded = ev_g(w, ev_node(w, 0, 1) + 72) + 4
    if encoded > length(r):
        return 104
    ev_p(o, 0, encoded)
    nv_put(o, 8, 827610698, 4)
    return nv_emit(r, o, w, encoded)


def nv_emit(r: readbuf, o: mutbuf, w: mutbuf, encoded: u64) -> u32:
    cursor = 12
    current = 1
    while current != 0:
        item = ev_node(w, 0, current)
        cursor = nv_key(r, o, w, item, cursor)
        tag = ev_g(w, item)
        store_byte(o, cursor, tag)
        nv_put(o, cursor + 1, ev_g(w, item + 72) - 5, 4)
        cursor = cursor + 5
        if tag < 7:
            start = ev_g(w, item + 8)
            size = ev_g(w, item + 16) - start
            nv_copy(r, o, start, size, cursor)
            cursor = cursor + size
        else:
            nv_put(o, cursor, ev_g(w, item + 64), 4)
            cursor = cursor + 4
            child = ev_g(w, item + 32)
            if child != 0:
                current = child
                continue
        current = nv_next(w, current)
    if cursor != encoded + 8:
        return 104
    return 0


def nv_key(r: readbuf, o: mutbuf, w: mutbuf, item: u64, cursor: u64) -> u64:
    parent = ev_g(w, item + 24)
    if parent != 0:
        if ev_g(w, ev_node(w, 0, parent)) == 8:
            start = ev_g(w, item + 48)
            size = ev_g(w, item + 56)
            nv_put(o, cursor, size, 4)
            cursor = cursor + 4
            nv_copy(r, o, start, size, cursor)
            cursor = cursor + size
    return cursor


def nv_next(w: mutbuf, current: u64) -> u64:
    while current != 0:
        item = ev_node(w, 0, current)
        sibling = ev_g(w, item + 40)
        if sibling != 0:
            return sibling
        current = ev_g(w, item + 24)
    return 0


def nv_put(o: mutbuf, at: u64, value: u64, size: u64) -> u64:
    index = 0
    while index < size:
        store_byte(o, at + index, value >> (index * 8))
        index = index + 1
    return 0


def nv_copy(r: readbuf, o: mutbuf, start: u64, size: u64, destination: u64) -> u64:
    index = 0
    while index < size:
        store_byte(o, destination + index, byte(r, start + index))
        index = index + 1
    return 0
