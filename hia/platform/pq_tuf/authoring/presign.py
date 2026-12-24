def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:
    if length(r) < 17:
        return 100
    scheme_size = ev_r(r, 0, 8)
    if scheme_size > length(r) - 17:
        return 100
    if value_utf8(r, 8, scheme_size) != 1:
        return 100
    start = 8 + scheme_size
    size = length(r) - start
    nodes = (size - 4) // 5 + 1
    if nodes > (18446744073709551615 - 135424) // 104 - 1:
        return 103
    needed = 135424 + (nodes + 1) * 104
    if length(o) < 68:
        return 102
    if length(w) < needed:
        return 103
    fill(w, 135168, 256, 0)
    ev_p(w, 135176, nodes)
    ev_p(w, 135184, 135424)
    ev_p(w, 135192, 135424 + (nodes + 1) * 96)
    if ev_parse(r, w, 135168, start, length(r)) != 1:
        return 100
    ev_normalize(r, w, 135168)
    if scheme_size != 11:
        return 1
    if ev_r(r, 8, 8) != 3903883600229919853:
        return 1
    if ev_r(r, 16, 3) != 3223349:
        return 1
    root = ev_node(w, 135168, 1)
    if ev_g(w, root) != 8:
        return 2
    if s512_init(w) != 0:
        return 104
    ev_p(w, 1536, 0)
    status = tf_walk(r, w)
    if status != 0:
        return status
    if s512_final(w) != 0:
        return 104
    store_byte(o, 0, 116)
    store_byte(o, 1, 117)
    store_byte(o, 2, 102)
    store_byte(o, 3, 1)
    i = 0
    while i < 64:
        store_byte(o, 4 + i, byte(w, 131168 + i))
        i = i + 1
    return 0


def tf_input(r: readbuf, w: mutbuf, start: u64, size: u64) -> u64:
    used = ev_g(w, 1536)
    if size > 1048576 - used:
        return 4
    if s512_update(r, start, size, w) != 0:
        return 104
    ev_p(w, 1536, used + size)
    return 0


def tf_work(w: mutbuf, start: u64, size: u64) -> u64:
    used = ev_g(w, 1536)
    if size > 1048576 - used:
        return 4
    if s512_update_work(w, start, size) != 0:
        return 104
    ev_p(w, 1536, used + size)
    return 0


def tf_char(w: mutbuf, value: u64) -> u64:
    store_byte(w, 4096, value)
    return tf_work(w, 4096, 1)


def tf_string(r: readbuf, w: mutbuf, start: u64, size: u64) -> u64:
    if size > 1048576 - ev_g(w, 1536):
        return 4
    status = tf_char(w, 34)
    if status != 0:
        return status
    i = 0
    previous = 0
    while i < size:
        value = byte(r, start + i)
        escaped = 0
        if value == 34:
            escaped = 1
        if value == 92:
            escaped = 1
        if escaped == 1:
            status = tf_input(r, w, start + previous, i - previous)
            if status != 0:
                return status
            status = tf_char(w, 92)
            if status != 0:
                return status
            status = tf_char(w, value)
            if status != 0:
                return status
            previous = i + 1
        i = i + 1
    status = tf_input(r, w, start + previous, size - previous)
    if status != 0:
        return status
    return tf_char(w, 34)


def tf_integer(r: readbuf, w: mutbuf, position: u64, tag: u64) -> u64:
    value = ev_r(r, position, 8)
    if tag == 4:
        value = 0 - value
    cursor = 4160
    if value == 0:
        cursor = cursor - 1
        store_byte(w, cursor, 48)
    while value != 0:
        cursor = cursor - 1
        store_byte(w, cursor, 48 + value % 10)
        value = value // 10
    if tag == 4:
        cursor = cursor - 1
        store_byte(w, cursor, 45)
    return tf_work(w, cursor, 4160 - cursor)


def tf_atom(r: readbuf, w: mutbuf, item: u64, tag: u64) -> u64:
    start = ev_g(w, item + 8)
    end = ev_g(w, item + 16)
    if tag == 5:
        return 3
    if tag == 6:
        return tf_string(r, w, start, end - start)
    if tag >= 3:
        return tf_integer(r, w, start, tag)
    if tag == 0:
        store_byte(w, 4096, 110)
        store_byte(w, 4097, 117)
        store_byte(w, 4098, 108)
        store_byte(w, 4099, 108)
        return tf_work(w, 4096, 4)
    if tag == 1:
        store_byte(w, 4096, 102)
        store_byte(w, 4097, 97)
        store_byte(w, 4098, 108)
        store_byte(w, 4099, 115)
        store_byte(w, 4100, 101)
        return tf_work(w, 4096, 5)
    store_byte(w, 4096, 116)
    store_byte(w, 4097, 114)
    store_byte(w, 4098, 117)
    store_byte(w, 4099, 101)
    return tf_work(w, 4096, 4)


def tf_key(r: readbuf, w: mutbuf, parent: u64, child: u64) -> u64:
    item = ev_node(w, 135168, parent)
    if ev_g(w, item) == 8:
        item = ev_node(w, 135168, child)
        status = tf_string(r, w, ev_g(w, item + 48), ev_g(w, item + 56))
        if status != 0:
            return status
        return tf_char(w, 58)
    return 0


def tf_walk(r: readbuf, w: mutbuf) -> u64:
    current = 1
    depth = 0
    count = 0
    phase = 0
    while current != 0:
        item = ev_node(w, 135168, current)
        tag = ev_g(w, item)
        if phase == 0:
            count = count + 1
            if depth > 64:
                return 4
            if count > 65536:
                return 4
            if tag < 7:
                status = tf_atom(r, w, item, tag)
                if status != 0:
                    return status
                phase = 1
            else:
                children = ev_g(w, item + 64)
                if children > 65536 - count:
                    return 4
                opening = 91
                closing = 93
                if tag == 8:
                    opening = 123
                    closing = 125
                status = tf_char(w, opening)
                if status != 0:
                    return status
                first = ev_g(w, item + 32)
                if first != 0:
                    status = tf_key(r, w, current, first)
                    if status != 0:
                        return status
                    current = first
                    depth = depth + 1
                else:
                    status = tf_char(w, closing)
                    if status != 0:
                        return status
                    phase = 1
        else:
            if current == 1:
                return 0
            parent = ev_g(w, item + 24)
            sibling = ev_g(w, item + 40)
            if sibling != 0:
                status = tf_char(w, 44)
                if status != 0:
                    return status
                status = tf_key(r, w, parent, sibling)
                if status != 0:
                    return status
                current = sibling
                phase = 0
            else:
                parent_item = ev_node(w, 135168, parent)
                closing = 93
                if ev_g(w, parent_item) == 8:
                    closing = 125
                status = tf_char(w, closing)
                if status != 0:
                    return status
                current = parent
                depth = depth - 1
    return 104
