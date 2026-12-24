def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:
    if length(o) == 32:
        return mco_state_root(r, o, w)
    if length(o) == 128:
        return mcf_probe(r, o, w)
    if length(o) == 8192:
        return mcf_freeze(r, o, w)
    return mco_model_kernel(r, o, w)


def mcf_probe(r: readbuf, out: mutbuf, w: mutbuf) -> u32:
    if length(r) != 0:
        return 103
    if length(w) < 131072:
        return 102
    if mcf_unpack(w, __COMPRESSED__, __RAW__) != 0:
        return 103
    mek_copy(w, out, 0, 24576 + __ROSTER_AT__, 128)
    return 0


def mcf_roster(r: readbuf, w: mutbuf) -> u64:
    mask = rac_read_le(r, 1800, 8)
    if mask > 15:
        return 103
    index = 0
    count = 0
    excluded = 0
    while index < 4:
        at = 24576 + __ROSTER_AT__ + index * 32
        same = 1
        i = 0
        while i < 32:
            if byte(r, 160 + i) != byte(w, at + i):
                same = 0
            i = i + 1
        if same == 0:
            if count >= 3:
                return 103
            mek_move(w, 120640 + count * 32, at, 32)
            count = count + 1
            if (mask & (1 << index)) != 0:
                excluded = excluded + 1
                if excluded == 1:
                    mek_move(w, 120736, at, 32)
        index = index + 1
    if count != 3:
        return 103
    if excluded > 1:
        return 1301
    return excluded


def mcf_unhex(r: readbuf, w: mutbuf, source: u64, target: u64) -> u64:
    i = 0
    while i < 64:
        v = byte(r, source + i)
        if all_bits(v >= 48, v <= 57):
            v = v - 48
        else:
            if any_bits(v < 97, v > 102):
                return 103
            v = v - 87
        if i % 2 == 0:
            store_byte(w, target + i // 2, v << 4)
        else:
            store_byte(w, target + i // 2, byte(w, target + i // 2) | v)
        i = i + 1
    return 0


def mcf_generation(r: readbuf, w: mutbuf) -> u64:
    mek_move(w, 120256, 24576 + __GENERATION_AT__, __GENERATION_BYTES__)
    i = 0
    while i < 6:
        target = 120256 + __GENERATION_BYTES__ + i * 36
        mek_put(w, target, 32, 4)
        if i < 3:
            mek_take(r, w, target + 4, 64 + i * 32, 32)
        else:
            if i < 5:
                mek_move(w, target + 4, 24576 + __HASHES_AT__ + (i - 3) * 32, 32)
            else:
                mek_take(r, w, target + 4, 266, 32)
        i = i + 1
    target = 120256 + __GENERATION_BYTES__ + 216
    mek_put(w, target, 8, 4)
    tr_put(w, target + 4, rac_read_le(r, 32, 8) // 128)
    if tr_sha_init(w) != 0:
        return 103
    if tr_sha_update_work(w, 120256, __GENERATION_BYTES__ + 228) != 0:
        return 103
    if tr_sha_final(w) != 0:
        return 103
    sb_append_digest(w, 120800)
    return 0


def mcf_template(r: readbuf, w: mutbuf, kind: u64) -> u64:
    row = 24576 + kind * 24
    source = mek_read(w, row, 4)
    count = mek_read(w, row + 4, 4)
    mek_move(w, 81920, 24576 + source, count)
    mek_patch(r, w, mek_read(w, row + 8, 4), mek_read(w, row + 12, 4))
    return count


def mcf_json(w: mutbuf, kind: u64) -> u64:
    row = 24576 + kind * 24
    source = mek_read(w, row + 16, 4)
    count = mek_read(w, row + 20, 4)
    target = 98304
    i = 0
    while i < count:
        row = 24576 + source + i * 12
        style = mek_read(w, row, 4)
        at = mek_read(w, row + 4, 4)
        size = mek_read(w, row + 8, 4)
        if style == 2:
            target = mek_number(w, target, tr_get(w, 81920 + at))
        else:
            base = 24576 if style == 0 else 81920
            mek_move(w, target, base + at, size)
            target = target + size
        i = i + 1
    return target


def mcf_freeze(r: readbuf, out: mutbuf, w: mutbuf) -> u32:
    if length(r) != 2048:
        return 103
    if length(w) < 131072:
        return 102
    height = rac_read_le(r, 32, 8)
    if height % 128 > 15:
        return 1300
    if mcf_unpack(w, __COMPRESSED__, __RAW__) != 0:
        return 103
    disqualified = mcf_roster(r, w)
    if disqualified > 1:
        return u32(disqualified)
    if mcf_unhex(r, w, __DIGEST_INPUT__, 120864) != 0:
        return 103
    if mcf_unhex(r, w, __ROOT_WORK_INPUT__, 120896) != 0:
        return 103
    if mcf_unhex(r, w, __SOURCE_INPUT__, 120928) != 0:
        return 103
    tr_put(w, 120960, rac_read_le(r, __SCORE_INPUT__, 8))
    generation = height // 128
    start = generation * 128
    tr_put(w, 120992, start)
    tr_put(w, 121000, start + 15)
    tr_put(w, 121008, start + 31)
    tr_put(w, 121016, start + 47)
    tr_put(w, 121024, start + 56)
    tr_put(w, 121032, generation)
    if mcf_generation(r, w) != 0:
        return 103
    mcf_template(r, w, disqualified * 2)
    end = mcf_json(w, disqualified * 2)
    if any_bits(end < 98304, end > 106496):
        return 103
    mek_move(w, 120256, 24576 + __ROUND_AT__, __ROUND_BYTES__)
    mek_put(w, 120256 + __ROUND_BYTES__, end - 98304, 4)
    if tr_sha_init(w) != 0:
        return 103
    if tr_sha_update_work(w, 120256, __ROUND_BYTES__ + 4) != 0:
        return 103
    if tr_sha_update_work(w, 98304, end - 98304) != 0:
        return 103
    if tr_sha_final(w) != 0:
        return 103
    sb_append_digest(w, 120832)
    count = mcf_template(r, w, disqualified * 2 + 1)
    mek_copy(w, out, 0, 81920, count)
    return 0
