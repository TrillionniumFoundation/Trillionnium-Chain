def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:
    if length(o) != 8192:
        return 109
    if length(w) != 131328:
        return 109
    fill(o, 0, 8192, 0)
    if length(r) < 16:
        return 100
    if length(r) > 1048576:
        return 100
    if gb15_le64(r, 0) != REQUEST_MAGIC:
        return 100
    mode = gb15_le64(r, 8)
    if mode == 0:
        return gb15_binding(r, o, w)
    if mode == 1:
        return gb15_writer_pin(r, o)
    return 100


def gb15_binding(r: readbuf, o: mutbuf, w: mutbuf) -> u32:
    if length(r) < 104:
        return 100
    generation = gb15_be64(r, 16)
    if generation == 0:
        return 101
    if generation > 9223372036854775807:
        return 101
    nonzero = 0
    i = 0
    while i < 64:
        nonzero = nonzero | byte(r, 24 + i)
        i = i + 1
    if nonzero == 0:
        return 101
    witness_length = gb15_le64(r, 88)
    writer_length = gb15_le64(r, 96)
    remaining = length(r) - 104
    if witness_length > remaining:
        return 100
    if writer_length != remaining - witness_length:
        return 100
    fill(w, 0, 131328, 0)
    witness_status = pf_key_id(r, 104, witness_length, w)
    if witness_status == 10:
        return 102
    if witness_status != 0:
        return 106
    i = 0
    while i < 32:
        store_byte(w, 8192 + i, byte(w, 1168 + i))
        i = i + 1
    writer_status = pf_key_id(r, 104 + witness_length, writer_length, w)
    if writer_status == 10:
        return 103
    if writer_status != 0:
        return 106
    i = 0
    difference = 0
    while i < 32:
        store_byte(w, 8224 + i, byte(w, 1168 + i))
        difference = difference | (byte(w, 8192 + i) ^ byte(w, 8224 + i))
        i = i + 1
    if difference == 0:
        return 104
    gb15_domain(w)
    gb15_copy_read(r, 16, w, 4096 + DOMAIN_SIZE, 72)
    gb15_copy_read(r, 104, w, 4096 + DOMAIN_SIZE + 72, 3948)
    if s512_init(w) != 0:
        return 106
    if s512_update_work(w, 4096, CANONICAL_SIZE) != 0:
        return 106
    if s512_final(w) != 0:
        return 106
    gb15_copy_work(w, 131168, o, 24, 64)
    gb15_copy_work(w, 8192, o, 88, 32)
    gb15_copy_work(w, 8224, o, 120, 32)
    gb15_copy_work(w, 4096, o, 152, CANONICAL_SIZE)
    gb15_publish(o, 0, CANONICAL_SIZE)
    return 0


def gb15_writer_pin(r: readbuf, o: mutbuf) -> u32:
    if length(r) != 80:
        return 100
    difference = 0
    i = 0
    while i < 32:
        difference = difference | (byte(r, 16 + i) ^ byte(r, 48 + i))
        i = i + 1
    if difference != 0:
        return 105
    gb15_publish(o, 1, 0)
    return 0


def gb15_publish(o: mutbuf, mode: u64, canonical_length: u64) -> u64:
    gb15_put64(o, 8, mode)
    gb15_put64(o, 16, canonical_length)
    gb15_put64(o, 0, RESPONSE_MAGIC)
    return 0


def gb15_le64(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(r, at + i) << (i * 8))
        i = i + 1
    return value


def gb15_be64(r: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = (value << 8) | byte(r, at + i)
        i = i + 1
    return value


def gb15_put64(o: mutbuf, at: u64, value: u64) -> u64:
    i = 0
    while i < 8:
        store_byte(o, at + i, value >> (i * 8))
        i = i + 1
    return 0


def gb15_copy_read(r: readbuf, at: u64, o: mutbuf, destination: u64, count: u64) -> u64:
    i = 0
    while i < count:
        store_byte(o, destination + i, byte(r, at + i))
        i = i + 1
    return 0


def gb15_copy_work(w: mutbuf, at: u64, o: mutbuf, destination: u64, count: u64) -> u64:
    i = 0
    while i < count:
        store_byte(o, destination + i, byte(w, at + i))
        i = i + 1
    return 0
