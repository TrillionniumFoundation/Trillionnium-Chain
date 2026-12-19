def f0(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    if length(wire) >= 16:
        if ev_r(wire, 0, 8) == 3544385890267710285:
            if ev_r(wire, 8, 8) == 32:
                if length(heap) >= 4096:
                    if ev_g(heap, 512) != 0:
                        return mea_resume(wire, out, heap)
            return mc_candidate(wire, out, heap)
    return mc_model(wire, out, heap)


def mc_frame(wire: readbuf) -> u64:
    if length(wire) < 224:
        return 0
    if length(wire) > 2032:
        return 0
    if ev_r(wire, 8, 8) != 31:
        if ev_r(wire, 8, 8) != 32:
            return 0
    if ev_r(wire, 48, 8) != length(wire) - 64:
        return 0
    return 1


def ma_finish_admit(wire: readbuf, out: mutbuf, heap: mutbuf, obj: u64, stage: u64) -> u32:
    key = stage + 44064
    ma_literal_update(heap, key)
    ms_hex_write(heap, stage + 36240, key + 17)
    ma_update_value(wire, heap, stage + 45056)
    ma_put(wire, heap, obj, key, 81, stage + 45056)
    ma_receipt_value(wire, heap, stage + 45056)
    size = ev_g(heap, stage + 45064)
    ms_copy_out(out, heap, 64, stage + 45088, size)
    if ev_r(wire, 8, 8) == 32:
        return mea_start(wire, out, heap, obj, stage)
    return ms_finish(wire, out, heap, 0, size)


def mea_start(wire: readbuf, out: mutbuf, heap: mutbuf, obj: u64, stage: u64) -> u32:
    em_drop_values(heap, stage + 44800)
    em_drop_values(heap, stage + 44848)
    fill(heap, stage + 64000, 1024, 0)
    ev_p(heap, 512, 10)
    return mea_reserve(wire, out, heap)


def mea_resume(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    phase = ev_g(heap, 512)
    if phase == 10:
        return mea_reserve(wire, out, heap)
    if phase == 20:
        return mea_reserve(wire, out, heap)
    if ev_g(heap, 136) == 18446744073709551615:
        return 6
    if phase == 1:
        return mea_policy_done(wire, out, heap)
    if phase == 2:
        return mea_loaded(wire, out, heap)
    if phase == 3:
        return mea_scored(wire, out, heap)
    if phase == 4:
        return mea_finish(wire, out, heap)
    return 6


def mea_reserve(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    stage = ev_g(heap, 152)
    obj = eo_find(heap, ev_r(wire, 16, 8))
    needed = mc_budget(heap, obj)
    if ev_g(heap, 512) == 20:
        quota = ev_g(heap, stage + 64208)
        if quota != 0:
            size = ev_g(heap, quota + 24) + ev_g(heap, quota + 16) * 40
            if size > (18446744073709551615 - needed) // 2:
                return mea_refuse(wire, out, heap, 72)
            needed = needed + size * 2
    top = ev_g(heap, 8)
    if needed > 18446744073709551615 - top:
        return mea_refuse(wire, out, heap, 72)
    if top + needed > length(heap):
        ev_p(heap, 80, top + needed)
        return 2
    if ev_g(heap, 512) == 20:
        ev_p(heap, stage + 64224, 0)
        return mea_load(wire, out, heap)
    ev_take(wire, heap, stage + 45056, 128, 32)
    ev_take(wire, heap, stage + 45088, 160, 32)
    return mea_call(heap, stage + 45056, 64, stage + 55296, 256, 1)


def mea_call(heap: mutbuf, input: u64, size: u64, output: u64, capacity: u64, phase: u64) -> u32:
    ev_p(heap, 512, phase)
    ev_p(heap, 112, 2)
    ev_p(heap, 120, input)
    ev_p(heap, 128, size)
    ev_p(heap, 136, 18446744073709551615)
    ev_p(heap, 144, 131072)
    ev_p(heap, 256, output)
    ev_p(heap, 264, capacity)
    return 5


def mea_policy_done(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    status = ev_g(heap, 136)
    if status != 0:
        if status == 1202:
            return mea_refuse(wire, out, heap, status)
        return mea_refuse(wire, out, heap, 73)
    stage = ev_g(heap, 152)
    obj = eo_find(heap, ev_r(wire, 16, 8))
    ev_move(heap, stage + 64000, stage + 55296, 160)
    size = mea_key(wire, heap, stage, 0)
    quota = ms_get(wire, heap, obj, stage + 44064, size)
    if quota != 0:
        field = mea_intakes(heap, quota)
        if field == 0:
            return mea_refuse(wire, out, heap, 1200)
        if byte(heap, field) != 3:
            return mea_refuse(wire, out, heap, 1200)
        if ev_g(heap, field + 5) >= 4:
            return mea_refuse(wire, out, heap, 1203)
        ev_p(heap, stage + 64208, quota - 36)
        ev_p(heap, stage + 64216, field + 5 - (quota - 36))
    ev_p(heap, 512, 20)
    return mea_reserve(wire, out, heap)


def mea_intakes(heap: mutbuf, value: u64) -> u64:
    if byte(heap, value) != 8:
        return 0
    count = ev_g32(heap, value + 5)
    cursor = value + 9
    i = 0
    while i < count:
        size = ev_g32(heap, cursor)
        key = cursor + 4
        atom = key + size
        if size == 7:
            if ms_le(heap, key, 7) == __INTAKES__:
                return atom
        cursor = atom + 5 + ev_g32(heap, atom + 1)
        i = i + 1
    return 0


def mea_key(wire: readbuf, heap: mutbuf, stage: u64, evidence: u64) -> u64:
    key = stage + 44064
    if evidence == 1:
        ms_putn(heap, key, __EVIDENCE0__, 8)
        ms_putn(heap, key + 8, __EVIDENCE1__, 8)
        ms_putn(heap, key + 16, __EVIDENCE2__, 2)
        ma_hash_input(wire, heap, 394, key + 18)
        return 82
    ms_putn(heap, key, __SOURCE0__, 8)
    ms_putn(heap, key + 8, __SOURCE1__, 8)
    round = ev_r(wire, 458, 8)
    count = 0
    more = 1
    while more == 1:
        store_byte(heap, key + 192 + count, 48 + round % 10)
        round = round // 10
        count = count + 1
        if round == 0:
            more = 0
    i = 0
    while i < count:
        store_byte(heap, key + 16 + i, byte(heap, key + 192 + count - i - 1))
        i = i + 1
    store_byte(heap, key + 16 + count, 58)
    ms_hex_write(heap, stage + 64000, key + 17 + count)
    return 81 + count


def mea_load(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    stage = ev_g(heap, 152)
    index = ev_g(heap, stage + 64224)
    obj = eo_find(heap, ev_r(wire, 16, 8))
    em_drop_values(heap, stage + 44800)
    em_drop_values(heap, stage + 44848)
    if index == 0:
        ev_take(wire, heap, stage + 44448, 330, 32)
    else:
        if index == 1:
            ev_take(wire, heap, stage + 44448, 298, 32)
        else:
            if index > 5:
                return 6
            ev_move(heap, stage + 44448, stage + 64032 + (index - 2) * 32, 32)
    status = ms_load_artifact(wire, heap, obj, stage)
    if status != 0:
        return mea_refuse(wire, out, heap, status)
    return mea_call(heap, stage, 18648, stage + 18648, 7790, 2)


def mea_loaded(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    status = ev_g(heap, 136)
    if status != 0:
        if status <= 10:
            return mea_refuse(wire, out, heap, status + 203)
        return mea_refuse(wire, out, heap, 73)
    stage = ev_g(heap, 152)
    index = ev_g(heap, stage + 64224)
    size = 7758 if ev_g(heap, 160) == 3 else 7756
    if index == 0:
        ev_move(heap, stage + 26440, stage + 18680, size)
        ev_p(heap, stage + 64240, size)
        ev_p(heap, stage + 64224, 1)
        return mea_load(wire, out, heap)
    if index == 1:
        ev_move(heap, stage + 36176, stage + 18680, size)
        ev_p(heap, stage + 64248, size)
        ev_p(heap, stage + 64224, 0)
        return mea_call(heap, stage + 26440, ev_g(heap, stage + 64240), stage + 55296, 16, 3)
    return mea_call(heap, stage + 18680, size, stage + 55296, 16, 3)


def mea_scored(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    if ev_g(heap, 136) != 0:
        return mea_refuse(wire, out, heap, 73)
    stage = ev_g(heap, 152)
    if ev_g(heap, stage + 55296) != __TASKS__:
        return mea_refuse(wire, out, heap, 73)
    index = ev_g(heap, stage + 64224)
    correct = ev_g(heap, stage + 55304)
    if correct > __TASKS__:
        return mea_refuse(wire, out, heap, 73)
    ev_p(heap, stage + 64160 + index * 8, correct)
    if index == 0:
        ev_p(heap, stage + 64224, 1)
        return mea_call(heap, stage + 36176, ev_g(heap, stage + 64248), stage + 55296, 16, 3)
    if index < 5:
        ev_p(heap, stage + 64224, index + 1)
        return mea_load(wire, out, heap)
    return mea_record_input(wire, out, heap)


def mea_record_input(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    stage = ev_g(heap, 152)
    fill(heap, stage, 1024, 0)
    size = length(wire) if length(wire) < 512 else 512
    ev_take(wire, heap, stage, 0, size)
    ev_move(heap, stage + 512, stage + 64000, 160)
    ev_move(heap, stage + 672, stage + 64160, 48)
    return mea_call(heap, stage, 1024, stage + 49152, 12288, 4)


def mea_finish(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    if ev_g(heap, 136) != 0:
        return mea_refuse(wire, out, heap, 73)
    stage = ev_g(heap, 152)
    obj = eo_find(heap, ev_r(wire, 16, 8))
    key = stage + 44064
    size = mea_key(wire, heap, stage, 1)
    if ms_get(wire, heap, obj, key, size) != 0:
        return mea_refuse(wire, out, heap, 1204)
    quota = ev_g(heap, stage + 64208)
    temporary = 0
    staged = stage + 57344
    if quota != 0:
        extent = ev_g(heap, quota + 24) + ev_g(heap, quota + 16) * 40
        temporary = eh_alloc(heap, extent)
        if temporary == 0:
            return 6
        ev_move(heap, temporary, quota, extent)
        ev_p(heap, temporary, 1)
        field = ev_g(heap, stage + 64216)
        ev_p(heap, temporary + field, ev_g(heap, temporary + field) + 1)
        staged = temporary
    size = mea_key(wire, heap, stage, 0)
    ma_put(wire, heap, obj, key, size, staged)
    if temporary != 0:
        eh_free(heap, temporary)
    size = mea_key(wire, heap, stage, 1)
    ma_put(wire, heap, obj, key, size, stage + 49152)
    size = ev_g(heap, stage + 53256)
    ms_copy_out(out, heap, 64, stage + 53280, size)
    ev_p(heap, 512, 0)
    return ms_finish(wire, out, heap, 0, size)


def mea_refuse(wire: readbuf, out: mutbuf, heap: mutbuf, status: u64) -> u32:
    ev_p(heap, 512, 0)
    return ms_finish(wire, out, heap, status, 0)
