def f0(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    if length(wire) >= 8:
        if ev_r(wire, 0, 8) == 3544385890267710285:
            return mc_candidate(wire, out, heap)
    return mc_model(wire, out, heap)


def mc_candidate(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    if length(heap) < 4096:
        return 6
    if length(out) < 64:
        return 6
    if ev_g(heap, 0) == 0:
        fill(heap, 0, 4096, 0)
        ev_p(heap, 0, 3553411871817094739)
        ev_p(heap, 8, 4096)
        ev_p(heap, 48, 1)
    if ev_g(heap, 0) != 3553411871817094739:
        return 6
    if ev_g(heap, 72) != 0:
        return 6
    if ev_g(heap, 64) == 18446744073709551615:
        return 6
    phase = ev_g(heap, 112)
    if phase == 2:
        return ms_after_load(wire, out, heap)
    if phase == 3:
        return mc_after_binding(wire, out, heap)
    if phase == 4:
        return ma_after_candidate_load(wire, out, heap)
    if phase != 0:
        return 6
    return mc_begin(wire, out, heap)


def mc_after_binding(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    status = ev_g(heap, 136)
    if status == 18446744073709551615:
        return 6
    if status != 0:
        return ms_finish(wire, out, heap, 1000 + status, 0)
    return ma_admit_bound(wire, out, heap)


def mc_begin(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    if mc_frame(wire) != 1:
        return eo_reply(wire, out, heap, 64, 0, 0)
    obj = eo_find(heap, ev_r(wire, 16, 8))
    if obj == 0:
        return eo_reply(wire, out, heap, 65, 0, 0)
    if ev_g(heap, obj + 8) != 1:
        if ev_g(heap, obj + 8) != 2:
            return eo_reply(wire, out, heap, 68, 0, 0)
    if ev_g(heap, obj + 8) == 1:
        if ev_g(heap, obj + 32) != 0:
            return eo_reply(wire, out, heap, 66, 0, 0)
    if length(wire) < 466:
        return eo_reply(wire, out, heap, 1100, 0, 0)
    if ma_decode(wire) != 0:
        return eo_reply(wire, out, heap, 1100, 0, 0)
    if length(out) < 7950:
        ev_p(heap, 88, 7950)
        return 3
    return mc_allocate(wire, out, heap, obj)


def mc_allocate(wire: readbuf, out: mutbuf, heap: mutbuf, obj: u64) -> u32:
    top = ev_g(heap, 8)
    if top > length(heap):
        return 6
    budget = mc_budget(heap, obj)
    if budget > 18446744073709551615 - top:
        return eo_reply(wire, out, heap, 72, 0, 0)
    if length(heap) - top < budget:
        ev_p(heap, 80, top + budget)
        return 2
    return mc_allocated(wire, out, heap, obj)


def mc_allocated(wire: readbuf, out: mutbuf, heap: mutbuf, obj: u64) -> u32:
    blocks = ev_g(heap, 32)
    objects = ev_g(heap, 104)
    stage = eh_alloc(heap, 65536)
    if stage == 0:
        return 6
    fill(heap, stage, 65536, 0)
    ev_p(heap, 152, stage)
    ev_p(heap, 272, blocks)
    ev_p(heap, 280, objects)
    return mc_start(wire, out, heap, obj, stage)


def mc_start(wire: readbuf, out: mutbuf, heap: mutbuf, obj: u64, stage: u64) -> u32:
    status = mc_prefix_guard(wire, heap, obj, stage)
    if status != 0:
        return ms_finish(wire, out, heap, status, 0)
    em_drop_values(heap, stage + 44800)
    status = ma_preflight(wire)
    if status != 0:
        return ms_finish(wire, out, heap, status, 0)
    status = ms_material(wire, heap, obj, stage)
    if status != 0:
        return ms_finish(wire, out, heap, status, 0)
    ev_p(heap, 112, 2)
    ev_p(heap, 120, stage)
    ev_p(heap, 128, 18648)
    ev_p(heap, 136, 18446744073709551615)
    ev_p(heap, 144, 9014)
    ev_p(heap, 256, stage + 18648)
    ev_p(heap, 264, 7790)
    return 5


def mc_frame(wire: readbuf) -> u64:
    if length(wire) < 224:
        return 0
    if length(wire) > 2032:
        return 0
    if ev_r(wire, 8, 8) != 31:
        return 0
    if ev_r(wire, 48, 8) != length(wire) - 64:
        return 0
    return 1


def mc_budget(heap: mutbuf, obj: u64) -> u64:
    if ev_g(heap, obj + 8) == 1:
        return 196608
    original = ms_map_budget(heap, ev_g(heap, obj + 32) + 64)
    writes = ms_map_budget(heap, obj + 64)
    if original > 1537228672809112917:
        return 18446744073709551615
    budget = 196608 + original * 12
    if writes > (18446744073709551615 - budget) // 6:
        return 18446744073709551615
    return budget + writes * 6


def mc_prefix_guard(wire: readbuf, heap: mutbuf, obj: u64, stage: u64) -> u64:
    key = stage + 44064
    ms_literal_current(heap, key)
    current = ms_get(wire, heap, obj, key, 13)
    if current == 0:
        return 1101
    if byte(heap, current) != 6:
        return 1101
    return mc_history(wire, heap, obj, stage, current)


def mc_history(wire: readbuf, heap: mutbuf, obj: u64, stage: u64, current: u64) -> u64:
    key = stage + 44064
    mc_contribution_key(heap, key)
    mapping = ms_scan(wire, heap, obj, key, 13, stage + 44800)
    if mapping == 0:
        return 73
    if mc_count(wire, heap, mapping, key) >= ev_r(wire, 24, 8):
        return 1103
    status = mc_validate(wire, heap, mapping, key, current)
    if status != 0:
        return status
    ma_hash_input(wire, heap, 394, key + 13)
    if ms_get(wire, heap, obj, key, 77) != 0:
        return 1105
    return 0


def mc_count(wire: readbuf, heap: mutbuf, mapping: u64, key: u64) -> u64:
    node = em_lower(wire, heap, mapping, 1, key, 13)
    count = 0
    while node != 0:
        if em_prefix(wire, heap, node, 1, key, 13) != 1:
            return count
        count = count + 1
        node = em_next(heap, node)
    return count


def mc_validate(wire: readbuf, heap: mutbuf, mapping: u64, key: u64, current: u64) -> u64:
    node = em_lower(wire, heap, mapping, 1, key, 13)
    active = 0
    while node != 0:
        if em_prefix(wire, heap, node, 1, key, 13) != 1:
            node = 0
        else:
            value = ev_g(heap, node + 32)
            if value == 0:
                return 73
            status = mc_active(wire, heap, value + 36, current)
            if status > 1:
                return status
            active = active + status
            node = em_next(heap, node)
    if active >= ev_r(wire, 40, 8):
        return 1104
    return 0


def mc_active(wire: readbuf, heap: mutbuf, value: u64, current: u64) -> u64:
    field = mc_field(heap, value, 1)
    if field == 0:
        return 1101
    if byte(heap, field) != 6:
        return 1101
    submitted = ev_r(wire, 32, 8)
    field = mc_field(heap, value, 2)
    if field != 0:
        if byte(heap, field) != 3:
            return 1102
        submitted = ev_g(heap, field + 5)
    return mc_active_parent(wire, heap, value, current, submitted)


def mc_active_parent(wire: readbuf, heap: mutbuf, value: u64, current: u64, submitted: u64) -> u64:
    parent = mc_field(heap, value, 3)
    if parent == 0:
        return 1101
    if byte(heap, parent) != 6:
        return 1101
    if ev_g32(heap, parent + 1) != ev_g32(heap, current + 1):
        return 0
    if ev_same(heap, parent + 5, current + 5, ev_g32(heap, parent + 1)) != 1:
        return 0
    round = 0
    field = mc_field(heap, value, 4)
    if field != 0:
        if byte(heap, field) != 3:
            return 1102
        round = ev_g(heap, field + 5)
    if round != ev_r(wire, 32, 8) // 128:
        return 0
    return mc_active_status(wire, heap, value, submitted)


def mc_active_status(wire: readbuf, heap: mutbuf, value: u64, submitted: u64) -> u64:
    kind = mc_status(heap, mc_field(heap, value, 1))
    if kind == 0:
        return 0
    if kind == 2:
        field = mc_field(heap, value, 5)
        if field == 0:
            return 1101
        if byte(heap, field) != 3:
            return 1102
        if ev_g(heap, field + 5) == 0:
            return 0
    return mc_lifetime(wire, submitted)


def mc_lifetime(wire: readbuf, submitted: u64) -> u64:
    lifetime = ev_r(wire, 56, 8)
    if submitted > 18446744073709551615 - lifetime:
        return 1102
    if ev_r(wire, 32, 8) > submitted + lifetime:
        return 0
    return 1


def mc_field(heap: mutbuf, value: u64, kind: u64) -> u64:
    if byte(heap, value) != 8:
        return 0
    count = ev_g32(heap, value + 5)
    cursor = value + 9
    i = 0
    while i < count:
        size = ev_g32(heap, cursor)
        key = cursor + 4
        atom = key + size
        if mc_name(heap, key, size) == kind:
            return atom
        cursor = atom + 5 + ev_g32(heap, atom + 1)
        i = i + 1
    return 0


def mc_name(heap: mutbuf, key: u64, size: u64) -> u64:
    if size == 6:
        if ms_le(heap, key, 6) == 126948300911731:
            return 1
        if ms_le(heap, key, 6) == 128017497219440:
            return 3
    if size == 5:
        if ms_le(heap, key, 5) == 435711599475:
            return 5
    if size == 16:
        if ms_le(heap, key, 8) == 7310596091284714867:
            if ms_le(heap, key + 8, 8) == 8388068008348114788:
                return 2
        if ms_le(heap, key, 8) == 7598543892948088179:
            if ms_le(heap, key + 8, 8) == 7236850772751642223:
                return 4
    return 0


def mc_status(heap: mutbuf, value: u64) -> u64:
    if ev_g32(heap, value + 1) != 9:
        return 0
    if ms_le(heap, value + 5, 8) == 7310596091284714867:
        if byte(heap, value + 13) == 100:
            return 1
    if ms_le(heap, value + 5, 8) == 7310575252086552165:
        if byte(heap, value + 13) == 100:
            return 2
    return 0


def mc_contribution_key(heap: mutbuf, target: u64) -> u64:
    ms_putn(heap, target, 8458438990455795555, 8)
    ms_putn(heap, target + 8, 250960898420, 5)
    return 0
