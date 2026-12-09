def mcf_start(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    ev_p(heap, 512, 30)
    return mea_reserve(wire, out, heap)


def mcf_scan(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    if ev_g(heap, 136) != 0:
        return mea_refuse(wire, out, heap, 73)
    stage = ev_g(heap, 152)
    obj = eo_find(heap, ev_r(wire, 16, 8))
    key = stage + 44064
    em_drop_values(heap, stage + 44800)
    ms_putn(heap, key, 7598805628238263909, 8)
    ms_putn(heap, key + 8, 8462672071295331951, 8)
    ms_putn(heap, key + 16, 4207599455235042401, 8)
    mapping = ms_scan(wire, heap, obj, key, 24, stage + 44800)
    if mapping == 0:
        return mea_refuse(wire, out, heap, 73)
    mask = 0
    i = 0
    while i < 4:
        ms_hex_write(heap, stage + 64000 + i * 32, key + 24)
        if em_find(wire, heap, mapping, 1, key, 88) != 0:
            mask = mask | (1 << i)
        i = i + 1
    fill(heap, stage, 2048, 0)
    size = length(wire) if length(wire) < 512 else 512
    ev_take(wire, heap, stage, 0, size)
    ev_move(heap, stage + 512, stage + 53280, __INPUT_WIRE_BYTES__)
    ev_p(heap, stage + 1800, mask)
    em_drop_values(heap, stage + 44800)
    return mea_call(heap, stage, 2048, stage + 49152, 8192, 6)


def mcf_finish(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    status = ev_g(heap, 136)
    if status != 0:
        if any_bits(status == 1300, status == 1301):
            return mea_refuse(wire, out, heap, status)
        return mea_refuse(wire, out, heap, 73)
    stage = ev_g(heap, 152)
    obj = eo_find(heap, ev_r(wire, 16, 8))
    key = stage + 44064
    mc_contribution_key(heap, key)
    ma_hash_input(wire, heap, 394, key + 13)
    if ma_put(wire, heap, obj, key, 77, stage + 49152) != 0:
        return mea_refuse(wire, out, heap, 73)
    size = ev_g(heap, stage + 49160)
    ms_copy_out(out, heap, 64, stage + 49184, size)
    ev_p(heap, 512, 0)
    return ms_finish(wire, out, heap, 0, size)
