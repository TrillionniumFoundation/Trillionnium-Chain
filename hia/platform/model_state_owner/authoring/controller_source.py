def f0(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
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
        return ms_after_binding(wire, out, heap)
    if phase == 4:
        return ma_after_candidate_load(wire, out, heap)
    if phase != 0:
        return 6
    if ms_frame(wire) != 1:
        return eo_reply(wire, out, heap, 64, 0, 0)
    obj = eo_find(heap, ev_r(wire, 16, 8))
    if obj == 0:
        return eo_reply(wire, out, heap, 65, 0, 0)
    if ev_g(heap, obj + 8) != 1:
        if ev_g(heap, obj + 8) != 2:
            return eo_reply(wire, out, heap, 68, 0, 0)
    if ev_r(wire, 8, 8) == 30:
        if ev_g(heap, obj + 8) == 1:
            if ev_g(heap, obj + 32) != 0:
                return eo_reply(wire, out, heap, 66, 0, 0)
        status = ma_preflight(wire)
        if status != 0:
            return eo_reply(wire, out, heap, status, 0, 0)
    if length(out) < 7950:
        ev_p(heap, 88, 7950)
        return 3
    top = ev_g(heap, 8)
    if top > length(heap):
        return 6
    budget = ms_budget(heap, obj)
    if budget > 18446744073709551615 - top:
        return eo_reply(wire, out, heap, 72, 0, 0)
    if length(heap) - top < budget:
        ev_p(heap, 80, top + budget)
        return 2
    blocks = ev_g(heap, 32)
    objects = ev_g(heap, 104)
    stage = eh_alloc(heap, 65536)
    if stage == 0:
        return 6
    fill(heap, stage, 65536, 0)
    ev_p(heap, 152, stage)
    ev_p(heap, 272, blocks)
    ev_p(heap, 280, objects)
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


def ms_frame(wire: readbuf) -> u64:
    if length(wire) < 224:
        return 0
    if ev_r(wire, 0, 8) != 3544385890267714381:
        return 0
    op = ev_r(wire, 8, 8)
    if op != 28:
        if op != 29:
            if op != 30:
                return 0
    if ev_r(wire, 24, 8) != 0:
        return 0
    if op != 30:
        if ev_r(wire, 32, 8) != 0:
            return 0
    if ev_r(wire, 40, 8) != 0:
        return 0
    if ev_r(wire, 56, 8) != 0:
        return 0
    if ev_r(wire, 48, 8) != length(wire) - 64:
        return 0
    if op == 28:
        if length(wire) != 224:
            return 0
    else:
        if length(wire) < 466:
            return 0
        if length(wire) > 2032:
            return 0
    return 1


def ms_finish(wire: readbuf, out: mutbuf, heap: mutbuf, status: u64, size: u64) -> u32:
    stage = ev_g(heap, 152)
    blocks = ev_g(heap, 272)
    objects = ev_g(heap, 280)
    if stage == 0:
        return 6
    em_drop_values(heap, stage + 44800)
    em_drop_values(heap, stage + 44848)
    eh_free(heap, stage)
    fill(heap, 112, 56, 0)
    fill(heap, 256, 32, 0)
    if ev_g(heap, 32) != blocks:
        return 6
    if ev_g(heap, 104) != objects:
        return 6
    if ev_g(heap, 72) != 0:
        return 6
    return eo_reply(wire, out, heap, status, 0, size)


def ms_budget(heap: mutbuf, obj: u64) -> u64:
    if ev_g(heap, obj + 8) == 1:
        return 196608
    base = ev_g(heap, obj + 32)
    base_bytes = ms_map_budget(heap, base + 64)
    write_bytes = ms_map_budget(heap, obj + 64)
    if base_bytes > 2305843009213669375:
        return 18446744073709551615
    needed = 196608 + base_bytes * 8
    if write_bytes > (18446744073709551615 - needed) // 4:
        return 18446744073709551615
    return needed + write_bytes * 4


def ms_map_budget(heap: mutbuf, mapping: u64) -> u64:
    count = ev_g(heap, mapping + 8)
    keys = ev_g(heap, mapping + 16)
    if count > (18446744073709551615 - keys) // 112:
        return 18446744073709551615
    return count * 112 + keys


def ms_after_load(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    status = ev_g(heap, 136)
    stage = ev_g(heap, 152)
    if status != 0:
        if status <= 10:
            return ms_finish(wire, out, heap, status + 203, 0)
        return ms_finish(wire, out, heap, 73, 0)
    if ev_g(heap, 160) != 3:
        return ms_finish(wire, out, heap, 210, 0)
    if ev_r(wire, 8, 8) == 28:
        ms_copy_out(out, heap, 64, stage + 44416, 32)
        ms_copy_out(out, heap, 96, stage + 18648, 7790)
        return ms_finish(wire, out, heap, 0, 7822)
    extent = length(wire) - 224
    bound = stage + 26440
    ev_take(wire, heap, bound, 224, extent)
    ev_move(heap, bound + extent, stage + 18680, 7758)
    context = bound + extent + 7758
    ev_p(heap, context, 3544385890568853061)
    ev_take(wire, heap, context + 8, 64, 96)
    ev_move(heap, context + 104, stage + 44416, 32)
    ev_take(wire, heap, context + 136, 160, 32)
    ev_p(heap, 112, 3)
    ev_p(heap, 120, bound)
    ev_p(heap, 128, extent + 7926)
    ev_p(heap, 136, 18446744073709551615)
    ev_p(heap, 144, 9200)
    ev_p(heap, 256, stage + 36176)
    ev_p(heap, 264, 7886)
    return 5


def ms_after_binding(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    status = ev_g(heap, 136)
    if status != 0:
        if status == 18446744073709551615:
            return 6
        return ms_finish(wire, out, heap, 1000 + status, 0)
    if ev_r(wire, 8, 8) == 30:
        return ma_admit_bound(wire, out, heap)
    ms_copy_out(out, heap, 64, ev_g(heap, 152) + 36176, 7886)
    return ms_finish(wire, out, heap, 0, 7886)


def ms_copy_out(out: mutbuf, heap: mutbuf, target: u64, source: u64, count: u64) -> u64:
    i = 0
    while i < count:
        store_byte(out, target + i, byte(heap, source + i))
        i = i + 1
    return 0


def ms_putn(heap: mutbuf, target: u64, value: u64, count: u64) -> u64:
    i = 0
    while i < count:
        store_byte(heap, target + i, value >> (8 * i))
        i = i + 1
    return 0


def ms_le(heap: mutbuf, source: u64, count: u64) -> u64:
    i = 0
    value = 0
    while i < count:
        value = value | (byte(heap, source + i) << (8 * i))
        i = i + 1
    return value


def ms_lookup(wire: readbuf, heap: mutbuf, mapping: u64, key: u64, size: u64) -> u64:
    node = em_find(wire, heap, mapping, 1, key, size)
    if node == 0:
        return 0
    value = ev_g(heap, node + 32)
    if value == 0:
        return 0
    return value + 36


def ms_get(wire: readbuf, heap: mutbuf, obj: u64, key: u64, size: u64) -> u64:
    if ev_g(heap, obj + 8) == 1:
        return ms_lookup(wire, heap, obj + 64, key, size)
    base = ev_g(heap, obj + 32)
    if em_find(wire, heap, obj + 112, 1, key, size) == 0:
        node = em_find(wire, heap, base + 64, 1, key, size)
        value = 0
        if node != 0:
            value = ev_g(heap, node + 32)
        er_hold(heap, value)
        em_insert(wire, heap, obj + 112, 1, key, size, value)
        ev_p(heap, 272, ev_g(heap, 272) + 1)
    node = em_find(wire, heap, obj + 64, 1, key, size)
    if node != 0:
        return ev_g(heap, node + 32) + 36
    return ms_lookup(wire, heap, base + 64, key, size)


def ms_scan(wire: readbuf, heap: mutbuf, obj: u64, key: u64, size: u64, target: u64) -> u64:
    if ev_g(heap, obj + 8) == 1:
        return obj + 64
    base = ev_g(heap, obj + 32)
    node = em_find(wire, heap, obj + 160, 1, key, size)
    snapshot = 0
    if node == 0:
        snapshot = eh_alloc(heap, 48)
        if snapshot == 0:
            return 0
        em_init(heap, snapshot, 1)
        em_copy_prefix(wire, heap, snapshot, base + 64, 1, key, size)
        em_insert(wire, heap, obj + 160, 1, key, size, snapshot)
        ev_p(heap, 272, ev_g(heap, 272) + 2 + ev_g(heap, snapshot + 8))
    else:
        snapshot = ev_g(heap, node + 32)
    em_init(heap, target, 1)
    em_copy(wire, heap, target, snapshot)
    em_copy_prefix(wire, heap, target, obj + 64, 1, key, size)
    return target


def ms_prefix_count(wire: readbuf, heap: mutbuf, mapping: u64, key: u64, size: u64) -> u64:
    node = em_lower(wire, heap, mapping, 1, key, size)
    count = 0
    while node != 0:
        if em_prefix(wire, heap, node, 1, key, size) != 1:
            return count
        count = count + 1
        if count == 10:
            return count
        node = em_next(heap, node)
    return count


def ms_field(heap: mutbuf, object: u64, kind: u64) -> u64:
    if object == 0:
        return 0
    if byte(heap, object) != 8:
        return 0
    count = ev_g32(heap, object + 5)
    cursor = object + 9
    i = 0
    while i < count:
        size = ev_g32(heap, cursor)
        key = cursor + 4
        value = key + size
        if ms_name(heap, key, size) == kind:
            return value
        cursor = value + 5 + ev_g32(heap, value + 1)
        i = i + 1
    return 0


def ms_name(heap: mutbuf, key: u64, size: u64) -> u64:
    if size == 8:
        if ms_le(heap, key, 8) == 8386654023577793121:
            return 1
    if size == 6:
        value = ms_le(heap, key, 6)
        if value == 133506532204902:
            return 2
        if value == 126905251883107:
            return 4
        if value == 107122480669555:
            return 5
    if size == 5:
        if ms_le(heap, key, 5) == 495623371106:
            return 3
    return 0


def ms_u64(heap: mutbuf, atom: u64, expected: u64) -> u64:
    if atom == 0:
        return 0
    if byte(heap, atom) != 3:
        return 0
    if ev_g(heap, atom + 5) != expected:
        return 0
    return 1


def ms_hex_digit(value: u64) -> u64:
    if value >= 48:
        if value <= 57:
            return value - 48
    if value >= 97:
        if value <= 102:
            return value - 87
    return 256


def ms_hash(heap: mutbuf, atom: u64, target: u64) -> u64:
    if atom == 0:
        return 0
    if byte(heap, atom) != 6:
        return 0
    if ev_g32(heap, atom + 1) != 64:
        return 0
    i = 0
    while i < 32:
        a = ms_hex_digit(byte(heap, atom + 5 + i * 2))
        b = ms_hex_digit(byte(heap, atom + 6 + i * 2))
        if a == 256:
            return 0
        if b == 256:
            return 0
        store_byte(heap, target + i, a * 16 + b)
        i = i + 1
    return 1


def ms_hex_write(heap: mutbuf, source: u64, target: u64) -> u64:
    i = 0
    while i < 32:
        value = byte(heap, source + i)
        high = value >> 4
        low = value & 15
        store_byte(heap, target + i * 2, high + 48 if high < 10 else high + 87)
        store_byte(heap, target + i * 2 + 1, low + 48 if low < 10 else low + 87)
        i = i + 1
    return 0


def ms_same_input(wire: readbuf, heap: mutbuf, source: u64, expected: u64, size: u64) -> u64:
    i = 0
    while i < size:
        if byte(heap, source + i) != byte(wire, expected + i):
            return 0
        i = i + 1
    return 1


def ms_hex_input(wire: readbuf, heap: mutbuf, atom: u64, expected: u64) -> u64:
    if atom == 0:
        return 0
    if byte(heap, atom) != 6:
        return 0
    if ev_g32(heap, atom + 1) != 64:
        return 0
    i = 0
    while i < 32:
        value = byte(wire, expected + i)
        high = value >> 4
        low = value & 15
        if byte(heap, atom + 5 + i * 2) != (high + 48 if high < 10 else high + 87):
            return 0
        if byte(heap, atom + 6 + i * 2) != (low + 48 if low < 10 else low + 87):
            return 0
        i = i + 1
    return 1


def ms_prefix(heap: mutbuf, key: u64, artifact: u64, version: u64) -> u64:
    ms_literal_prefix(heap, key)
    store_byte(heap, key + 14, version + 48)
    ms_hex_write(heap, artifact, key + 16)
    store_byte(heap, key + 80, 58)
    return 81


def ms_schema(heap: mutbuf, atom: u64, version: u64) -> u64:
    if atom == 0:
        return 0
    if byte(heap, atom) != 6:
        return 0
    if ev_g32(heap, atom + 1) != 23:
        return 0
    if ms_le(heap, atom + 5, 8) != 3274791373809938025:
        return 0
    if ms_le(heap, atom + 13, 8) != 7521905746219659117:
        return 0
    if ms_le(heap, atom + 21, 6) != 129937582026357:
        return 0
    if byte(heap, atom + 27) != version + 48:
        return 0
    return 1


def ms_project_field(heap: mutbuf, source: u64, target: u64, kind: u64) -> u64:
    ms_literal_field(heap, target, kind)
    tag = 1
    if byte(heap, source) == 3:
        tag = 3
    size = ev_g32(heap, source + 1)
    store_byte(heap, target + 8, tag)
    ms_putn(heap, target + 9, size, 2)
    ev_move(heap, target + 16, source + 5, size)
    return 0


def ms_parent(wire: readbuf, heap: mutbuf, obj: u64, stage: u64) -> u64:
    key = stage + 44064
    reference = stage + 44416
    artifact = stage + 44448
    ms_literal_current(heap, key)
    current = ms_get(wire, heap, obj, key, 13)
    if current == 0:
        return 200
    if byte(heap, current) != 6:
        return 200
    if ms_hash(heap, current, reference) != 1:
        return 201
    if ms_same_input(wire, heap, reference, 192, 32) == 1:
        ev_move(heap, artifact, reference, 32)
    else:
        ms_literal_release(heap, key)
        ev_move(heap, key + 8, current + 5, 64)
        release = ms_get(wire, heap, obj, key, 72)
        if release == 0:
            return 202
        if ms_hex_input(wire, heap, ms_field(heap, release, 2), 128) != 1:
            return 203
        source = ms_field(heap, release, 1)
        if source == 0:
            return 202
        if byte(heap, source) != 6:
            return 202
        if ms_hash(heap, source, artifact) != 1:
            return 201
    return 0


def ms_material(wire: readbuf, heap: mutbuf, obj: u64, stage: u64) -> u64:
    status = ms_parent(wire, heap, obj, stage)
    if status != 0:
        return status
    return ms_load_artifact(wire, heap, obj, stage)


def ms_load_artifact(wire: readbuf, heap: mutbuf, obj: u64, stage: u64) -> u64:
    key = stage + 44064
    artifact = stage + 44448
    ms_prefix(heap, key, artifact, 2)
    old_map = ms_scan(wire, heap, obj, key, 81, stage + 44800)
    if old_map == 0:
        return 73
    old = ms_prefix_count(wire, heap, old_map, key, 81)
    ms_prefix(heap, key, artifact, 3)
    new_map = ms_scan(wire, heap, obj, key, 81, stage + 44848)
    if new_map == 0:
        return 73
    new = ms_prefix_count(wire, heap, new_map, key, 81)
    if old != 0:
        if new != 0:
            return 204
    version = 2
    count = old
    mapping = old_map
    if new != 0:
        version = 3
        count = new
        mapping = new_map
    ev_p(heap, stage + 44896, mapping)
    ev_p(heap, 160, version)
    ms_prefix(heap, key, artifact, version)
    ms_literal_meta(heap, key + 81)
    meta = ms_lookup(wire, heap, mapping, key, 85)
    if meta == 0:
        return 205
    if byte(heap, meta) != 8:
        return 206
    if count != 9:
        return 206
    if ev_g32(heap, meta + 5) != 4:
        return 206
    status = ms_metadata(wire, heap, meta, version)
    if status != 0:
        return status
    return ms_project(wire, heap, obj, stage, meta, version)


def ms_metadata(wire: readbuf, heap: mutbuf, meta: u64, version: u64) -> u64:
    size = 7756
    if version == 3:
        size = 7758
    if ms_u64(heap, ms_field(heap, meta, 3), size) != 1:
        return 206
    if ms_u64(heap, ms_field(heap, meta, 4), 8) != 1:
        return 206
    if ms_hex_input(wire, heap, ms_field(heap, meta, 2), 128) != 1:
        return 206
    if ms_schema(heap, ms_field(heap, meta, 5), version) != 1:
        return 206
    return 0


def ms_project(wire: readbuf, heap: mutbuf, obj: u64, stage: u64, meta: u64, version: u64) -> u64:
    key = stage + 44064
    mapping = ev_g(heap, stage + 44896)
    tail = 588
    if version == 3:
        tail = 590
    ev_p32(heap, stage, 843337033)
    store_byte(heap, stage + 4, 9 if version == 2 else 0)
    store_byte(heap, stage + 5, 9 if version == 3 else 0)
    ev_take(wire, heap, stage + 8, 128, 32)
    i = 0
    while i < 8:
        store_byte(heap, key + 81, 48)
        store_byte(heap, key + 82, 48 + i)
        chunk = ms_lookup(wire, heap, mapping, key, 83)
        if chunk == 0:
            return 207
        if byte(heap, chunk) != 6:
            return 207
        expected = 2048
        if i == 7:
            expected = tail * 2
        if ev_g32(heap, chunk + 1) != expected:
            return 207
        row = stage + 40 + i * 2064
        store_byte(heap, row, 48)
        store_byte(heap, row + 1, 48 + i)
        store_byte(heap, row + 8, 1)
        ms_putn(heap, row + 9, expected, 2)
        ev_move(heap, row + 16, chunk + 5, expected)
        i = i + 1
    row = stage + 40 + 8 * 2064
    ms_literal_meta(heap, row)
    store_byte(heap, row + 8, 2)
    ms_putn(heap, row + 9, 321, 2)
    store_byte(heap, row + 16, 4)
    ms_project_field(heap, ms_field(heap, meta, 3), row + 17, 3)
    ms_project_field(heap, ms_field(heap, meta, 4), row + 97, 4)
    ms_project_field(heap, ms_field(heap, meta, 2), row + 177, 2)
    ms_project_field(heap, ms_field(heap, meta, 5), row + 257, 5)
    ev_move(heap, stage + 18616, stage + 44448, 32)
    return 0

def ms_literal_current(heap: mutbuf, target: u64) -> u64:
    ms_putn(heap, target + 0, 8458668762363883373, 8)
    ms_putn(heap, target + 8, 500068348530, 5)
    return 0

def ms_literal_release(heap: mutbuf, target: u64) -> u64:
    ms_putn(heap, target + 0, 4207896288998221170, 8)
    return 0

def ms_literal_prefix(heap: mutbuf, target: u64) -> u64:
    ms_putn(heap, target + 0, 7867069886725253484, 8)
    ms_putn(heap, target + 8, 4193544140499543151, 8)
    return 0

def ms_literal_meta(heap: mutbuf, target: u64) -> u64:
    ms_putn(heap, target + 0, 1635018093, 4)
    return 0

def ms_literal_field(heap: mutbuf, target: u64, kind: u64) -> u64:
    if kind == 2:
        ms_putn(heap, target, 133506532204902, 6)
        return 0
    if kind == 3:
        ms_putn(heap, target, 495623371106, 5)
        return 0
    if kind == 4:
        ms_putn(heap, target, 126905251883107, 6)
        return 0
    if kind == 5:
        ms_putn(heap, target, 107122480669555, 6)
        return 0
    return 73


def ma_preflight(wire: readbuf) -> u64:
    status = ma_decode(wire)
    if status != 0:
        return status
    if ev_r(wire, 458, 8) != ev_r(wire, 32, 8) // 128:
        return 1044
    i = 0
    while i < 32:
        if byte(wire, 234 + i) != byte(wire, 128 + i):
            return 1040
        i = i + 1
    return 0


def ma_decode(wire: readbuf) -> u64:
    # Preserve decode's two passes: all extents precede encode's canonical checks.
    if ev_r(wire, 224, 4) != 860245065:
        return 1012
    if ev_r(wire, 228, 2) != 3:
        return 1012
    if ev_r(wire, 232, 2) != 1024:
        return 1012
    count = byte(wire, 231)
    mask = byte(wire, 230)
    if count > 3:
        return 1014
    if mask == 0:
        return 1014
    if mask > 7:
        return 1014
    cursor = 466
    i = 0
    while i < count:
        if length(wire) - cursor < 2:
            return 1011
        target = byte(wire, cursor)
        rank = byte(wire, cursor + 1)
        if target >= 5:
            return 1014
        if rank == 0:
            return 1014
        if rank > 2:
            return 1014
        cursor = cursor + 2
        size = rank * 520
        if length(wire) - cursor < size:
            return 1011
        cursor = cursor + size
        i = i + 1
    if cursor != length(wire):
        return 1011
    cursor = 466
    previous = 0
    total = 0
    i = 0
    while i < count:
        target = byte(wire, cursor)
        rank = byte(wire, cursor + 1)
        if i != 0:
            if previous >= target:
                return 1013
        previous = target
        cursor = cursor + 2
        stop = cursor + rank * 520
        while cursor < stop:
            if ev_r(wire, cursor, 2) == 32768:
                return 1013
            cursor = cursor + 2
        total = total + rank
        i = i + 1
    if total > 3:
        return 1014
    return 0


def ma_admit_bound(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    stage = ev_g(heap, 152)
    obj = eo_find(heap, ev_r(wire, 16, 8))
    key = stage + 44064
    ma_literal_update(heap, key)
    ms_hex_write(heap, stage + 36240, key + 17)
    previous = ms_get(wire, heap, obj, key, 81)
    ev_p(heap, stage + 44904, 0)
    if previous != 0:
        ma_update_value(wire, heap, stage + 45056)
        if ev_equal(heap, previous - 36, stage + 45056) != 1:
            return ms_finish(wire, out, heap, 1043, 0)
        ev_p(heap, stage + 44904, 1)
    em_drop_values(heap, stage + 44800)
    em_drop_values(heap, stage + 44848)
    ev_move(heap, stage + 44448, stage + 36208, 32)
    if previous == 0:
        ms_prefix(heap, key, stage + 44448, 3)
        mapping = ms_scan(wire, heap, obj, key, 81, stage + 44848)
        if mapping == 0:
            return ms_finish(wire, out, heap, 73, 0)
        if ms_prefix_count(wire, heap, mapping, key, 81) == 0:
            ma_store_model(wire, heap, obj, stage)
            return ma_finish_admit(wire, out, heap, obj, stage)
    em_drop_values(heap, stage + 44800)
    em_drop_values(heap, stage + 44848)
    status = ms_load_artifact(wire, heap, obj, stage)
    if status != 0:
        return ms_finish(wire, out, heap, status, 0)
    ev_p(heap, 112, 4)
    ev_p(heap, 120, stage)
    ev_p(heap, 128, 18648)
    ev_p(heap, 136, 18446744073709551615)
    ev_p(heap, 144, 9014)
    ev_p(heap, 256, stage + 18648)
    ev_p(heap, 264, 7790)
    return 5


def ma_after_candidate_load(wire: readbuf, out: mutbuf, heap: mutbuf) -> u32:
    stage = ev_g(heap, 152)
    status = ev_g(heap, 136)
    if status != 0:
        if status <= 10:
            return ms_finish(wire, out, heap, status + 203, 0)
        return ms_finish(wire, out, heap, 73, 0)
    collision = 204
    if ev_g(heap, stage + 44904) == 1:
        collision = 1043
    if ev_g(heap, 160) != 3:
        return ms_finish(wire, out, heap, collision, 0)
    if ev_same(heap, stage + 18680, stage + 36304, 7758) != 1:
        return ms_finish(wire, out, heap, collision, 0)
    if ev_g(heap, stage + 44904) == 1:
        return ms_finish(wire, out, heap, 1045, 0)
    obj = eo_find(heap, ev_r(wire, 16, 8))
    return ma_finish_admit(wire, out, heap, obj, stage)


def ma_put(wire: readbuf, heap: mutbuf, obj: u64, key: u64, size: u64, staged: u64) -> u64:
    if ev_g(heap, obj + 8) == 2:
        ms_get(wire, heap, obj, key, size)
    size_value = ev_g(heap, staged + 24) + ev_g(heap, staged + 16) * 40
    value = eh_alloc(heap, size_value)
    if value == 0:
        ev_p(heap, 72, 73)
        return 73
    ev_move(heap, value, staged, size_value)
    expected = ev_g(heap, 272) + 1
    if em_find(wire, heap, obj + 64, 1, key, size) == 0:
        expected = expected + 1
    old = em_insert(wire, heap, obj + 64, 1, key, size, value)
    if old != 0:
        if ev_g(heap, old) == 1:
            expected = expected - 1
        er_drop(heap, old)
    ev_p(heap, 272, expected)
    return 0


def ma_store_model(wire: readbuf, heap: mutbuf, obj: u64, stage: u64) -> u64:
    key = stage + 44064
    ms_prefix(heap, key, stage + 36208, 3)
    ms_literal_meta(heap, key + 81)
    ma_model_value(wire, heap, stage + 45056)
    ma_put(wire, heap, obj, key, 85, stage + 45056)
    i = 0
    while i < 8:
        store_byte(heap, key + 81, 48)
        store_byte(heap, key + 82, 48 + i)
        size = 1024
        if i == 7:
            size = 590
        ma_chunk_value(heap, stage + 45056, stage + 36304 + i * 1024, size)
        ma_put(wire, heap, obj, key, 83, stage + 45056)
        i = i + 1
    return 0


def ma_finish_admit(wire: readbuf, out: mutbuf, heap: mutbuf, obj: u64, stage: u64) -> u32:
    key = stage + 44064
    ma_literal_update(heap, key)
    ms_hex_write(heap, stage + 36240, key + 17)
    ma_update_value(wire, heap, stage + 45056)
    ma_put(wire, heap, obj, key, 81, stage + 45056)
    ma_receipt_value(wire, heap, stage + 45056)
    size = ev_g(heap, stage + 45064)
    ms_copy_out(out, heap, 64, stage + 45088, size)
    return ms_finish(wire, out, heap, 0, size)


def ma_chunk_value(heap: mutbuf, target: u64, source: u64, size: u64) -> u64:
    length_value = 9 + size * 2
    table = (32 + length_value + 7) & 18446744073709551608
    fill(heap, target, table + 40, 0)
    ev_p(heap, target, 1)
    ev_p(heap, target + 8, length_value)
    ev_p(heap, target + 16, 1)
    ev_p(heap, target + 24, table)
    ev_p32(heap, target + 32, 827610698)
    store_byte(heap, target + 36, 6)
    ev_p32(heap, target + 37, size * 2)
    ev_p(heap, target + table, 4)
    i = 0
    while i < size:
        value = byte(heap, source + i)
        high = value >> 4
        low = value & 15
        store_byte(heap, target + 41 + i * 2, high + 48 if high < 10 else high + 87)
        store_byte(heap, target + 42 + i * 2, low + 48 if low < 10 else low + 87)
        i = i + 1
    return 0
