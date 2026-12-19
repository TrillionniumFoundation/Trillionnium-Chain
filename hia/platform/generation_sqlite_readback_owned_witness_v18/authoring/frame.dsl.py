def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:
    if length(o) != 16:
        return 109
    fill(o, 0, 16, 0)
    if length(r) < 16:
        return 100
    if gc18_le32(r, 0) != 942752583:
        return 100
    if gc18_le32(r, 12) != 0:
        return 100
    gcn = gc18_le32(r, 4)
    gwb = gc18_le32(r, 8)
    if gcn < 237:
        return 100
    if gcn > 748:
        return 100
    if gwb < 104:
        return 100
    if gwb > 1048576:
        return 100
    if length(r) != 16 + gcn + gwb:
        return 100
    i = 0
    different = 0
    while i < 64:
        different = different | (byte(r, 188 + i) ^ byte(r, 40 + gcn + i))
        i = i + 1
    if different != 0:
        return 123
    gc18_put(o, 0, gcn)
    gc18_put(o, 8, gwb)
    return 0

def gc18_le32(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 4:
        value = value | (byte(r, at + i) << (8 * i))
        i = i + 1
    return value

def gc18_put(o: mutbuf, at: u64, value: u64) -> u64:
    i = 0
    while i < 8:
        store_byte(o, at + i, value >> (8 * i))
        i = i + 1
    return 0
