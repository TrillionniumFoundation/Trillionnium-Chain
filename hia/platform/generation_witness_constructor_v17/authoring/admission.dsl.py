def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:
    if length(o) != 132:
        return 109
    fill(o, 0, 132, 0)
    if length(r) != 8360:
        return 100
    if gw17_le64(r, 0) != ADMISSION_MAGIC:
        return 100
    if gw17_le64(r, 168) != BINDING_RESPONSE_MAGIC:
        return 100
    if gw17_le64(r, 176) != 0:
        return 100
    if gw17_le64(r, 184) != 4071:
        return 100
    if gw17_equal(r, 8, 192, 64) == 0:
        return 114
    if gw17_equal(r, 72, 256, 32) == 0:
        return 112
    if gw17_equal(r, 104, 288, 32) == 0:
        return 113
    if gw17_equal(r, 136, 288, 32) == 0:
        return 105
    store_byte(o, 0, 87)
    store_byte(o, 1, 67)
    store_byte(o, 2, 78)
    store_byte(o, 3, 49)
    gw17_copy(r, 192, o, 4, 64)
    gw17_copy(r, 288, o, 68, 32)
    gw17_copy(r, 136, o, 100, 32)
    return 0


def gw17_le64(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(r, at + i) << (8 * i))
        i = i + 1
    return value


def gw17_equal(r: readbuf, left: u64, right: u64, count: u64) -> u64:
    difference = 0
    i = 0
    while i < count:
        difference = difference | (byte(r, left + i) ^ byte(r, right + i))
        i = i + 1
    if difference != 0:
        return 0
    return 1


def gw17_copy(r: readbuf, source: u64, o: mutbuf, destination: u64, count: u64) -> u64:
    i = 0
    while i < count:
        store_byte(o, destination + i, byte(r, source + i))
        i = i + 1
    return 0
