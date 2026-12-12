def mek_unpack(w: mutbuf) -> u64:
    source = 4096
    stop = 4096 + __COMPRESSED__
    target = 24576
    end = 24576 + __RAW__
    while source < stop:
        token = byte(w, source)
        source = source + 1
        if token < 128:
            count = token + 1
            if count > stop - source:
                return 103
            if count > end - target:
                return 103
            i = 0
            while i < count:
                store_byte(w, target + i, byte(w, source + i))
                i = i + 1
            source = source + count
            target = target + count
        else:
            if stop - source < 2:
                return 103
            distance = mek_read(w, source, 2)
            source = source + 2
            if distance == 0:
                return 103
            if distance > target - 24576:
                return 103
            count = token - 128 + 3
            if count > end - target:
                return 103
            i = 0
            while i < count:
                store_byte(w, target, byte(w, target - distance))
                target = target + 1
                i = i + 1
    if target != end:
        return 103
    return 0


def mek_initialize(w: mutbuf) -> u64:
    return mek_unpack(w)


def mek_read(w: mutbuf, at: u64, count: u64) -> u64:
    i = 0
    value = 0
    while i < count:
        value = value | (byte(w, at + i) << (8 * i))
        i = i + 1
    return value


def mek_put(w: mutbuf, at: u64, value: u64, count: u64) -> u64:
    i = 0
    while i < count:
        store_byte(w, at + i, value >> (8 * i))
        i = i + 1
    return 0


def mek_move(w: mutbuf, target: u64, source: u64, count: u64) -> u64:
    i = 0
    while i < count:
        store_byte(w, target + i, byte(w, source + i))
        i = i + 1
    return 0


def mek_take(r: readbuf, w: mutbuf, target: u64, source: u64, count: u64) -> u64:
    i = 0
    while i < count:
        store_byte(w, target + i, byte(r, source + i))
        i = i + 1
    return 0


def mek_copy(w: mutbuf, out: mutbuf, target: u64, source: u64, count: u64) -> u64:
    i = 0
    while i < count:
        store_byte(out, target + i, byte(w, source + i))
        i = i + 1
    return 0


def mek_hash(w: mutbuf, start: u64, size: u64, kind: u64) -> u64:
    count = mek_prefix(w, kind)
    mek_put(w, 120256 + count, size, 4)
    if tr_sha_init(w) != 0:
        return 103
    if tr_sha_update_work(w, 120256, count + 4) != 0:
        return 103
    if tr_sha_update_work(w, start, size) != 0:
        return 103
    return tr_sha_final(w)


def mek_policy(r: readbuf, out: mutbuf, w: mutbuf) -> u32:
    if length(r) != 64:
        return 103
    if length(out) != 256:
        return 103
    if length(w) < 131072:
        return 102
    if mek_initialize(w) != 0:
        return 103
    author = 0
    found = 0
    while author < __SOURCES__:
        source = 24576 + __SOURCE_AT__ + author * 64
        i = 0
        same = 1
        while i < 32:
            if byte(r, 32 + i) != byte(w, source + i):
                same = 0
            i = i + 1
        if same == 1:
            found = source
            break
        author = author + 1
    if found == 0:
        return 1202
    mek_copy(w, out, 0, found + 32, 32)
    control = 0
    while control < 4:
        fill(w, 81920, 7758, 0)
        mek_put(w, 81920, 860703817, 4)
        mek_put(w, 81924, 3, 2)
        mek_take(r, w, 81926, 0, 32)
        tr_put(w, 81958, 845528736924672)
        store_byte(w, 81966, 7)
        mek_move(w, 81968, 24576 + control * 7710, 7710)
        if mek_hash(w, 81920, 7758, 0) != 0:
            return 103
        sb_copy_digest(w, out, 32 + control * 32)
        control = control + 1
    return 0


def mek_feature(w: mutbuf, at: u64) -> i64:
    value = byte(w, at)
    if value >= 128:
        return i64(value) - i64(256)
    return i64(value)


def mek_dot(r: readbuf, w: mutbuf, coefficients: u64, features: u64) -> i64:
    total: i64 = i64(0)
    column = 0
    while column < 257:
        weight: i64 = ie_i16(r, coefficients + column * 2)
        feature: i64 = mek_feature(w, features + column)
        total = total + weight * feature
        column = column + 1
    return total


