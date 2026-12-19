def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:
    if mf_frame(r) != 1:
        return 100
    if length(o) < 4104:
        return 102
    if length(w) < 12288:
        return 102
    status = mf_validate(r)
    if status != 0:
        return status
    if mf_generation(r, w) != 0:
        return 103
    end = mf_plan(r, w, 4096)
    if end > 8192:
        return 103
    if mf_round(w, end - 4096) != 0:
        return 103
    end = mf_result(w, end - 4096)
    if end > 12288:
        return 103
    size = end - 8192
    tr_put(o, 0, size)
    mf_copy_out(w, o, 8192, 8, size)
    return 0


def mf_frame(r: readbuf) -> u64:
    if length(r) < 456:
        return 0
    if tr_read(r, 0) != 3544385890267055437:
        return 0
    count = tr_read(r, 24)
    excluded = tr_read(r, 32)
    if count > 32:
        return 0
    if excluded > 32:
        return 0
    if length(r) != 456 + (count + excluded) * 72:
        return 0
    if tr_read(r, 40) > 9:
        return 0
    if tr_read(r, 56) > 9:
        return 0
    if tr_read(r, 40) != 0:
        if tr_read(r, 48) != 0:
            return 0
    if tr_read(r, 56) != 0:
        if tr_read(r, 64) != 0:
            return 0
    if mf_slot(r, 328, tr_read(r, 48)) != 1:
        return 0
    if mf_slot(r, 392, tr_read(r, 64)) != 1:
        return 0
    i = 0
    while i < count + excluded:
        position = 456 + i * 72
        if mf_slot(r, position + 8, tr_read(r, position)) != 1:
            return 0
        i = i + 1
    return 1


def mf_slot(r: readbuf, position: u64, size: u64) -> u64:
    if size > 64:
        return 0
    i = 0
    while i < 64:
        value = byte(r, position + i)
        if i < size:
            if value > 127:
                return 0
        else:
            if value != 0:
                return 0
        i = i + 1
    return 1


def mf_same(r: readbuf, left: u64, left_size: u64, right: u64, right_size: u64) -> u64:
    if left_size != right_size:
        return 0
    i = 0
    while i < left_size:
        if byte(r, left + i) != byte(r, right + i):
            return 0
        i = i + 1
    return 1


def mf_member(r: readbuf, index: u64) -> u64:
    position = 456 + index * 72
    size = tr_read(r, position)
    if mf_same(r, position + 8, size, 328, tr_read(r, 48)) == 1:
        return 0
    i = 0
    while i < index:
        earlier = 456 + i * 72
        if mf_same(r, position + 8, size, earlier + 8, tr_read(r, earlier)) == 1:
            return 0
        i = i + 1
    return 1


def mf_excluded(r: readbuf, position: u64, size: u64) -> u64:
    start = 456 + tr_read(r, 24) * 72
    count = tr_read(r, 32)
    i = 0
    while i < count:
        item = start + i * 72
        if mf_same(r, position, size, item + 8, tr_read(r, item)) == 1:
            return 1
        i = i + 1
    return 0


def mf_count(r: readbuf, excluded_only: u64) -> u64:
    count = tr_read(r, 24)
    result = 0
    i = 0
    while i < count:
        if mf_member(r, i) == 1:
            position = 456 + i * 72
            if excluded_only == 0:
                result = result + 1
            else:
                result = result + mf_excluded(r, position + 8, tr_read(r, position))
        i = i + 1
    return result


def mf_hex_string(r: readbuf, position: u64, size: u64) -> u64:
    if size != 64:
        return 0
    i = 0
    while i < 64:
        value = byte(r, position + i)
        valid = 0
        if value >= 48:
            if value <= 57:
                valid = 1
        if value >= 97:
            if value <= 102:
                valid = 1
        if valid == 0:
            return 0
        i = i + 1
    return 1


def mf_validate(r: readbuf) -> u64:
    # Original freeze checks phase before even reading the author's Value type.
    if tr_read(r, 8) % 128 > 15:
        return 1
    if tr_read(r, 40) != 0:
        return 2
    count = mf_count(r, 0)
    if count < 2:
        return 3
    if count > 16:
        return 3
    # configure_plan parses every roster key before its stricter quorum gate.
    i = 0
    while i < tr_read(r, 24):
        if mf_member(r, i) == 1:
            position = 456 + i * 72
            if mf_hex_string(r, position + 8, tr_read(r, position)) != 1:
                return 4
        i = i + 1
    disqualified = mf_count(r, 1)
    quorum = (2 * count + 2) // 3
    if count < 3:
        return 3
    if count - disqualified < quorum:
        return 3
    # generation_context validates parent before validate_plan validates author.
    if tr_read(r, 56) != 0:
        return 2
    if mf_hex_string(r, 392, tr_read(r, 64)) != 1:
        return 2
    if mf_hex_string(r, 328, tr_read(r, 48)) != 1:
        return 4
    return 0


