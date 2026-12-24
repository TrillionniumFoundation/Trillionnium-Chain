def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:
    if length(r) != 65536:
        return 100
    if length(o) != 72:
        return 102
    if gm22_checkpoint_le64(r, 0) != 2:
        return 107
    if gm22_checkpoint_le64(r, 8) != 2:
        return 107
    if gm22_checkpoint_le64(r, 16) != 0:
        return 107
    if gm22_checkpoint_le64(r, 24) != 0:
        return 107
    if gm22_checkpoint_le64(r, 32) != 198:
        return 107
    if gm22_checkpoint_le64(r, 40) != 0:
        return 107
    if gm22_checkpoint_le64(r, 48) != 1:
        return 107
    sequence = 0
    root = 0
    i = 0
    while i < 8:
        sequence = (sequence << 8) | byte(r, 64 + i)
        i = i + 1
    if sequence == 0:
        return 107
    i = 0
    while i < 64:
        root = root | byte(r, 72 + i)
        if byte(r, 208 + i) != byte(r, 684 + i):
            return 113
        i = i + 1
    if root == 0:
        return 107
    i = 0
    while i < 72:
        store_byte(o, i, byte(r, 64 + i))
        i = i + 1
    return 0

def gm22_checkpoint_le64(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(r, at + i) << (8 * i))
        i = i + 1
    return value
