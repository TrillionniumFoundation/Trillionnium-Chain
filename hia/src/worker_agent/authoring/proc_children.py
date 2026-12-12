def f0(wire: readbuf, out: mutbuf, work: mutbuf) -> u32:
    size = length(wire)
    if size > 1048576:
        return 100
    if value_utf8(wire, 0, size) != 1:
        return 1
    counts = wpc_validate(wire, size)
    error = counts >> 60
    if error != 0:
        return error
    small = (counts >> 30) & 1073741823
    large = counts & 1073741823
    small_bound = small
    if small_bound > 10000:
        small_bound = 10000
    bits = 0
    if small != 0:
        bits = 1250
    if length(out) < 8 + (small_bound + large) * 4:
        return 102
    if length(work) < bits + large * 4:
        return 103
    wpc_collect(wire, work, size, bits)
    wpc_sort(work, bits, large)
    wpc_publish(out, work, bits, large)
    return 0


def wpc_validate(wire: readbuf, size: u64) -> u64:
    position = 0
    small = 0
    large = 0
    while position < size:
        token = wpc_token(wire, position, size)
        begin = token >> 32
        end = token & 4294967295
        if begin == end:
            break
        parsed = wpc_number(wire, begin, end)
        code = parsed >> 32
        if code != 0:
            return code << 60
        value = parsed & 4294967295
        if value < 10000:
            small = small + 1
        else:
            large = large + 1
        position = end
    return (small << 30) | large


def wpc_collect(wire: readbuf, work: mutbuf, size: u64, bits: u64) -> u64:
    fill(work, 0, bits, 0)
    position = 0
    stored = 0
    while position < size:
        token = wpc_token(wire, position, size)
        begin = token >> 32
        end = token & 4294967295
        if begin == end:
            break
        value = wpc_number(wire, begin, end) & 4294967295
        if value < 10000:
            offset = value // 8
            mask = 1 << (value % 8)
            store_byte(work, offset, byte(work, offset) | mask)
        else:
            wpc_put(work, bits + stored * 4, value, 4)
            stored = stored + 1
        position = end
    return 0


def wpc_sort(work: mutbuf, base: u64, count: u64) -> u64:
    start = count // 2
    while start > 0:
        start = start - 1
        wpc_sift(work, base, count, start)
    end = count
    while end > 1:
        end = end - 1
        wpc_swap(work, base, 0, end)
        wpc_sift(work, base, end, 0)
    return 0


def wpc_sift(work: mutbuf, base: u64, count: u64, root: u64) -> u64:
    while root * 2 + 1 < count:
        child = root * 2 + 1
        right = child + 1
        if right < count:
            if wpc_get(work, base + right * 4) > wpc_get(work, base + child * 4):
                child = right
        if wpc_get(work, base + root * 4) >= wpc_get(work, base + child * 4):
            return 0
        wpc_swap(work, base, root, child)
        root = child
    return 0


def wpc_swap(work: mutbuf, base: u64, left: u64, right: u64) -> u64:
    first = wpc_get(work, base + left * 4)
    second = wpc_get(work, base + right * 4)
    wpc_put(work, base + left * 4, second, 4)
    wpc_put(work, base + right * 4, first, 4)
    return 0


def wpc_publish(out: mutbuf, work: mutbuf, bits: u64, large: u64) -> u64:
    count = 0
    value = 0
    if bits != 0:
        while value < 10000:
            if byte(work, value // 8) & (1 << (value % 8)) != 0:
                wpc_put(out, 8 + count * 4, value, 4)
                count = count + 1
            value = value + 1
    index = 0
    previous = 0
    while index < large:
        current = wpc_get(work, bits + index * 4)
        if any_bits(index == 0, current != previous):
            wpc_put(out, 8 + count * 4, current, 4)
            count = count + 1
        previous = current
        index = index + 1
    wpc_put(out, 0, count, 8)
    return 0


def wpc_put(target: mutbuf, offset: u64, value: u64, width: u64) -> u64:
    index = 0
    while index < width:
        store_byte(target, offset + index, value & 255)
        value = value >> 8
        index = index + 1
    return 0


def wpc_get(source: mutbuf, offset: u64) -> u64:
    result = 0
    index = 0
    while index < 4:
        result = result | (byte(source, offset + index) << (index * 8))
        index = index + 1
    return result