def mf_less(r: readbuf, left: u64, right: u64) -> u64:
    i = 0
    while i < 64:
        a = byte(r, left + i)
        b = byte(r, right + i)
        if a < b:
            return 1
        if a > b:
            return 0
        i = i + 1
    return 0


def mf_next(r: readbuf, previous: u64, excluded_only: u64) -> u64:
    selected = 0
    i = 0
    while i < tr_read(r, 24):
        if mf_member(r, i) == 1:
            position = 464 + i * 72
            eligible = 1
            if excluded_only != 0:
                eligible = mf_excluded(r, position, 64)
            if previous != 0:
                if mf_less(r, previous, position) != 1:
                    eligible = 0
            if eligible == 1:
                if selected == 0:
                    selected = position
                else:
                    if mf_less(r, position, selected) == 1:
                        selected = position
        i = i + 1
    return selected


def mf_array(r: readbuf, w: mutbuf, position: u64, excluded_only: u64) -> u64:
    store_byte(w, position, 91)
    position = position + 1
    previous = 0
    emitted = 0
    count = mf_count(r, excluded_only)
    while emitted < count:
        selected = mf_next(r, previous, excluded_only)
        if emitted != 0:
            store_byte(w, position, 44)
            position = position + 1
        store_byte(w, position, 34)
        mf_copy_input(r, w, selected, position + 1, 64)
        store_byte(w, position + 65, 34)
        position = position + 66
        previous = selected
        emitted = emitted + 1
    store_byte(w, position, 93)
    return position + 1


def mf_copy_input(r: readbuf, w: mutbuf, source: u64, target: u64, size: u64) -> u64:
    i = 0
    while i < size:
        store_byte(w, target + i, byte(r, source + i))
        i = i + 1
    return target + size


def mf_copy_work(w: mutbuf, source: u64, target: u64, size: u64) -> u64:
    i = 0
    while i < size:
        store_byte(w, target + i, byte(w, source + i))
        i = i + 1
    return target + size


def mf_copy_out(w: mutbuf, o: mutbuf, source: u64, target: u64, size: u64) -> u64:
    i = 0
    while i < size:
        store_byte(o, target + i, byte(w, source + i))
        i = i + 1
    return target + size


def mf_hex_input(r: readbuf, w: mutbuf, source: u64, target: u64) -> u64:
    i = 0
    while i < 32:
        value = byte(r, source + i)
        high = value >> 4
        low = value & 15
        store_byte(w, target + i * 2, high + 48 if high < 10 else high + 87)
        store_byte(w, target + i * 2 + 1, low + 48 if low < 10 else low + 87)
        i = i + 1
    return target + 64


def mf_hex_work(w: mutbuf, source: u64, target: u64) -> u64:
    i = 0
    while i < 32:
        value = byte(w, source + i)
        high = value >> 4
        low = value & 15
        store_byte(w, target + i * 2, high + 48 if high < 10 else high + 87)
        store_byte(w, target + i * 2 + 1, low + 48 if low < 10 else low + 87)
        i = i + 1
    return target + 64


def mf_unhex(r: readbuf, w: mutbuf, source: u64, target: u64) -> u64:
    i = 0
    while i < 32:
        a = byte(r, source + i * 2)
        b = byte(r, source + i * 2 + 1)
        high = a - 48 if a <= 57 else a - 87
        low = b - 48 if b <= 57 else b - 87
        store_byte(w, target + i, high * 16 + low)
        i = i + 1
    return target + 32


def mf_uint(w: mutbuf, position: u64, value: u64) -> u64:
    power = 1
    while power <= value // 10:
        power = power * 10
    while power != 0:
        store_byte(w, position, value // power + 48)
        position = position + 1
        value = value % power
        power = power // 10
    return position


def mf_word(w: mutbuf, position: u64, value: u64, size: u64) -> u64:
    i = 0
    while i < size:
        store_byte(w, position + i, value >> (i * 8))
        i = i + 1
    return position + size


def mf_generation(r: readbuf, w: mutbuf) -> u64:
    position = mf_generation_domain(w, 2048)
    i = 0
    while i < 5:
        position = mf_word(w, position, 32, 4)
        position = mf_copy_input(r, w, 72 + i * 32, position, 32)
        i = i + 1
    position = mf_word(w, position, 32, 4)
    position = mf_unhex(r, w, 392, position)
    position = mf_word(w, position, 8, 4)
    position = mf_word(w, position, tr_read(r, 8) // 128, 8)
    tr_sha_init(w)
    if tr_sha_update_work(w, 2048, position - 2048) != 0:
        return 1
    if tr_sha_final(w) != 0:
        return 1
    mf_copy_work(w, 1168, 1728, 32)
    return 0


def mf_round(w: mutbuf, plan_size: u64) -> u64:
    position = mf_round_domain(w, 2048)
    position = mf_word(w, position, plan_size, 4)
    tr_sha_init(w)
    if tr_sha_update_work(w, 2048, position - 2048) != 0:
        return 1
    if tr_sha_update_work(w, 4096, plan_size) != 0:
        return 1
    if tr_sha_final(w) != 0:
        return 1
    mf_copy_work(w, 1168, 1760, 32)
    return 0