def mek_correct(r: readbuf, out: mutbuf, w: mutbuf) -> u32:
    if length(out) != 16:
        return 103
    if length(w) < 131072:
        return 102
    if length(r) != 7758:
        if length(r) != 7756:
            return 103
    modern: bool = length(r) == 7758
    status: u32 = im_decode_at(r, 0, r, 6, modern)
    if status != u32(0):
        return status
    if mek_initialize(w) != 0:
        return 103
    coefficients = 48 if modern else 46
    active = byte(r, 46) if modern else 7
    task = 0
    correct = 0
    while task < __TASKS__:
        features = 24576 + __FEATURE_AT__ + task * 257
        best: i64 = i64(9223372036854775808)
        slot = 0
        i = 0
        while i < 3:
            value: i64 = mek_dot(r, w, coefficients + (771 + i * 257) * 2, features)
            if (active & (1 << i)) == 0:
                value = i64(9223372036854775808)
            if value > best:
                best = value
                slot = i
            i = i + 1
        best = i64(9223372036854775808)
        label = 0
        i = 0
        while i < 3:
            start = (2 + slot) * 771 + i * 257
            value = mek_dot(r, w, coefficients + i * 257 * 2, features) + mek_dot(r, w, coefficients + start * 2, features)
            if value > best:
                best = value
                label = i
            i = i + 1
        if label == byte(w, 24576 + __LABEL_AT__ + task):
            correct = correct + 1
        task = task + 1
    tr_put(out, 0, __TASKS__)
    tr_put(out, 8, correct)
    return 0


def mek_patch(r: readbuf, w: mutbuf, instructions: u64, count: u64) -> u64:
    i = 0
    while i < count:
        row = 24576 + instructions + i * 12
        dest = 81920 + mek_read(w, row, 4)
        kind = mek_read(w, row + 4, 4)
        source = mek_read(w, row + 8, 4)
        if kind == 2:
            tr_put(w, dest, rac_read_le(r, source, 8))
        else:
            if kind == 3:
                tr_put(w, dest, byte(r, source))
            else:
                if kind == 4:
                    tr_put(w, dest, tr_get(w, source))
                else:
                    j = 0
                    while j < 32:
                        value = 0
                        if kind == 1:
                            value = byte(r, source + j)
                        else:
                            if kind == 5:
                                value = byte(w, source + j)
                            else:
                                value = byte(w, 24576 + source + j)
                        high = value >> 4
                        low = value & 15
                        store_byte(w, dest + j * 2, high + 48 if high < 10 else high + 87)
                        store_byte(w, dest + j * 2 + 1, low + 48 if low < 10 else low + 87)
                        j = j + 1
        i = i + 1
    return 0


def mek_number(w: mutbuf, target: u64, value: u64) -> u64:
    count = 0
    more = 1
    while more == 1:
        store_byte(w, 120512 + count, 48 + value % 10)
        value = value // 10
        count = count + 1
        if value == 0:
            more = 0
    i = 0
    while i < count:
        store_byte(w, target + i, byte(w, 120512 + count - i - 1))
        i = i + 1
    return target + count


def mek_json(w: mutbuf, target: u64) -> u64:
    i = 0
    while i < __JSON_COUNT__:
        row = 24576 + __JSON_AT__ + i * 12
        kind = mek_read(w, row, 4)
        source = mek_read(w, row + 4, 4)
        count = mek_read(w, row + 8, 4)
        if kind == 2:
            target = mek_number(w, target, tr_get(w, 81920 + source))
        else:
            base = 24576 if kind == 0 else 81920
            mek_move(w, target, base + source, count)
            target = target + count
        i = i + 1
    return target


def mek_root_work(r: readbuf, w: mutbuf) -> u64:
    count = mek_prefix(w, 2)
    target = 120256 + count
    mek_put(w, target, 32, 4)
    mek_take(r, w, target + 4, 64, 32)
    mek_put(w, target + 36, 32, 4)
    mek_take(r, w, target + 40, 96, 32)
    mek_put(w, target + 72, 8, 4)
    mek_take(r, w, target + 76, 458, 8)
    mek_put(w, target + 84, 32, 4)
    mek_take(r, w, target + 88, 512, 32)
    if tr_sha_init(w) != 0:
        return 103
    if tr_sha_update_work(w, 120256, count + 120) != 0:
        return 103
    if tr_sha_final(w) != 0:
        return 103
    sb_append_digest(w, 120032)
    return 0


def mek_record(r: readbuf, out: mutbuf, w: mutbuf) -> u32:
    if length(r) != 1024:
        return 103
    if length(out) != 12288:
        return 103
    if length(w) < 131072:
        return 102
    if mek_initialize(w) != 0:
        return 103
    strongest = 0
    i = 0
    while i < 6:
        value = rac_read_le(r, 672 + i * 8, 8)
        if value > __TASKS__:
            return 103
        if i != 0:
            if value > strongest:
                strongest = value
        i = i + 1
    candidate = rac_read_le(r, 672, 8)
    gain = candidate - strongest if candidate > strongest else 0
    tr_put(w, 120064, strongest)
    tr_put(w, 120072, gain * 1000000 // __TASKS__)
    mek_template(r, w, 0)
    end = mek_json(w, 98304)
    if end < 98304:
        return 103
    if end > 106496:
        return 103
    if mek_hash(w, 98304, end - 98304, 1) != 0:
        return 103
    sb_append_digest(w, 120000)
    if mek_root_work(r, w) != 0:
        return 103
    count = mek_template(r, w, 1)
    mek_copy(w, out, 0, 81920, count)
    count = mek_template(r, w, 2)
    mek_copy(w, out, 4096, 81920, count)
    count = mek_template(r, w, 3)
    mek_copy(w, out, 8192, 81920, count)
    return 0
